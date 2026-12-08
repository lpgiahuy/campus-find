"""Shared Enums (UserRole, ReportStatus, ClaimStatus, MatchLevel, HandoverMethod)."""

from enum import StrEnum


class UserRole(StrEnum):
    """Vai trò người dùng trong hệ thống: ADMIN (quản trị) hoặc USER (người dùng thường)."""
    ADMIN = "ADMIN"
    USER = "USER"


class LostReportStatus(StrEnum):
    """Trạng thái tin báo mất: OPEN (đang tìm), RESOLVED (đã tìm lại được), CLOSED (đã đóng)."""
    OPEN = "OPEN"
    RESOLVED = "RESOLVED"
    CLOSED = "CLOSED"


class FoundReportStatus(StrEnum):
    """Trạng thái tin nhặt được: OPEN (đang chờ chủ), RETURNED (đã trả), CLOSED (đã đóng)."""
    OPEN = "OPEN"
    RETURNED = "RETURNED"
    CLOSED = "CLOSED"


class ClaimStatus(StrEnum):
    """Trạng thái vòng đời của yêu cầu nhận đồ (claim).

    PENDING, UNDER_REVIEW, APPROVED, REJECTED, WITHDRAWN, CANCELLED, COMPLETED.
    """
    PENDING = "PENDING"
    UNDER_REVIEW = "UNDER_REVIEW"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    WITHDRAWN = "WITHDRAWN"
    CANCELLED = "CANCELLED"
    COMPLETED = "COMPLETED"


class HandoverMethod(StrEnum):  # khớp ck_handover_method
    """Hình thức bàn giao đồ: IN_PERSON (hai bên gặp trực tiếp) hoặc ADMIN_ASSISTED (qua ADMIN)."""
    IN_PERSON = "IN_PERSON"
    ADMIN_ASSISTED = "ADMIN_ASSISTED"


class MatchLevel(StrEnum):
    """Mức độ khớp của một cặp tin mất/nhặt theo điểm: HIGH, MEDIUM, LOW."""
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"


class SortOrder(StrEnum):
    """Chiều sắp xếp kết quả danh sách: asc (tăng dần) hoặc desc (giảm dần)."""
    ASC = "asc"
    DESC = "desc"
