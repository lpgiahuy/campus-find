from sqlalchemy import Boolean, CheckConstraint, Column, DateTime, ForeignKey, Index, Numeric, String, Text, UniqueConstraint, func, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from app.db.base import Base


def uuid_pk():
    """Tạo cột khóa chính UUID do PostgreSQL sinh (gen_random_uuid()).

    Input:
        Không có.
    Output:
        Column: Cột SQLAlchemy kiểu UUID làm primary key.
    """
    return Column(UUID(as_uuid=True), primary_key=True, server_default=text('gen_random_uuid()'))


def timestamp():
    """Tạo cột thời gian có múi giờ, mặc định là thời điểm hiện tại phía DB.

    Input:
        Không có.
    Output:
        Column: Cột SQLAlchemy DateTime(timezone=True), NOT NULL, default now().
    """
    return Column(DateTime(timezone=True), nullable=False, server_default=func.now())


class User(Base):
    """Bảng users: tài khoản người dùng (sinh viên/cán bộ hoặc ADMIN).

    Lưu email (duy nhất, không phân biệt hoa thường), hash mật khẩu, họ tên,
    vai trò, số điện thoại liên hệ và trạng thái hoạt động.
    """
    __tablename__ = 'users'
    id = uuid_pk()
    email = Column(String(320), nullable=False)
    password_hash = Column(Text, nullable=False)
    full_name = Column(String(150), nullable=False)
    role = Column(String(10), nullable=False, server_default='USER')
    contact_phone = Column(String(25))
    is_active = Column(Boolean, nullable=False, server_default=text('true'))
    created_at = timestamp()
    updated_at = timestamp()
    __table_args__ = (CheckConstraint("role IN ('ADMIN', 'USER')", name='ck_users_role'), CheckConstraint('length(btrim(email)) > 0', name='ck_users_email_nonempty'), CheckConstraint('length(btrim(full_name)) > 0', name='ck_users_name_nonempty'), CheckConstraint('length(password_hash) > 0', name='ck_users_password_nonempty'), Index('uq_users_email_lower', func.lower(email), unique=True), Index('ix_users_role_active', 'role', 'is_active'))


class Category(Base):
    """Bảng categories: danh mục loại đồ vật (ví ví, điện thoại, thẻ sinh viên, ...).

    Tên duy nhất không phân biệt hoa thường; is_active=False để ẩn mà không xóa dữ liệu cũ.
    """
    __tablename__ = 'categories'
    id = uuid_pk()
    name = Column(String(100), nullable=False)
    description = Column(Text)
    is_active = Column(Boolean, nullable=False, server_default=text('true'))
    __table_args__ = (CheckConstraint('length(btrim(name)) > 0', name='ck_categories_name_nonempty'), Index('uq_categories_name_lower', func.lower(name), unique=True))


class Location(Base):
    """Bảng locations: địa điểm trong khuôn viên trường nơi đồ bị mất hoặc được nhặt.

    Tên duy nhất không phân biệt hoa thường; is_active=False để ẩn mà không xóa dữ liệu cũ.
    """
    __tablename__ = 'locations'
    id = uuid_pk()
    name = Column(String(150), nullable=False)
    description = Column(Text)
    is_active = Column(Boolean, nullable=False, server_default=text('true'))
    __table_args__ = (CheckConstraint('length(btrim(name)) > 0', name='ck_locations_name_nonempty'), Index('uq_locations_name_lower', func.lower(name), unique=True))


class LostReport(Base):
    """Bảng lost_reports: tin báo mất đồ do người dùng đăng.

    Gồm danh mục, địa điểm, tên đồ, màu, thời điểm mất, mô tả công khai,
    đặc điểm nhận dạng riêng tư và trạng thái OPEN/RESOLVED/CLOSED.
    """
    __tablename__ = 'lost_reports'
    id = uuid_pk()
    user_id = Column(UUID(as_uuid=True), ForeignKey('users.id', ondelete='RESTRICT', name='fk_lost_user'), nullable=False)
    category_id = Column(UUID(as_uuid=True), ForeignKey('categories.id', ondelete='RESTRICT', name='fk_lost_category'), nullable=False)
    location_id = Column(UUID(as_uuid=True), ForeignKey('locations.id', ondelete='RESTRICT', name='fk_lost_location'), nullable=False)
    location_detail = Column(Text)  # công khai, ví dụ "Phòng B1.12"
    item_name = Column(String(200), nullable=False)
    color = Column(String(50))
    lost_at = Column(DateTime(timezone=True), nullable=False)
    description_public = Column(Text)
    private_identifiers = Column(Text)
    status = Column(String(12), nullable=False, server_default='OPEN')
    created_at = timestamp()
    updated_at = timestamp()
    __table_args__ = (CheckConstraint("status IN ('OPEN', 'RESOLVED', 'CLOSED')", name='ck_lost_status'), CheckConstraint('length(btrim(item_name)) > 0', name='ck_lost_item_nonempty'), Index('ix_lost_user_status', 'user_id', 'status'), Index('ix_lost_candidates', category_id, status, lost_at.desc()), Index('ix_lost_location', 'location_id'))


class FoundReport(Base):
    """Bảng found_reports: tin báo nhặt được đồ do người dùng đăng.

    Gồm danh mục, địa điểm, tên đồ, màu, thời điểm nhặt, mô tả công khai,
    đặc điểm riêng tư, ghi chú nơi cất giữ và trạng thái OPEN/RETURNED/CLOSED.
    """
    __tablename__ = 'found_reports'
    id = uuid_pk()
    user_id = Column(UUID(as_uuid=True), ForeignKey('users.id', ondelete='RESTRICT', name='fk_found_user'), nullable=False)
    category_id = Column(UUID(as_uuid=True), ForeignKey('categories.id', ondelete='RESTRICT', name='fk_found_category'), nullable=False)
    location_id = Column(UUID(as_uuid=True), ForeignKey('locations.id', ondelete='RESTRICT', name='fk_found_location'), nullable=False)
    location_detail = Column(Text)  # riêng tư: chỉ chủ tin và ADMIN thấy
    item_name = Column(String(200), nullable=False)
    color = Column(String(50))
    found_at = Column(DateTime(timezone=True), nullable=False)
    description_public = Column(Text)
    private_identifiers = Column(Text)
    storage_note = Column(Text)
    status = Column(String(12), nullable=False, server_default='OPEN')
    created_at = timestamp()
    updated_at = timestamp()
    __table_args__ = (CheckConstraint("status IN ('OPEN', 'RETURNED', 'CLOSED')", name='ck_found_status'), CheckConstraint('length(btrim(item_name)) > 0', name='ck_found_item_nonempty'), Index('ix_found_user_status', 'user_id', 'status'), Index('ix_found_candidates', category_id, status, found_at.desc()), Index('ix_found_location', 'location_id'))


class Match(Base):
    """Bảng matches: kết quả ghép cặp giữa một tin mất và một tin nhặt.

    Lưu điểm tương đồng (0-100), chi tiết điểm từng tiêu chí, phiên bản thuật toán
    và các mốc thông báo/đã xem của từng phía.
    """
    __tablename__ = 'matches'
    id = uuid_pk()
    lost_report_id = Column(UUID(as_uuid=True), ForeignKey('lost_reports.id', ondelete='RESTRICT', name='fk_match_lost'), nullable=False)
    found_report_id = Column(UUID(as_uuid=True), ForeignKey('found_reports.id', ondelete='RESTRICT', name='fk_match_found'), nullable=False)
    score = Column(Numeric(5, 2), nullable=False)
    score_breakdown = Column(JSONB, nullable=False, server_default=text("'{}'::jsonb"))
    algorithm_version = Column(String(50), nullable=False, server_default='rules-v1')
    calculated_at = timestamp()
    lost_notified_at = Column(DateTime(timezone=True))
    found_notified_at = Column(DateTime(timezone=True))
    lost_seen_at = Column(DateTime(timezone=True))
    found_seen_at = Column(DateTime(timezone=True))
    __table_args__ = (UniqueConstraint('lost_report_id', 'found_report_id', name='uq_match_lost_found'), CheckConstraint('score >= 0 AND score <= 100', name='ck_match_score'), CheckConstraint("jsonb_typeof(score_breakdown) = 'object'", name='ck_match_breakdown_object'), CheckConstraint('length(btrim(algorithm_version)) > 0', name='ck_match_algorithm_nonempty'), Index('ix_matches_lost_score', lost_report_id, score.desc()), Index('ix_matches_found_score', found_report_id, score.desc()), Index('ix_matches_calculated_at', calculated_at.desc()))


class Claim(Base):
    """Bảng claims: yêu cầu nhận lại đồ của người mất đối với một tin nhặt được.

    Theo dõi trạng thái xét duyệt, đồng ý chia sẻ liên hệ của hai bên,
    xác nhận bàn giao trực tiếp và tranh chấp bàn giao.
    """
    __tablename__ = 'claims'
    id = uuid_pk()
    found_report_id = Column(UUID(as_uuid=True), ForeignKey('found_reports.id', ondelete='RESTRICT', name='fk_claim_found'), nullable=False)
    lost_report_id = Column(UUID(as_uuid=True), ForeignKey('lost_reports.id', ondelete='RESTRICT', name='fk_claim_lost'))
    claimant_id = Column(UUID(as_uuid=True), ForeignKey('users.id', ondelete='RESTRICT', name='fk_claim_claimant'), nullable=False)
    reviewed_by = Column(UUID(as_uuid=True), ForeignKey('users.id', ondelete='RESTRICT', name='fk_claim_reviewer'))
    status = Column(String(20), nullable=False, server_default='PENDING')
    reason = Column(Text, nullable=False)
    review_note = Column(Text)
    claimant_contact_consent = Column(Boolean, nullable=False, server_default=text('false'))
    finder_contact_consent = Column(Boolean, nullable=False, server_default=text('false'))
    contact_shared_at = Column(DateTime(timezone=True))
    claimant_handover_confirmed_at = Column(DateTime(timezone=True))
    finder_handover_confirmed_at = Column(DateTime(timezone=True))
    handover_dispute_note = Column(Text)
    handover_disputed_by = Column(UUID(as_uuid=True), ForeignKey('users.id', ondelete='RESTRICT', name='fk_claim_disputed_by'))
    created_at = timestamp()
    updated_at = timestamp()
    __table_args__ = (CheckConstraint("status IN ('PENDING', 'UNDER_REVIEW', 'APPROVED', 'REJECTED', 'WITHDRAWN', 'CANCELLED', 'COMPLETED')", name='ck_claim_status'), CheckConstraint('length(btrim(reason)) > 0', name='ck_claim_reason_nonempty'), CheckConstraint('handover_dispute_note IS NULL OR length(btrim(handover_dispute_note)) > 0', name='ck_claim_dispute_note_nonempty'), CheckConstraint('(handover_dispute_note IS NULL) = (handover_disputed_by IS NULL)', name='ck_claim_dispute_complete'), CheckConstraint("status NOT IN ('APPROVED', 'REJECTED', 'COMPLETED') OR reviewed_by IS NOT NULL", name='ck_claim_reviewed_required'), UniqueConstraint('claimant_id', 'found_report_id', name='uq_claim_claimant_found'), Index('ix_claims_found_status', 'found_report_id', 'status'), Index('ix_claims_lost', lost_report_id, postgresql_where=lost_report_id.is_not(None)), Index('ix_claims_claimant_created', claimant_id, created_at.desc()), Index('ix_claims_reviewer', reviewed_by, postgresql_where=reviewed_by.is_not(None)), Index('ix_claims_status_created', status, created_at.desc()), Index('uq_claims_one_completed_per_found', found_report_id, unique=True, postgresql_where=text("status = 'COMPLETED'")), Index('uq_claims_one_approved_per_found', found_report_id, unique=True, postgresql_where=text("status = 'APPROVED'")))


class ClaimEvidence(Base):
    """Bảng claim_evidence: bằng chứng người yêu cầu bổ sung để chứng minh quyền sở hữu."""
    __tablename__ = 'claim_evidence'
    id = uuid_pk()
    claim_id = Column(UUID(as_uuid=True), ForeignKey('claims.id', ondelete='RESTRICT', name='fk_evidence_claim'), nullable=False)
    evidence_text = Column(Text, nullable=False)
    file_reference = Column(Text)
    created_at = timestamp()
    __table_args__ = (CheckConstraint('length(btrim(evidence_text)) > 0', name='ck_evidence_text_nonempty'), Index('ix_evidence_claim_created', claim_id, created_at.desc()))


class HandoverRecord(Base):
    """Bảng handover_records: biên bản bàn giao đồ cho một claim đã được duyệt.

    Mỗi claim có tối đa một biên bản; ghi người xác nhận, thời điểm và hình thức bàn giao.
    """
    __tablename__ = 'handover_records'
    id = uuid_pk()
    claim_id = Column(UUID(as_uuid=True), ForeignKey('claims.id', ondelete='RESTRICT', name='fk_handover_claim'), nullable=False, unique=True)
    verified_by = Column(UUID(as_uuid=True), ForeignKey('users.id', ondelete='RESTRICT', name='fk_handover_verifier'), nullable=False)
    handed_over_at = timestamp()
    method = Column(String(20), nullable=False)
    confirmation_note = Column(Text)
    created_at = timestamp()
    __table_args__ = (CheckConstraint("method IN ('IN_PERSON', 'ADMIN_ASSISTED')", name='ck_handover_method'), Index('ix_handover_verified_by_date', verified_by, handed_over_at.desc()))
