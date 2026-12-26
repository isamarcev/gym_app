"""Init data signature, catalog and CSV safety."""

import hashlib
import hmac
import json
from datetime import UTC
from datetime import datetime
from datetime import timedelta
from urllib.parse import urlencode

import pytest

from gymlog.application.exception import UnauthorizedError
from gymlog.application.interactors.api.queries.export_data import safe_cell
from gymlog.infrastructure.catalog.reader import JsonExerciseCatalog
from gymlog.infrastructure.telegram.init_data import HmacInitDataVerifier
from gymlog.infrastructure.telegram.init_data import InitDataConfig

TOKEN = "123456:TEST"
NOW = datetime(2026, 12, 26, 12, tzinfo=UTC)


def sign(signed_at: datetime, token: str = TOKEN, **extra: str) -> str:
    fields = {
        "auth_date": str(int(signed_at.timestamp())),
        "query_id": "AAE",
        "user": json.dumps({"id": 42, "first_name": "Ігор"}, ensure_ascii=False),
        **extra,
    }
    check = "\n".join(f"{k}={fields[k]}" for k in sorted(fields))
    secret = hmac.new(b"WebAppData", token.encode(), hashlib.sha256).digest()
    fields["hash"] = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
    return urlencode(fields)


VERIFIER = HmacInitDataVerifier(InitDataConfig(TOKEN))


def test_valid_signature():
    identity = VERIFIER.verify(sign(NOW, signature="x"), NOW + timedelta(minutes=4))
    assert (identity.telegram_id, identity.full_name) == (42, "Ігор")


@pytest.mark.parametrize(
    "init_data",
    [
        sign(NOW, token="999:OTHER"),
        sign(NOW).replace("42", "43"),
        sign(NOW - timedelta(minutes=6)),
        sign(NOW + timedelta(minutes=1)),
        "",
        "hash=%D1%8F",
    ],
)
def test_rejected(init_data):
    with pytest.raises(UnauthorizedError):
        VERIFIER.verify(init_data, NOW)


def test_no_token_means_nobody_gets_in():
    with pytest.raises(UnauthorizedError):
        HmacInitDataVerifier(InitDataConfig("")).verify(sign(NOW, token=""), NOW)


def test_catalog_is_consistent():
    entries = JsonExerciseCatalog().entries()
    keys = [e.key for e in entries]
    assert len(keys) == len(set(keys)) >= 100
    names = [n.casefold() for e in entries for n in {e.name, *e.aliases}]
    assert len(names) == len(set(names)), "an ambiguous name would break the import"
    assert all(e.step_g > 0 for e in entries)


def test_csv_formulas_are_defused():
    assert safe_cell("=1+1") == "'=1+1"
    assert safe_cell("@SUM") == "'@SUM"
    assert safe_cell("65") == "65"
    assert safe_cell(-5) == -5
