"""Both parties confirm (or dispute) an in-person handover.

Revision ID: 0005_handover_confirmation
"""
from alembic import op

revision = '0005_handover_confirmation'
down_revision = '0004_drop_allow_contact_sharing'
branch_labels = None
depends_on = None


def upgrade():
    """Thêm các cột xác nhận/tranh chấp bàn giao vào claims cùng khóa ngoại và ràng buộc CHECK.

    Input:
        Không có.
    Output:
        None.
    """
    # Nullable, no default: existing claims start unconfirmed and undisputed.
    op.execute(
        'ALTER TABLE public.claims '
        'ADD COLUMN IF NOT EXISTS claimant_handover_confirmed_at TIMESTAMPTZ NULL, '
        'ADD COLUMN IF NOT EXISTS finder_handover_confirmed_at TIMESTAMPTZ NULL, '
        'ADD COLUMN IF NOT EXISTS handover_dispute_note TEXT NULL, '
        'ADD COLUMN IF NOT EXISTS handover_disputed_by UUID NULL'
    )
    op.execute(
        'ALTER TABLE public.claims '
        'ADD CONSTRAINT fk_claim_disputed_by FOREIGN KEY (handover_disputed_by) '
        'REFERENCES public.users(id) ON DELETE RESTRICT, '
        'ADD CONSTRAINT ck_claim_dispute_note_nonempty CHECK '
        '(handover_dispute_note IS NULL OR length(btrim(handover_dispute_note)) > 0), '
        'ADD CONSTRAINT ck_claim_dispute_complete CHECK '
        '((handover_dispute_note IS NULL) = (handover_disputed_by IS NULL))'
    )


def downgrade():
    """Xóa các ràng buộc và cột xác nhận/tranh chấp bàn giao khỏi claims.

    Input:
        Không có.
    Output:
        None.
    """
    op.execute(
        'ALTER TABLE public.claims '
        'DROP CONSTRAINT IF EXISTS ck_claim_dispute_complete, '
        'DROP CONSTRAINT IF EXISTS ck_claim_dispute_note_nonempty, '
        'DROP CONSTRAINT IF EXISTS fk_claim_disputed_by, '
        'DROP COLUMN IF EXISTS handover_disputed_by, '
        'DROP COLUMN IF EXISTS handover_dispute_note, '
        'DROP COLUMN IF EXISTS finder_handover_confirmed_at, '
        'DROP COLUMN IF EXISTS claimant_handover_confirmed_at'
    )
