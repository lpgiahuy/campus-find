"""Kiểm tra thiết kế OOP: lớp trừu tượng không tạo được đối tượng, lớp con override đủ."""

import importlib
import inspect
from pathlib import Path

import pytest

import app
from app.db.models import Claim
from app.modules.catalog.repository import CatalogItemRepository
from app.modules.catalog.service import (
    CatalogItemService,
    CategoryService,
    LocationService,
)
from app.modules.claims.actions import PartyAction
from app.modules.handovers.policies import HANDOVER_POLICIES, HandoverPolicy
from app.modules.matching.engine.scorer import DEFAULT_SCORER, BaseScorer
from app.modules.matching.schemas import MatchScoreBreakdown
from app.modules.matching.sides import SIDES, MatchSide
from app.modules.reports.repository import ReportRepository
from app.modules.reports.service import (
    FoundReportService,
    LostReportService,
    ReportService,
)
from app.shared.enums import HandoverMethod
from app.shared.repository import BaseRepository, SearchableRepository


@pytest.mark.parametrize(
    ("abstract_cls", "args"),
    [
        (BaseRepository, (None,)),
        (SearchableRepository, (None,)),
        (CatalogItemRepository, (None,)),
        (ReportRepository, (None,)),
        (CatalogItemService, (None,)),
        (ReportService, (None,)),
        (BaseScorer, ("x", 1.0)),
        (MatchSide, ()),
        (HandoverPolicy, ()),
        (PartyAction, ()),
    ],
)
def test_abstract_class_cannot_be_instantiated(abstract_cls, args):
    assert inspect.isabstract(abstract_cls)
    with pytest.raises(TypeError, match="abstract"):
        abstract_cls(*args)


def test_subclass_missing_override_cannot_be_instantiated():
    class IncompleteScorer(BaseScorer):
        def __init__(self):
            super().__init__(key="x", weight=1.0)

    with pytest.raises(TypeError, match="score"):
        IncompleteScorer()


def test_concrete_services_override_label():
    labels = [
        cls(None).get_label()
        for cls in (
            CategoryService,
            LocationService,
            LostReportService,
            FoundReportService,
        )
    ]
    assert labels == ["Danh mục", "Địa điểm", "Tin mất đồ", "Tin nhặt được đồ"]


def test_scorers_are_polymorphic_and_match_breakdown():
    assert all(isinstance(scorer, BaseScorer) for scorer in DEFAULT_SCORER.scorers)
    keys = [scorer.key for scorer in DEFAULT_SCORER.scorers]
    assert keys == list(MatchScoreBreakdown.model_fields)


def test_match_sides_mirror_each_other():
    lost, found = SIDES["lost"], SIDES["found"]
    assert lost.source_model is found.other_model
    assert lost.other_model is found.source_model
    assert lost.as_pair("L", "F") == found.as_pair("F", "L") == ("L", "F")


def test_every_handover_method_has_policy():
    assert set(HANDOVER_POLICIES) == set(HandoverMethod)
    # ADMIN_ASSISTED không đòi hỏi hai bên xác nhận.
    HANDOVER_POLICIES[HandoverMethod.ADMIN_ASSISTED].ensure_ready(Claim())


def test_encapsulation():
    # private: tên bị đổi (name mangling) nên không truy cập được từ ngoài lớp.
    assert not hasattr(DEFAULT_SCORER, "__scorers")
    # chỉ đọc: có property nhưng không gán được.
    with pytest.raises(AttributeError):
        DEFAULT_SCORER.scorers = ()
    # protected: session không còn nằm trong giao diện công khai của service.
    service = LostReportService(None)
    public = {name for name in vars(service) if not name.startswith("_")}
    assert public == set()


def test_subclasses_override_methods_only():
    """Lớp con chỉ override phương thức, không khai báo lại thuộc tính của lớp cha."""
    root = Path(app.__file__).parent
    classes = set()
    for path in root.rglob("*.py"):
        parts = path.relative_to(root.parent).with_suffix("").parts
        module = importlib.import_module(".".join(parts).removesuffix(".__init__"))
        classes |= {c for _, c in inspect.getmembers(module, inspect.isclass)}

    def attributes(cls):
        # model_config là cấu hình bắt buộc của Pydantic; tên __x__ do Python tự sinh.
        return {
            name
            for name, value in vars(cls).items()
            if not name.startswith(("__", "_abc_", "_sa_", "__pydantic"))
            and name != "model_config"
            and not inspect.isroutine(value)
        }

    violations = [
        f"{cls.__name__}.{name}"
        for cls in classes
        if cls.__module__.startswith("app.")
        for name in attributes(cls)
        if any(
            name in vars(base)
            for base in cls.__mro__[1:]
            if base.__module__.startswith("app.")
        )
    ]
    assert violations == []
