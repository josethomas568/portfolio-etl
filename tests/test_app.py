"""Run: pip install pytest && pytest  (GitHub and Gemini are faked)"""
import json
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parent.parent / "app.py")
REPO = {"name": "demo", "description": "d", "language": "Python", "html_url": "u", "fork": False}


@pytest.fixture(autouse=True)
def clean(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)  # the tracker file is written to the current folder
    st.cache_data.clear()


def analyze(github, reply="PROJECT: demo"):
    client = MagicMock()
    client.models.generate_content.return_value.text = reply
    with patch("requests.get", return_value=github), \
            patch("google.genai.Client", return_value=client):
        at = AppTest.from_file(APP, default_timeout=60).run()
        at.sidebar.text_input[0].set_value("someone")
        at.sidebar.text_input[1].set_value("key")
        at.text_area[0].set_value("Python job")
        next(b for b in at.button if "Execute" in b.label).click()
        at.run()
        assert not at.exception
        return at, client


def github(status=200, repos=()):
    return MagicMock(status_code=status, json=lambda: list(repos))


def test_analysis_is_shown_and_survives_a_rerun():
    at, client = analyze(github(repos=[REPO, {**REPO, "name": "forked", "fork": True}]))
    prompt = client.models.generate_content.call_args.kwargs["contents"]
    assert "demo" in prompt and "forked" not in prompt
    at.run()
    assert any("PROJECT: demo" in m.value for m in at.markdown)


@pytest.mark.parametrize("response, message", [
    (github(404), "not found"), (github(403), "rate limit"), (github(repos=[]), "no public")])
def test_github_failure_never_reaches_the_model(response, message):
    at, client = analyze(response)
    assert message in at.error[0].value
    client.models.generate_content.assert_not_called()


def test_tracker_opens_with_an_empty_match_score():
    Path("job_tracker.json").write_text(json.dumps(
        [{"Company": "A", "Role": "B", "Date": "2026-01-01", "Status": "Applied", "Match": None}]))
    assert not AppTest.from_file(APP, default_timeout=60).run().exception
