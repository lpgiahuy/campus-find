"""Chuẩn bị database để quay demo, rồi trả dữ liệu về như cũ.

    python -m scripts.demo_db snapshot   # lưu toàn bộ database, khôi phục thử để kiểm tra
    python -m scripts.demo_db clean      # xoá tin / match / claim / biên bản (chạy lại được)
    python -m scripts.demo_db restore    # nạp lại snapshot

Sau `clean`, tin mất, tin nhặt, match, claim và biên bản ĐẦU TIÊN được tạo sẽ nhận đúng ID
trong snapshot, nên ID điền sẵn trên Swagger dùng được ngay. `restore` gỡ bỏ cơ chế này.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import uuid
from pathlib import Path

import psycopg2
from psycopg2 import sql
from sqlalchemy.engine import make_url

from app.core.config import settings
from app.shared import examples
from scripts.setup_demo import ROOT, TABLES, connect

SNAPSHOT = ROOT / 'db' / 'snapshots' / 'before_demo.dump'
FINGERPRINT = SNAPSHOT.with_suffix('.json')
# Giữ users, categories, locations: đăng tin bắt buộc có danh mục và địa điểm.
CLEARED = ('handover_records', 'claim_evidence', 'claims', 'matches', 'found_reports', 'lost_reports')
DEMO_IDS = {
    'lost_reports': examples.LOST_ID,
    'found_reports': examples.FOUND_ID,
    'matches': examples.MATCH_ID,
    'claims': examples.CLAIM_ID,
    'handover_records': examples.HANDOVER_ID,
}
DEMO_FUNCTION = """
CREATE OR REPLACE FUNCTION public.campusfind_demo_id(p_table regclass, p_id uuid)
RETURNS uuid LANGUAGE plpgsql VOLATILE AS $$
DECLARE taken boolean;
BEGIN
    EXECUTE format('SELECT EXISTS (SELECT 1 FROM %s WHERE id = $1)', p_table) INTO taken USING p_id;
    RETURN CASE WHEN taken THEN gen_random_uuid() ELSE p_id END;
END $$
"""


def pg_tool(name):
    """Tìm pg_dump / pg_restore trong PATH hoặc thư mục cài mặc định trên Windows.

    Input:
        name (str): Tên chương trình.
    Output:
        str: Đường dẫn chương trình (bản mới nhất nếu có nhiều bản).
    Raises:
        SystemExit: Không tìm thấy.
    """
    if found := shutil.which(name):
        return found
    base = Path(os.environ.get('ProgramFiles', 'C:/Program Files')) / 'PostgreSQL'
    installed = [p for p in base.glob(f'*/bin/{name}.exe') if p.parts[-3].isdigit()]
    if not installed:
        sys.exit(f'Không tìm thấy {name}. Hãy thêm thư mục bin của PostgreSQL vào PATH.')
    return str(max(installed, key=lambda p: int(p.parts[-3])))


def relative(path):
    """Đổi đường dẫn trong dự án sang dạng tương đối với thư mục gốc.

    Input:
        path (Path): Đường dẫn tuyệt đối.
    Output:
        str: Đường dẫn tương đối, dùng dấu "/".
    """
    return path.relative_to(ROOT).as_posix()


def run_tool(name, url, database, *args):
    """Chạy pg_dump / pg_restore; mật khẩu truyền qua biến môi trường, không lộ trên dòng lệnh.

    Input:
        name (str): Tên chương trình.
        url (sqlalchemy.engine.URL): URL kết nối.
        database (str): Database cần thao tác.
        *args (str): Tham số thêm.
    Output:
        None.
    Raises:
        SystemExit: Chương trình báo lỗi.
    """
    command = [pg_tool(name), '-h', url.host or 'localhost', '-p', str(url.port or 5432),
               '-U', url.username, '-d', database, '--no-password', *args]
    env = {**os.environ, 'PGPASSWORD': url.password or ''}
    # cwd + đường dẫn tương đối: pg_dump trên Windows không mở được đường dẫn có dấu tiếng Việt.
    if subprocess.run(command, env=env, cwd=ROOT).returncode:
        sys.exit(f'{name} báo lỗi, đã dừng.')


def fingerprint(conn):
    """Tính số dòng và mã băm nội dung từng bảng, để so hai database có giống hệt nhau không.

    Input:
        conn (psycopg2.extensions.connection): Kết nối DB.
    Output:
        dict[str, list]: {bảng: [số dòng, md5]}.
    """
    result = {}
    with conn, conn.cursor() as cur:
        cur.execute("SET LOCAL TIME ZONE 'UTC'")
        for table in (*TABLES, 'alembic_version'):
            cur.execute(sql.SQL(
                "SELECT count(*), md5(coalesce(string_agg(t::text, E'\\n' ORDER BY t::text), '')) "
                'FROM public.{} t').format(sql.Identifier(table)))
            result[table] = list(cur.fetchone())
        # Cấu trúc: cột, mặc định, ràng buộc, index và trigger. Bỏ ngoặc và ép kiểu chuỗi trong
        # ràng buộc: sau pg_restore, PostgreSQL viết lại CHECK (... IN ...) khác đi dù cùng nghĩa.
        cur.execute(r"""
            SELECT count(*), md5(string_agg(x, E'\\n' ORDER BY x)) FROM (
                SELECT concat_ws('|', table_name, column_name, data_type, is_nullable, column_default)
                  FROM information_schema.columns WHERE table_schema = 'public'
                UNION ALL SELECT conname || regexp_replace(
                    pg_get_constraintdef(oid), '::(text|character varying)(\[\])?|[()]', '', 'g')
                  FROM pg_constraint WHERE connamespace = 'public'::regnamespace
                UNION ALL SELECT indexdef FROM pg_indexes WHERE schemaname = 'public'
                UNION ALL SELECT pg_get_triggerdef(oid) || tgenabled::text FROM pg_trigger WHERE NOT tgisinternal
            ) s(x)""")
        result['(cấu trúc)'] = list(cur.fetchone())
    return result


def read_fingerprint(url, database=None):
    """Mở kết nối, tính fingerprint rồi đóng.

    Input:
        url (sqlalchemy.engine.URL): URL kết nối.
        database (str | None): Tên database; None để dùng database trong url.
    Output:
        dict[str, list]: Kết quả của fingerprint().
    """
    conn = connect(url, database)
    try:
        return fingerprint(conn)
    finally:
        conn.close()


def admin_execute(url, statement):
    """Chạy CREATE / DROP DATABASE (không được nằm trong transaction).

    Input:
        url (sqlalchemy.engine.URL): URL kết nối.
        statement (psycopg2.sql.Composable): Câu lệnh.
    Output:
        None.
    """
    conn = connect(url, 'postgres')
    conn.autocommit = True
    try:
        with conn.cursor() as cur:
            cur.execute(statement)
    finally:
        conn.close()


def snapshot(url):
    """Lưu toàn bộ database, khôi phục thử vào database tạm và so từng bảng.

    Input:
        url (sqlalchemy.engine.URL): URL database cần lưu.
    Output:
        None.
    Raises:
        SystemExit: Đã có snapshot, hoặc bản khôi phục thử không giống bản gốc.
    """
    if SNAPSHOT.exists():
        sys.exit(f'Đã có {relative(SNAPSHOT)}. Đổi tên file cũ trước nếu muốn lưu bản mới.')
    SNAPSHOT.parent.mkdir(parents=True, exist_ok=True)
    draft = SNAPSHOT.with_suffix('.tmp')
    before = read_fingerprint(url)
    run_tool('pg_dump', url, url.database, '-Fc', '-f', relative(draft))

    temp = f'campusfind_verify_{uuid.uuid4().hex[:8]}'
    admin_execute(url, sql.SQL('CREATE DATABASE {} TEMPLATE template0').format(sql.Identifier(temp)))
    try:
        run_tool('pg_restore', url, temp, '--exit-on-error', '--single-transaction', relative(draft))
        restored = read_fingerprint(url, temp)
    finally:
        admin_execute(url, sql.SQL('DROP DATABASE {}').format(sql.Identifier(temp)))
    if not before == restored == read_fingerprint(url):
        sys.exit('Bản khôi phục thử KHÔNG giống database gốc. Chưa lưu snapshot.')

    FINGERPRINT.write_text(json.dumps(before, ensure_ascii=False, indent=2), encoding='utf-8')
    draft.replace(SNAPSHOT)
    print(f'Đã lưu {relative(SNAPSHOT)}; khôi phục thử giống hệt bản gốc:')
    print('  ' + ', '.join(f'{table} {rows}' for table, (rows, _) in before.items()))


def saved_fingerprint():
    """Đọc fingerprint đi kèm snapshot.

    Input:
        Không có.
    Output:
        dict[str, list]: Fingerprint lúc lưu.
    Raises:
        SystemExit: Chưa có snapshot.
    """
    if not (SNAPSHOT.exists() and FINGERPRINT.exists()):
        sys.exit('Chưa có snapshot. Chạy: python -m scripts.demo_db snapshot')
    return json.loads(FINGERPRINT.read_text(encoding='utf-8'))


def clean(url):
    """Xoá tin, match, claim, bằng chứng, biên bản; giữ tài khoản, danh mục, địa điểm.

    Chỉ chạy khi dữ liệu đã nằm trong snapshot, hoặc database đang ở chế độ demo (quay lại từ đầu).

    Input:
        url (sqlalchemy.engine.URL): URL database.
    Output:
        None.
    Raises:
        SystemExit: Chưa có snapshot, hoặc dữ liệu hiện tại khác snapshot.
    """
    saved = saved_fingerprint()
    conn = connect(url)
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT to_regprocedure('public.campusfind_demo_id(regclass,uuid)') IS NOT NULL")
            demo_mode = cur.fetchone()[0]
        conn.rollback()
        if not demo_mode and fingerprint(conn) != saved:
            sys.exit('Dữ liệu hiện tại khác snapshot nên chưa xoá gì. Hãy lưu snapshot mới trước.')
        with conn, conn.cursor() as cur:
            cur.execute(f"TRUNCATE {', '.join('public.' + t for t in CLEARED)}")
            cur.execute(DEMO_FUNCTION)
            for table, demo_id in DEMO_IDS.items():
                cur.execute(f"ALTER TABLE public.{table} ALTER COLUMN id SET DEFAULT "
                            f"public.campusfind_demo_id('public.{table}'::regclass, '{uuid.UUID(demo_id)}'::uuid)")
    finally:
        conn.close()
    print('Đã làm sạch, sẵn sàng quay demo. Hãy khởi động lại server.')


def restore(url):
    """Nạp lại toàn bộ snapshot (dữ liệu tạo sau snapshot sẽ mất) và kiểm tra giống bản gốc.

    Input:
        url (sqlalchemy.engine.URL): URL database.
    Output:
        None.
    Raises:
        SystemExit: Chưa có snapshot, hoặc kết quả khác snapshot.
    """
    saved = saved_fingerprint()
    run_tool('pg_restore', url, url.database, '--clean', '--if-exists',
             '--exit-on-error', '--single-transaction', relative(SNAPSHOT))
    conn = connect(url)
    try:
        with conn, conn.cursor() as cur:
            cur.execute('DROP FUNCTION IF EXISTS public.campusfind_demo_id(regclass, uuid)')
    finally:
        conn.close()
    if read_fingerprint(url) != saved:
        sys.exit('Đã nạp nhưng dữ liệu KHÁC snapshot, hãy kiểm tra lại.')
    print('Đã nạp lại snapshot, dữ liệu giống hệt lúc lưu. Hãy khởi động lại server.')


def main():
    """Điểm vào của script: chọn snapshot, clean hoặc restore.

    Input:
        Không có (đọc tham số dòng lệnh và DATABASE_URL).
    Output:
        None.
    Raises:
        SystemExit: Không kết nối được PostgreSQL hoặc lệnh thất bại.
    """
    actions = {'snapshot': snapshot, 'clean': clean, 'restore': restore}
    parser = argparse.ArgumentParser(description='Snapshot, làm sạch và khôi phục database demo')
    parser.add_argument('action', choices=actions)
    args = parser.parse_args()
    try:
        actions[args.action](make_url(settings.DATABASE_URL))
    except psycopg2.OperationalError as exc:
        sys.exit(f'Không kết nối hoặc thao tác được PostgreSQL.\n{exc}')


if __name__ == '__main__':
    main()
