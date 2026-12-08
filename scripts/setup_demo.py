"""Cài database demo bằng một lệnh: tạo database, chạy migration, nạp db/demo_data.sql.

    python -m scripts.setup_demo           # database chưa có dữ liệu
    python -m scripts.setup_demo --reset   # xoá dữ liệu cũ rồi nạp lại

Không cần psql: script đọc DATABASE_URL trong .env và tự kết nối.
"""
import argparse
import sys
from pathlib import Path

import psycopg2
from alembic import command
from alembic.config import Config
from psycopg2 import sql
from sqlalchemy.engine import make_url

from app.core.config import settings

ROOT = Path(__file__).resolve().parent.parent
DEMO_FILE = ROOT / 'db' / 'demo_data.sql'
TABLES = ('users', 'categories', 'locations', 'lost_reports', 'found_reports',
          'matches', 'claims', 'claim_evidence', 'handover_records')


def connect(url, database=None):
    """Mở kết nối psycopg2 tới PostgreSQL theo URL cấu hình.

    Input:
        url (sqlalchemy.engine.URL): URL kết nối đã parse từ DATABASE_URL.
        database (str | None): Tên database cần kết nối; None để dùng database trong url.
    Output:
        psycopg2.extensions.connection: Kết nối DB mới.
    """
    return psycopg2.connect(
        host=url.host or 'localhost', port=url.port or 5432,
        user=url.username, password=url.password,
        dbname=database or url.database,
    )


def create_database_if_missing(url):
    """Tạo database nếu chưa tồn tại (kết nối qua database "postgres" ở chế độ autocommit).

    Input:
        url (sqlalchemy.engine.URL): URL kết nối, lấy tên database cần tạo.
    Output:
        None.
    """
    # CREATE DATABASE không chạy trong transaction nên cần autocommit.
    conn = connect(url, 'postgres')
    conn.autocommit = True
    try:
        with conn.cursor() as cur:
            cur.execute('SELECT 1 FROM pg_database WHERE datname = %s', (url.database,))
            if cur.fetchone():
                print(f'[1/3] Database "{url.database}" đã có, dùng lại.')
                return
            cur.execute(sql.SQL('CREATE DATABASE {}').format(sql.Identifier(url.database)))
            print(f'[1/3] Đã tạo database "{url.database}".')
    finally:
        conn.close()


def run_migrations():
    """Chạy alembic upgrade head để tạo/cập nhật bảng.

    Input:
        Không có.
    Output:
        None.
    """
    command.upgrade(Config(str(ROOT / 'alembic.ini')), 'head')
    print('[2/3] Đã tạo/cập nhật bảng (alembic upgrade head).')


def demo_sql():
    """Đọc db/demo_data.sql và bỏ các lệnh chỉ psql hoặc PostgreSQL 17 hiểu.

    Input:
        Không có.
    Output:
        str: Nội dung SQL nạp được trên mọi bản PostgreSQL mà không cần psql.
    """
    # Bỏ lệnh riêng của psql (\restrict ...) và SET chỉ có từ PostgreSQL 17,
    # để file nạp được trên mọi bản PostgreSQL mà không cần psql.
    lines = DEMO_FILE.read_text(encoding='utf-8').splitlines()
    return '\n'.join(
        line for line in lines
        if not line.startswith('\\') and not line.startswith('SET transaction_timeout')
    )


def load_demo(url, reset):
    """Nạp dữ liệu demo trong một transaction (lỗi thì không nạp dở dang).

    Tạm tắt trigger nghiệp vụ vì dữ liệu là kết quả cuối; khóa ngoại vẫn được kiểm tra.

    Input:
        url (sqlalchemy.engine.URL): URL kết nối database demo.
        reset (bool): True để xóa toàn bộ dữ liệu hiện có trước khi nạp.
    Output:
        None.
    Raises:
        SystemExit: Database đã có dữ liệu mà không truyền --reset.
    """
    conn = connect(url)
    try:
        with conn, conn.cursor() as cur:  # một transaction: lỗi thì không nạp dở dang
            cur.execute('SELECT count(*) FROM public.users')
            if cur.fetchone()[0] and not reset:
                sys.exit('Database đã có dữ liệu. Chạy lại với --reset để xoá và nạp lại dữ liệu demo.')
            if reset:
                cur.execute(f"TRUNCATE {', '.join('public.' + t for t in TABLES)} RESTART IDENTITY CASCADE")
            # Dữ liệu là kết quả cuối (claim đã COMPLETED rồi mới có biên bản), nên trigger
            # kiểm tra luồng nghiệp vụ sẽ chặn nếu nạp lại từng dòng. Tắt trigger nghiệp vụ
            # (USER) trong transaction này; khoá ngoại vẫn được kiểm tra. Chỉ cần quyền chủ bảng.
            for table in TABLES:
                cur.execute(f'ALTER TABLE public.{table} DISABLE TRIGGER USER')
            cur.execute(demo_sql())
            cur.execute('SET search_path TO public')
            for table in TABLES:
                cur.execute(f'ALTER TABLE public.{table} ENABLE TRIGGER USER')
            counts = {}
            for table in ('users', 'lost_reports', 'found_reports', 'claims', 'handover_records'):
                cur.execute(f'SELECT count(*) FROM public.{table}')
                counts[table] = cur.fetchone()[0]
        print('[3/3] Đã nạp dữ liệu demo: ' + ', '.join(f'{k} {v}' for k, v in counts.items()))
    finally:
        conn.close()


def main():
    """Điểm vào của script: tạo database, chạy migration và nạp dữ liệu demo.

    Input:
        Không có (đọc tham số --reset từ dòng lệnh và DATABASE_URL từ .env).
    Output:
        None.
    Raises:
        SystemExit: Không kết nối được PostgreSQL.
    """
    parser = argparse.ArgumentParser(description='Tạo database, chạy migration và nạp dữ liệu demo')
    parser.add_argument('--reset', action='store_true', help='Xoá toàn bộ dữ liệu hiện có trước khi nạp')
    args = parser.parse_args()

    url = make_url(settings.DATABASE_URL)
    try:
        create_database_if_missing(url)
        run_migrations()
        load_demo(url, args.reset)
    except psycopg2.OperationalError as exc:
        sys.exit(f'Không kết nối được PostgreSQL. Kiểm tra PostgreSQL đang chạy và DATABASE_URL trong .env.\n{exc}')
    print('Xong. Chạy server: uvicorn app.main:app --reload')


if __name__ == '__main__':
    main()
