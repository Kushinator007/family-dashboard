"""Password hashes: checked with each codebase's real verify function, not assumed from parameters."""
import sys
from pathlib import Path

import pytest

from app import auth
from integration.passwords import to_original, verify_any

ORIGINAL_BACKEND = Path(__file__).resolve().parents[2] / ".reference" / "familyframe" / "backend"


@pytest.fixture(scope="module")
def original_auth():
    if not (ORIGINAL_BACKEND / "familyframe" / "services" / "auth.py").exists():
        pytest.skip("original FamilyFrame not prepared (python scripts/reference.py prepare)")
    sys.path.insert(0, str(ORIGINAL_BACKEND))
    try:
        from familyframe.services import auth as original
    finally:
        sys.path.remove(str(ORIGINAL_BACKEND))
    return original


def test_converted_production_hash_verifies_in_the_original(original_auth):
    stored = auth.hash_password("kitchen-table-42")
    converted = to_original(stored)
    assert original_auth.verify_password("kitchen-table-42", converted)
    assert not original_auth.verify_password("kitchen-table-43", converted)
    assert not original_auth.verify_password("", converted)


def test_original_hash_verifies_with_unified_check(original_auth):
    stored = original_auth.hash_password("garden-gate-17")
    assert verify_any("garden-gate-17", stored)
    assert not verify_any("garden-gate-18", stored)
    # production's own verify rejects the other format without crashing: that is why
    # the plan keeps ONE stored format (production's) instead of mixing them
    assert auth.verify_password("garden-gate-17", stored) is False


def test_unified_check_accepts_production_format_unchanged():
    stored = auth.hash_password("blue-bike-9")
    assert verify_any("blue-bike-9", stored) and not verify_any("blue-bike-8", stored)


@pytest.mark.parametrize("bad", ["", "scrypt$zz$zz", "bcrypt$a$b", "scrypt$16384$8$1$!!$!!",
                                 "scrypt$1024$1$1$AAAA$AAAA"])
def test_malformed_or_weakened_hashes_are_rejected(bad):
    assert verify_any("anything", bad) is False
