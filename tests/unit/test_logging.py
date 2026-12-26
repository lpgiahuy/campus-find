"""Log không được lộ mật khẩu, token hay tham số SQL."""

import io
import logging

import pytest
from sqlalchemy import create_engine, text

from app.core.logging import SafeLogFilter
from app.db.session import async_engine


def _render(msg, *args) -> str:
    record = logging.LogRecord("t", logging.INFO, __file__, 1, msg, args, None)
    assert SafeLogFilter().filter(record) is True
    return logging.Formatter("%(message)s").format(record)


@pytest.mark.parametrize(
    "msg, args",
    [
        ("password='s3cret'", ()),
        ("body: %s", ({"password": "s3cret"},)),
        ("password='%s' 100%%", ("s3cret",)),
        ("authorization: bearer %s", ("s3cret",)),
    ],
)
def test_filter_masks_message_and_args(msg, args):
    out = _render(msg, *args)
    assert "s3cret" not in out
    assert "******" in out


def test_filter_keeps_normal_records():
    assert _render("xin chào %s, %d%%", "An", 5) == "xin chào An, 5%"


def test_filter_does_not_raise_on_bad_format():
    record = logging.LogRecord("t", logging.INFO, __file__, 1, "%d", ("x",), None)
    assert SafeLogFilter().filter(record) is True


def test_app_engine_hides_sql_parameters():
    assert async_engine.sync_engine.hide_parameters is True


def test_hide_parameters_keeps_values_out_of_sql_log():
    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    logger = logging.getLogger("sqlalchemy.engine")
    old_level = logger.level
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    try:
        engine = create_engine(
            "sqlite://", hide_parameters=async_engine.sync_engine.hide_parameters
        )
        with engine.connect() as conn:
            conn.execute(text("SELECT :e, :h"), {"e": "a@uit.edu.vn", "h": "$argon2id$x"})
    finally:
        logger.removeHandler(handler)
        logger.setLevel(old_level)
    out = stream.getvalue()
    assert "SELECT" in out
    assert "a@uit.edu.vn" not in out and "$argon2id$x" not in out
