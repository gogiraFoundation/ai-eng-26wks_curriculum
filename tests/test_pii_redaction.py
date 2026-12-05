# tests/test_pii_redaction.py
import pytest
from src.pii.redactor import redact_pii


FAKE_PII = {
    "name": "Jane Q. Fake",
    "email": "jane.fake@example.com",
    "phone": "+1-555-555-0142",  # Updated to standard format with area code
    "card": "4095-2609-9393-4932",
}

SAMPLE = (
    f"Hello, my name is {FAKE_PII['name']}. "
    f"Please send my statement to {FAKE_PII['email']} "
    f"or call me on {FAKE_PII['phone']}. "
    f"My card number is {FAKE_PII['card']}."
)


def test_original_pii_absent_from_output():
    redacted = redact_pii(SAMPLE)

    for key, value in FAKE_PII.items():
        assert value not in redacted, f"{key} leaked: {value}"


def test_placeholders_present():
    redacted = redact_pii(SAMPLE)

    assert "<PERSON>" in redacted
    assert "<EMAIL>" in redacted
    assert "<PHONE>" in redacted
    assert "<CREDIT_CARD>" in redacted


def test_non_pii_text_preserved():
    text = "The quick brown fox jumps over the lazy dog."
    assert redact_pii(text) == text


def test_idempotent_on_clean_text():
    text = "No sensitive information here."
    assert redact_pii(redact_pii(text)) == text