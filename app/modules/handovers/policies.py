"""Điều kiện lập biên bản theo từng hình thức bàn giao."""
from abc import ABC, abstractmethod

from app.core.exceptions import ConflictError
from app.db.models import Claim
from app.shared.enums import HandoverMethod


class HandoverPolicy(ABC):
    """Lớp trừu tượng: mỗi hình thức bàn giao có điều kiện riêng trước khi lập biên bản."""

    @abstractmethod
    def ensure_ready(self, claim: Claim) -> None:
        """Kiểm tra claim đã đủ điều kiện lập biên bản.

        Input:
            claim (Claim): Claim đã khóa.
        Output:
            None.
        Raises:
            ConflictError: Chưa đủ điều kiện.
        """


class InPersonPolicy(HandoverPolicy):
    """ADMIN không có mặt, nên cần chính hai bên xác nhận trong ứng dụng."""

    def ensure_ready(self, claim: Claim) -> None:
        """Yêu cầu cả hai bên đã xác nhận giao nhận.

        Input:
            claim (Claim): Claim đã khóa.
        Output:
            None.
        Raises:
            ConflictError: Hai bên chưa cùng xác nhận.
        """
        if not (
            claim.claimant_handover_confirmed_at and claim.finder_handover_confirmed_at
        ):
            raise ConflictError("Hai bên chưa cùng xác nhận đã giao nhận")


class AdminAssistedPolicy(HandoverPolicy):
    """ADMIN chứng kiến trực tiếp, không bắt buộc hai bên xác nhận."""

    def ensure_ready(self, claim: Claim) -> None:
        """Không có điều kiện bổ sung.

        Input:
            claim (Claim): Claim đã khóa.
        Output:
            None.
        """


HANDOVER_POLICIES: dict[HandoverMethod, HandoverPolicy] = {
    HandoverMethod.IN_PERSON: InPersonPolicy(),
    HandoverMethod.ADMIN_ASSISTED: AdminAssistedPolicy(),
}
