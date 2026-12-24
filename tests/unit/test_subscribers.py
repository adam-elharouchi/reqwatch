from datetime import datetime

import pytest

from reqwatch.subscribers import SUBSCRIBERS_FILE, hash_email, load_subscribers

ENTRY = """
  - email: {email}
    confirmed_at: {confirmed}
    families: [DATA_ANALYTICS]
    levels: [NEW_GRAD]
    buckets: [{bucket}]
"""


def write(tmp_path, *entries, email="$ADMIN_EMAIL", confirmed="2026-12-24", bucket="BOSTON"):
    path = tmp_path / "subscribers.yaml"
    entries = entries or (ENTRY.format(email=email, confirmed=confirmed, bucket=bucket),)
    path.write_text("subscribers:" + "".join(entries))
    return path


def test_the_committed_file_is_valid_and_has_no_address(monkeypatch):
    monkeypatch.setenv("ADMIN_EMAIL", "me@example.com")
    assert len(load_subscribers()) == 1
    assert "@" not in SUBSCRIBERS_FILE.read_text()


def test_address_and_date_are_read(tmp_path, monkeypatch):
    monkeypatch.setenv("ADMIN_EMAIL", "me@example.com")
    [subscriber] = load_subscribers(write(tmp_path))
    assert subscriber.email == "me@example.com"
    assert subscriber.confirmed_at == datetime.fromisoformat("2026-12-24T00:00:00-05:00")


def test_a_missing_address_matters_only_once_confirmed(tmp_path, monkeypatch):
    monkeypatch.setenv("ADMIN_EMAIL", "")
    assert load_subscribers(write(tmp_path, confirmed="")) == []
    with pytest.raises(ValueError, match="no address"):
        load_subscribers(write(tmp_path))


def test_bad_files_are_refused(tmp_path, monkeypatch):
    monkeypatch.setenv("ADMIN_EMAIL", "me@example.com")
    entry = ENTRY.format(email="a@example.com", confirmed="", bucket="BOSTON")
    with pytest.raises(ValueError, match="second subscriber"):
        load_subscribers(write(tmp_path, entry, entry))
    with pytest.raises(ValueError, match="buckets must be"):
        load_subscribers(write(tmp_path, bucket="UNKNOWN"))
    with pytest.raises(ValueError, match="confirmed_at"):
        load_subscribers(write(tmp_path, confirmed="yes please"))


def test_hash_ignores_case_and_needs_a_real_key(monkeypatch):
    monkeypatch.setenv("EMAIL_HASH_KEY", "k" * 32)
    assert hash_email("A@Example.com ") == hash_email("a@example.com")
    monkeypatch.setenv("EMAIL_HASH_KEY", "short")
    with pytest.raises(ValueError, match="EMAIL_HASH_KEY"):
        hash_email("a@example.com")
