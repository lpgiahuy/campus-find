"""Drop users.allow_contact_sharing.

Nothing read the column: sharing phone numbers inside a claim depends on the
per-claim claimant_contact_consent / finder_contact_consent flags.

Revision ID: 0004_drop_allow_contact_sharing
"""
from alembic import op

revision = '0004_drop_allow_contact_sharing'
down_revision = '0003_location_detail'
branch_labels = None
depends_on = None


def upgrade():
    """Xóa cột users.allow_contact_sharing (không còn được dùng).

    Input:
        Không có.
    Output:
        None.
    """
    op.execute('ALTER TABLE public.users DROP COLUMN IF EXISTS allow_contact_sharing')


def downgrade():
    """Thêm lại cột users.allow_contact_sharing theo định nghĩa gốc; giá trị cũ bị mất.

    Input:
        Không có.
    Output:
        None.
    """
    # Restores the original definition from initial_schema.sql; old values are lost.
    op.execute('ALTER TABLE public.users '
               'ADD COLUMN IF NOT EXISTS allow_contact_sharing BOOLEAN NOT NULL DEFAULT FALSE')
