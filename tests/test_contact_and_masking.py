import pytest

from leadflow.contact import find_emails, normalize_email, normalize_handle, normalize_phone
from leadflow.masking import mask_obj, mask_text


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("9876543210", "+919876543210"),
        ("09876543210", "+919876543210"),
        ("+91 98765-43210", "+919876543210"),
        ("919876543210", "+919876543210"),
        ("0091 98765 43210", "+919876543210"),
        ("+1 (415) 555-0100", "+14155550100"),
        ("12345", None),
        ("", None),
    ],
)
def test_phone_normalisation_produces_one_canonical_key(raw, expected):
    assert normalize_phone(raw) == expected


def test_email_and_handle_normalisation():
    assert normalize_email("  Foo.Bar@Example.COM ") == "foo.bar@example.com"
    assert normalize_email("not-an-email") is None
    assert normalize_handle("@Some_User") == "some_user"
    assert find_emails("mail a@b.co or A@B.CO") == ["a@b.co"]


def test_mask_text_hides_emails_and_phones():
    masked = mask_text("I am riya@shop.in, call +91 98765 43210")

    assert "riya@shop.in" not in masked
    assert "98765" not in masked
    assert "r***@shop.in" in masked
    assert "***10" in masked


def test_mask_obj_is_recursive_and_does_not_mutate_input():
    original = {"a": ["x@y.io"], "b": {"c": "9876543210"}, "n": 3}

    masked = mask_obj(original)

    assert original["a"] == ["x@y.io"]
    assert masked == {"a": ["x***@y.io"], "b": {"c": "***10"}, "n": 3}
