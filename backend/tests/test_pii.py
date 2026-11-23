from pathlib import Path

import pytest

from app.kb.chunking import load_kb
from app.kb.resolved_tickets import load_resolved_tickets
from app.pii import MaskedText, mask_pii, mask_secrets

REPO_KB_DIR = Path(__file__).resolve().parents[2] / "kb"


# --- Secrets ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("my password is Summer2026!", "my password is [SECRET]"),
        ("Password: hunter2", "Password: [SECRET]"),
        ("password: letmein", "password: [SECRET]"),
        ("pwd=Tr0ub4dor&3", "pwd=[SECRET]"),
        ('the passcode is "blue horse"', "the passcode is [SECRET]"),
        ("my PIN is 4821", "my PIN is [SECRET]"),
        ("api_key = abc123def456", "api_key = [SECRET]"),
        ("MFA code 482913", "MFA code [SECRET]"),
        ("verification code: 1234", "verification code: [SECRET]"),
        ("key AKIAIOSFODNN7EXAMPLE leaked", "key [SECRET] leaked"),
        ("use sk-ant-REDACTEDexampleKEY1234 now", "use [SECRET] now"),
        (
            "Authorization: Bearer abcdefghijklmnopqrstuvwxyz123456",
            "Authorization: [SECRET]",
        ),
        (
            "token eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.dozjgNryP4J3jVmNHl0w5N",
            "token [SECRET]",
        ),
        (
            "-----BEGIN RSA PRIVATE KEY-----\nMIIEow\n-----END RSA PRIVATE KEY-----",
            "[SECRET]",
        ),
    ],
)
def test_secrets_are_masked(text, expected):
    result = mask_secrets(text)
    assert result.text == expected
    assert result.counts["secret"] >= 1


@pytest.mark.parametrize(
    "text",
    [
        "my password is expired",
        "the password is wrong again",
        "password reset didn't work",
        "Choose a new password that meets the password policy.",
        "I forgot my password",
        "here is my password so you can test it",
        "error code 500 on the login page",
        "Windows event 4740 shows the lockout source",
        "my bus pass is 2026 edition",
    ],
)
def test_ordinary_password_sentences_are_kept(text):
    assert mask_secrets(text).text == text


# --- Sensitive PII ---------------------------------------------------------------------


def test_card_numbers_that_pass_the_checksum_are_masked():
    text = "card 4111 1111 1111 1111 and 4111-1111-1111-1111"
    result = mask_secrets(text)
    assert result.text == "card [CARD] and [CARD]"
    assert result.counts["card"] == 2


def test_long_numbers_that_fail_the_checksum_are_kept():
    text = "order 1234567890123 shipped"
    assert mask_secrets(text).text == text


def test_ssn_is_masked():
    assert mask_secrets("SSN 123-45-6789 on file").text == "SSN [SSN] on file"


def test_mask_secrets_keeps_contact_details():
    text = "email me at priya.nair@corp.example or 408-555-0199"
    assert mask_secrets(text).text == text


# --- Contact PII -----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("mail priya.nair@corp.example today", "mail [EMAIL] today"),
        ("call 408-555-0199", "call [PHONE]"),
        ("call (408) 555-0199", "call [PHONE]"),
        ("call +1 408 555 0199", "call [PHONE]"),
        ("call +44 20 7946 0958", "call [PHONE]"),
    ],
)
def test_contact_details_are_masked(text, expected):
    assert mask_pii(text).text == expected


def test_known_names_and_usernames_are_masked():
    text = "Priya Nair (priya.nair) says Priya can't log in. Nair is out tomorrow."
    result = mask_pii(text, names=["Priya Nair"], usernames=["priya.nair"])
    assert result.text == "[NAME] ([USERNAME]) says [NAME] can't log in. [NAME] is out tomorrow."
    assert result.counts == {"name": 3, "username": 1}


def test_short_names_are_ignored():
    assert mask_pii("Al is fine", names=["Al"]).text == "Al is fine"


def test_mask_pii_masks_everything_together():
    text = "VPN fails. Email me at priya@corp.example. My password is Summer2026!"
    result = mask_pii(text)
    assert result.text == "VPN fails. Email me at [EMAIL]. My password is [SECRET]"
    assert result.counts == {"email": 1, "secret": 1}


# --- Internal data must be kept --------------------------------------------------------


@pytest.mark.parametrize(
    "text",
    [
        "See KB-0001 and RT-0042",
        "Ticket INC-1001 and REQ-1002",
        "Desk port 3B-14 is dead",
        "Gateway 10.20.30.40 unreachable, server app-01.corp.local",
        "Since 2026-11-13 at 09:30",
        "Version 1.2.3 and build 2026.11.13",
        "Asset tag LT-48213",
        "Windows event 4740",
    ],
)
def test_internal_data_is_kept(text):
    assert mask_pii(text).text == text


# --- Behaviour -------------------------------------------------------------------------


def test_masking_twice_changes_nothing():
    once = mask_pii("password: hunter2, mail a@b.example, call 408-555-0199")
    twice = mask_pii(once.text)
    assert twice.text == once.text
    assert twice.counts == {}


def test_masked_text_can_only_come_from_the_masker():
    with pytest.raises(TypeError, match="only be created by"):
        MaskedText(text="raw ticket text", counts={})
    assert str(mask_pii("hello")) == "hello"


# --- Repository content ----------------------------------------------------------------


@pytest.mark.skipif(not REPO_KB_DIR.is_dir(), reason="repo kb/ folder not available")
def test_repo_kb_and_tickets_contain_no_detectable_pii():
    texts = {doc.doc_id: f"{doc.title}\n{doc.body}" for doc in load_kb(REPO_KB_DIR)}
    for ticket in load_resolved_tickets(REPO_KB_DIR / "resolved_tickets.json"):
        texts[ticket.id] = f"{ticket.title}\n{ticket.description}\n{ticket.resolution}"

    found = {doc_id: dict(mask_pii(text).counts) for doc_id, text in texts.items()}
    assert {doc_id: counts for doc_id, counts in found.items() if counts} == {}
