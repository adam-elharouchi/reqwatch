import subprocess
import sys

import pytest

from reqwatch.config import load_companies, user_agent


def write(path, *rows):
    path.write_text("companies:\n" + "".join(f"  - {row}\n" for row in rows))
    return path


def test_the_committed_company_list_is_valid():
    assert load_companies()


@pytest.mark.parametrize(
    ("rows", "message"),
    [
        (["{name: A, ats: workday, token: a}"], "unknown job board"),
        (["{name: A, ats: lever, token: a, region: asia}"], "unknown region"),
        (["{name: A, ats: lever, token: a}", "{name: B, ats: lever, token: a}"], "listed twice"),
    ],
)
def test_bad_company_lists_are_refused(tmp_path, rows, message):
    with pytest.raises(ValueError, match=message):
        load_companies(write(tmp_path / "companies.yaml", *rows))


def test_user_agent_includes_the_contact_only_when_set(monkeypatch):
    monkeypatch.setenv("CONTACT_EMAIL", "")
    assert user_agent() == "Reqwatch/1.0"
    monkeypatch.setenv("CONTACT_EMAIL", "me@example.com")
    assert user_agent() == "Reqwatch/1.0 (me@example.com)"


@pytest.mark.parametrize(
    "module", ["db.migrate", "companies", "ingest", "digest.__main__", "stats", "subscribers"]
)
def test_every_command_reads_the_env_file(module):
    """Settings load when reqwatch.config is imported, so each command has to import it."""
    code = f"import sys, reqwatch.{module}; sys.exit('reqwatch.config' not in sys.modules)"
    assert subprocess.run([sys.executable, "-c", code]).returncode == 0
