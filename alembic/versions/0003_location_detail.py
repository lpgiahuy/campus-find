"""Optional free-text location detail on lost and found reports.

Revision ID: 0003_location_detail
"""
from alembic import op

revision = '0003_location_detail'
down_revision = '0002_one_approved_claim'
branch_labels = None
depends_on = None


def upgrade():
    # Nullable, no default: existing rows and old clients are unaffected.
    for table in ('lost_reports', 'found_reports'):
        op.execute(f'ALTER TABLE public.{table} ADD COLUMN IF NOT EXISTS location_detail TEXT')


def downgrade():
    for table in ('lost_reports', 'found_reports'):
        op.execute(f'ALTER TABLE public.{table} DROP COLUMN IF EXISTS location_detail')
