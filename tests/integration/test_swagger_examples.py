"""Dữ liệu điền sẵn trên Swagger phải hợp lệ và mô tả không lộ chữ nội bộ."""

import pytest
from pydantic import ValidationError

from app.main import app
from app.modules.auth.schemas import LoginRequest, RegisterRequest
from app.modules.catalog.schemas import (
    CategoryCreate,
    CategoryPatch,
    CategoryUpdate,
    LocationCreate,
    LocationPatch,
    LocationUpdate,
)
from app.modules.claims.schemas import (
    ClaimApprove,
    ClaimCreate,
    ClaimReject,
    EvidenceCreate,
    HandoverDispute,
)
from app.modules.handovers.schemas import HandoverCreate
from app.modules.matching.engine.scorer import calculate_match_score
from app.modules.matching.schemas import FuzzyCheckRequest, MatchScoreRequest
from app.modules.reports.schemas import (
    FoundReportCreate,
    FoundReportPatch,
    LostReportCreate,
    LostReportPatch,
)
from app.modules.users.schemas import UserProfileUpdate, UserStatusUpdate
from app.shared import examples
from app.shared.enums import MatchLevel

SPEC = app.openapi()
OPERATIONS = [
    (f"{method.upper()} {path}", operation)
    for path, methods in SPEC["paths"].items()
    for method, operation in methods.items()
]


@pytest.mark.parametrize(
    ("schema", "example"),
    [
        (RegisterRequest, examples.REGISTER),
        *((LoginRequest, e["value"]) for e in examples.LOGIN.values()),
        (LostReportCreate, examples.LOST_CREATE),
        (FoundReportCreate, examples.FOUND_CREATE),
        (LostReportPatch, examples.LOST_PATCH),
        (FoundReportPatch, examples.FOUND_PATCH),
        (ClaimCreate, examples.CLAIM_CREATE),
        (EvidenceCreate, examples.EVIDENCE),
        (ClaimApprove, examples.APPROVE),
        (ClaimReject, examples.REJECT),
        (HandoverDispute, examples.DISPUTE),
        (HandoverCreate, examples.HANDOVER),
        (FuzzyCheckRequest, examples.SIMILARITY),
        (MatchScoreRequest, examples.SCORE),
        (CategoryCreate, examples.CATEGORY_CREATE),
        (CategoryUpdate, examples.CATEGORY_UPDATE),
        (CategoryPatch, examples.CATEGORY_PATCH),
        (LocationCreate, examples.LOCATION_CREATE),
        (LocationUpdate, examples.LOCATION_UPDATE),
        (LocationPatch, examples.LOCATION_PATCH),
        (UserProfileUpdate, examples.PROFILE),
        (UserStatusUpdate, examples.USER_STATUS),
    ],
)
def test_examples_are_valid(schema, example):
    schema.model_validate(example)


def test_example_reports_are_a_high_match():
    pair = MatchScoreRequest.model_validate(examples.SCORE)
    result = calculate_match_score(pair.lost, pair.found)
    assert result.level == MatchLevel.HIGH


def test_every_body_and_path_parameter_has_an_example():
    missing = []
    for name, operation in OPERATIONS:
        if name.startswith("DELETE"):  # cố ý để trống, tránh bấm nhầm xóa dữ liệu thật
            continue
        content = operation.get("requestBody", {}).get("content", {})
        for media in content.values():
            if not (media.get("examples") or media["schema"].get("examples")):
                missing.append(name)
        for param in operation.get("parameters", []):
            if param["in"] == "path" and not param["schema"].get("example"):
                missing.append(f"{name} {param['name']}")
    assert missing == []


def test_descriptions_do_not_leak_internal_text():
    text = str(SPEC)
    for leaked in ("{prefix}", "MAX_EVIDENCE", "Input:", "Output:", "(#1"):
        assert leaked not in text


def test_errors_are_documented_with_the_real_envelope():
    for name, operation in OPERATIONS:
        if "/api/v1" in name:
            schema = operation["responses"]["4XX"]["content"]["application/json"]["schema"]
            assert schema["$ref"].endswith("/ApiErrorResponse")
            assert "422" not in operation["responses"]


@pytest.mark.parametrize(
    ("schema", "field"),
    [
        (CategoryPatch, "name"),
        (CategoryPatch, "is_active"),
        (LocationPatch, "name"),
        (LocationPatch, "is_active"),
        (UserProfileUpdate, "full_name"),
    ],
)
def test_patch_rejects_null_for_required_columns(schema, field):
    with pytest.raises(ValidationError):
        schema.model_validate({field: None})
    assert schema.model_validate({}).model_dump(exclude_unset=True) == {}
