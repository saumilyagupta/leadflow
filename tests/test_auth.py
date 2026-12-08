import hashlib
import hmac

import pytest

from leadflow.auth import api_key_ok, sign, verify_signature
from leadflow.ratelimit import RateLimiter

SECRET = "s3cret"
BODY = b'{"object":"instagram"}'


def test_valid_signature_is_accepted():
    assert verify_signature(SECRET, BODY, sign(SECRET, BODY))


def test_signature_matches_the_format_meta_sends():
    expected = "sha256=" + hmac.new(SECRET.encode(), BODY, hashlib.sha256).hexdigest()
    assert sign(SECRET, BODY) == expected


@pytest.mark.parametrize("header", [None, "", "sha256=", "sha256=deadbeef", "md5=abc", "garbage"])
def test_missing_or_wrong_signature_is_rejected(header):
    assert not verify_signature(SECRET, BODY, header)


def test_signature_for_a_different_body_is_rejected():
    assert not verify_signature(SECRET, BODY + b" ", sign(SECRET, BODY))


def test_signature_with_a_different_secret_is_rejected():
    assert not verify_signature(SECRET, BODY, sign("other", BODY))


def test_unconfigured_secret_never_verifies_anything():
    assert not verify_signature(None, BODY, sign(SECRET, BODY))


def test_api_key_check_is_open_only_when_no_key_is_configured():
    assert api_key_ok(None, None)
    assert api_key_ok("k", "k")
    assert not api_key_ok("k", None)
    assert not api_key_ok("k", "K")


def test_rate_limiter_blocks_after_the_budget_and_recovers_after_the_window():
    now = [1000.0]
    limiter = RateLimiter(limit=3, window_s=60, clock=lambda: now[0])

    assert [limiter.allow("ip") for _ in range(4)] == [True, True, True, False]
    assert limiter.allow("other-ip")

    now[0] += 61
    assert limiter.allow("ip")


def test_rate_limiter_with_zero_limit_is_disabled():
    limiter = RateLimiter(limit=0, window_s=60)
    assert all(limiter.allow("ip") for _ in range(1000))


def test_rate_limiter_forgets_idle_clients_so_memory_stays_bounded():
    now = [0.0]
    limiter = RateLimiter(limit=5, window_s=10, clock=lambda: now[0], max_clients=100)
    for i in range(500):
        now[0] += 0.01
        limiter.allow("client-%d" % i)

    assert limiter.tracked_clients <= 100


def test_non_ascii_signature_header_is_rejected_not_crashed():
    assert verify_signature(SECRET, BODY, "sha256=éé") is False
