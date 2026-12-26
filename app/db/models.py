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
    # server_default: thêm dòng mà không đưa id thì PostgreSQL tự tạo
    # gen_random_uuid() là hàm của PostgreSQL, tạo id ngẫu nhiên. VD: 956b407e-9489-4cf8-b3cc-79d18e39d279
    # text(...): đây là câu SQL, không phải chuỗi chữ bình thường
    return Column(UUID(as_uuid=True), primary_key=True, server_default=text('gen_random_uuid()'))


def timestamp():
    """Tạo cột thời gian có múi giờ, mặc định là thời điểm hiện tại phía DB.

    Input:
        Không có.
    Output:
        Column: Cột SQLAlchemy DateTime(timezone=True), NOT NULL, default now().
    """
    # func.now() = hàm now() của PostgreSQL: thêm dòng mà không đưa giờ thì DB tự ghi giờ hiện tại, func.now() và text('now()') ở đây cho kết quả như nhau.
    return Column(DateTime(timezone=True), nullable=False, server_default=func.now())


# Vì sao đánh index ở các bảng dưới:
#   1. Cột hay dùng để lọc, sắp xếp. VD: tin của tôi (user_id), claim đang chờ duyệt (status)
#   2. Cần cấm trùng. VD: email, tên danh mục, mỗi tin nhặt chỉ 1 claim được duyệt
#   3. Cột khóa ngoại: PostgreSQL không tự đánh index, mà khi xóa dòng gốc phải tìm xem còn ai dùng
# Index nhiều cột: cột lọc bằng (=) đứng trước, cột thời gian/điểm để sắp xếp đứng sau
# Không đánh mọi cột vì mỗi lần thêm/sửa dòng, DB phải cập nhật thêm index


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
    # Chuỗi thường: DB lưu đúng chữ 'USER' khi không đưa role
    role = Column(String(10), nullable=False, server_default='USER')
    contact_phone = Column(String(25))
    # text('true'): giá trị true của SQL (kiểu đúng/sai), không phải chữ 'true'
    is_active = Column(Boolean, nullable=False, server_default=text('true'))
    created_at = timestamp()
    updated_at = timestamp()
    __table_args__ = (
        # Chỉ có 2 vai trò, chặn giá trị lạ. VD: "SuperAdmin"
        CheckConstraint("role IN ('ADMIN', 'USER')", name='ck_users_role'),
        # 3 ràng buộc dưới: chặn chuỗi rỗng (email, họ tên chặn cả chuỗi toàn dấu cách), vì NOT NULL chỉ chặn NULL
        CheckConstraint('length(btrim(email)) > 0', name='ck_users_email_nonempty'),
        CheckConstraint('length(btrim(full_name)) > 0', name='ck_users_name_nonempty'),
        CheckConstraint('length(password_hash) > 0', name='ck_users_password_nonempty'),
        # Index = danh sách đã sắp xếp sẵn, chỉ tới dòng thật; DB tra như từ điển, không phải đọc cả bảng
        # Đổi lại: mỗi lần thêm/sửa dòng, DB phải cập nhật thêm index
        # Mỗi email 1 tài khoản, không phân biệt hoa thường: An@gmail.com = an@gmail.com
        # Cũng giúp tìm user theo email lúc đăng nhập nhanh hơn
        Index('uq_users_email_lower', func.lower(email), unique=True),
        # ADMIN lọc danh sách user theo vai trò và trạng thái hoạt động
        # Index 2 cột: sắp theo role trước, cùng role thì sắp theo is_active
        Index('ix_users_role_active', 'role', 'is_active'),
    )


class Category(Base):
    """Bảng categories: danh mục loại đồ vật (ví ví, điện thoại, thẻ sinh viên, ...).

    Tên duy nhất không phân biệt hoa thường; is_active=False để ẩn mà không xóa dữ liệu cũ.
    """
    __tablename__ = 'categories'
    id = uuid_pk()
    name = Column(String(100), nullable=False)
    description = Column(Text)
    is_active = Column(Boolean, nullable=False, server_default=text('true'))
    __table_args__ = (
        # Tên không được rỗng hoặc toàn dấu cách
        CheckConstraint('length(btrim(name)) > 0', name='ck_categories_name_nonempty'),
        # Không cho trùng tên danh mục: "Ví" = "ví"
        Index('uq_categories_name_lower', func.lower(name), unique=True),
    )


class Location(Base):
    """Bảng locations: địa điểm trong khuôn viên trường nơi đồ bị mất hoặc được nhặt.

    Tên duy nhất không phân biệt hoa thường; is_active=False để ẩn mà không xóa dữ liệu cũ.
    """
    __tablename__ = 'locations'
    id = uuid_pk()
    name = Column(String(150), nullable=False)
    description = Column(Text)
    is_active = Column(Boolean, nullable=False, server_default=text('true'))
    __table_args__ = (
        # Tên không được rỗng hoặc toàn dấu cách
        CheckConstraint('length(btrim(name)) > 0', name='ck_locations_name_nonempty'),
        # Không cho trùng tên địa điểm: "Thư viện" = "thư viện"
        Index('uq_locations_name_lower', func.lower(name), unique=True),
    )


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
    __table_args__ = (
        # Chỉ có 3 trạng thái: đang tìm, đã nhận lại, đã đóng
        CheckConstraint("status IN ('OPEN', 'RESOLVED', 'CLOSED')", name='ck_lost_status'),
        # Tên đồ không được rỗng hoặc toàn dấu cách
        CheckConstraint('length(btrim(item_name)) > 0', name='ck_lost_item_nonempty'),
        # Xem tin của tôi, có thể lọc thêm trạng thái; cũng dùng khi tìm thông báo của user
        # VD xếp sẵn: (An, CLOSED), (An, OPEN), (Bình, OPEN) -> tin của An nằm liền nhau, lấy một lượt
        Index('ix_lost_user_status', 'user_id', 'status'),
        # Tìm tin mất để ghép với tin nhặt: cùng danh mục, còn OPEN, thời điểm lệch tối đa 14 ngày
        # VD xếp sẵn: (Ví, OPEN, 20/12), (Ví, OPEN, 18/12), (Ví, RESOLVED, 19/12) -> chỉ đọc đoạn (Ví, OPEN)
        Index('ix_lost_candidates', category_id, status, lost_at.desc()),
        # Lọc tin theo địa điểm; cũng giúp DB kiểm tra nhanh khi xóa địa điểm
        # VD xếp sẵn: (Căn tin), (Thư viện), (Thư viện) -> các tin ở Thư viện nằm liền nhau
        Index('ix_lost_location', 'location_id'),
    )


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
    __table_args__ = (
        # Chỉ có 3 trạng thái: đang giữ, đã trả, đã đóng
        CheckConstraint("status IN ('OPEN', 'RETURNED', 'CLOSED')", name='ck_found_status'),
        # Tên đồ không được rỗng hoặc toàn dấu cách
        CheckConstraint('length(btrim(item_name)) > 0', name='ck_found_item_nonempty'),
        # Xem tin của tôi, có thể lọc thêm trạng thái; cũng dùng khi tìm thông báo của user
        Index('ix_found_user_status', 'user_id', 'status'),
        # Tìm tin nhặt để ghép với tin mất: cùng danh mục, còn OPEN, thời điểm lệch tối đa 14 ngày
        Index('ix_found_candidates', category_id, status, found_at.desc()),
        # Lọc tin theo địa điểm; cũng giúp DB kiểm tra nhanh khi xóa địa điểm
        Index('ix_found_location', 'location_id'),
    )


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
    __table_args__ = (
        # Mỗi cặp (tin mất, tin nhặt) chỉ có 1 dòng; tính lại điểm thì cập nhật dòng cũ
        UniqueConstraint('lost_report_id', 'found_report_id', name='uq_match_lost_found'),
        # Điểm luôn từ 0 đến 100
        CheckConstraint('score >= 0 AND score <= 100', name='ck_match_score'),
        # Chi tiết điểm phải là object {...}, không phải mảng hay số. VD: {"name": {...}, "color": {...}}
        CheckConstraint("jsonb_typeof(score_breakdown) = 'object'", name='ck_match_breakdown_object'),
        # Luôn biết điểm được tính bằng phiên bản thuật toán nào
        CheckConstraint('length(btrim(algorithm_version)) > 0', name='ck_match_algorithm_nonempty'),
        # Lấy các match của 1 tin mất, điểm cao xếp trước
        Index('ix_matches_lost_score', lost_report_id, score.desc()),
        # Lấy các match của 1 tin nhặt, điểm cao xếp trước
        Index('ix_matches_found_score', found_report_id, score.desc()),
        # ADMIN xem danh sách match, mới tính xếp trước
        Index('ix_matches_calculated_at', calculated_at.desc()),
    )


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
    __table_args__ = (
        # Chỉ cho phép 7 trạng thái này
        CheckConstraint("status IN ('PENDING', 'UNDER_REVIEW', 'APPROVED', 'REJECTED', 'WITHDRAWN', 'CANCELLED', 'COMPLETED')", name='ck_claim_status'),
        # Gửi claim phải có lý do
        CheckConstraint('length(btrim(reason)) > 0', name='ck_claim_reason_nonempty'),
        # Lý do báo "gặp rồi nhưng đồ không khớp": không báo thì để NULL, có báo thì phải ghi lý do
        CheckConstraint('handover_dispute_note IS NULL OR length(btrim(handover_dispute_note)) > 0', name='ck_claim_dispute_note_nonempty'),
        # Có lý do không khớp thì phải biết ai báo, và ngược lại; không báo thì cả 2 cột để NULL
        # VD bị từ chối: có lý do "sai màu" mà không có người báo -> (false) = (true) -> sai
        CheckConstraint('(handover_dispute_note IS NULL) = (handover_disputed_by IS NULL)', name='ck_claim_dispute_complete'),
        # Claim đã duyệt, từ chối hoặc hoàn tất thì phải biết ADMIN nào xử lý
        CheckConstraint("status NOT IN ('APPROVED', 'REJECTED', 'COMPLETED') OR reviewed_by IS NOT NULL", name='ck_claim_reviewed_required'),
        # Mỗi người chỉ có 1 claim cho mỗi tin nhặt, chặn cả khi bấm gửi 2 lần cùng lúc
        UniqueConstraint('claimant_id', 'found_report_id', name='uq_claim_claimant_found'),
        # Tìm claim của 1 tin nhặt theo trạng thái. VD: tin này đã có claim APPROVED chưa
        Index('ix_claims_found_status', 'found_report_id', 'status'),
        # postgresql_where = WHERE của index: chỉ đưa các dòng thỏa điều kiện vào index, unique chỉ xét các dòng đó
        # Tìm các claim gửi từ cùng 1 tin mất. VD: An mất ví, 2 claim ví nhặt được; nhận lại được 1 cái thì hủy claim kia
        # Tìm các claim gửi từ cùng 1 tin mất
        # VD: An mất 1 cái ví, gửi 2 claim cho 2 tin nhặt giống ví mình; nhận lại được ví rồi thì hủy claim còn lại
        # Claim không gắn tin mất (lost_report_id = NULL): không cần đưa vào index vì không ai tìm theo nó
        # (người mất chưa đăng tin, thấy tin nhặt là claim luôn). Claim đó vẫn nằm trong bảng như bình thường
        Index('ix_claims_lost', lost_report_id, postgresql_where=lost_report_id.is_not(None)),
        # Xem claim tôi đã gửi, mới nhất trước
        Index('ix_claims_claimant_created', claimant_id, created_at.desc()),
        # Tìm claim theo ADMIN đã xử lý
        Index('ix_claims_reviewer', reviewed_by, postgresql_where=reviewed_by.is_not(None)),
        # ADMIN lọc claim theo trạng thái, mới nhất trước. VD: các claim đang PENDING
        Index('ix_claims_status_created', status, created_at.desc()),
        # VD "Ví A" có 3 claim REJECTED, PENDING, APPROVED: vẫn được, vì chỉ có 1 dòng APPROVED
        # Mỗi tin nhặt chỉ trả cho 1 người: tối đa 1 claim COMPLETED
        Index('uq_claims_one_completed_per_found', found_report_id, unique=True, postgresql_where=text("status = 'COMPLETED'")),
        # Mỗi tin nhặt tối đa 1 claim APPROVED, chặn cả khi 2 ADMIN duyệt cùng lúc
        Index('uq_claims_one_approved_per_found', found_report_id, unique=True, postgresql_where=text("status = 'APPROVED'")),
    )


class ClaimEvidence(Base):
    """Bảng claim_evidence: bằng chứng người yêu cầu bổ sung để chứng minh quyền sở hữu."""
    __tablename__ = 'claim_evidence'
    id = uuid_pk()
    claim_id = Column(UUID(as_uuid=True), ForeignKey('claims.id', ondelete='RESTRICT', name='fk_evidence_claim'), nullable=False)
    evidence_text = Column(Text, nullable=False)
    file_reference = Column(Text)
    created_at = timestamp()
    __table_args__ = (
        # Bằng chứng phải có nội dung
        CheckConstraint('length(btrim(evidence_text)) > 0', name='ck_evidence_text_nonempty'),
        # Lấy các bằng chứng của 1 claim, theo thời gian gửi
        Index('ix_evidence_claim_created', claim_id, created_at.desc()),
    )


class HandoverRecord(Base):
    """Bảng handover_records: biên bản bàn giao đồ cho một claim đã được duyệt.

    Mỗi claim có tối đa một biên bản; ghi người xác nhận, thời điểm và hình thức bàn giao.
    """
    __tablename__ = 'handover_records'
    id = uuid_pk()
    # unique=True: mỗi claim chỉ có 1 biên bản bàn giao
    claim_id = Column(UUID(as_uuid=True), ForeignKey('claims.id', ondelete='RESTRICT', name='fk_handover_claim'), nullable=False, unique=True)
    verified_by = Column(UUID(as_uuid=True), ForeignKey('users.id', ondelete='RESTRICT', name='fk_handover_verifier'), nullable=False)
    handed_over_at = timestamp()
    method = Column(String(20), nullable=False)
    confirmation_note = Column(Text)
    created_at = timestamp()
    __table_args__ = (
        # Chỉ có 2 hình thức: hai bên tự gặp nhau, hoặc có ADMIN chứng kiến
        CheckConstraint("method IN ('IN_PERSON', 'ADMIN_ASSISTED')", name='ck_handover_method'),
        # Xem biên bản do 1 ADMIN xác nhận, mới nhất trước
        Index('ix_handover_verified_by_date', verified_by, handed_over_at.desc()),
    )
