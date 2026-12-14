import os
import subprocess
import sys

from sre_copilot.config import Settings


def test_settings_defaults(monkeypatch):
    # The session conftest blanks these for isolation; remove to test defaults.
    monkeypatch.delenv("SRE_COPILOT_PROMETHEUS_URL", raising=False)
    monkeypatch.delenv("SRE_COPILOT_CHROMA_PERSIST_DIR", raising=False)
    monkeypatch.delenv("SRE_COPILOT_LLM_API_KEY", raising=False)
    monkeypatch.delenv("SRE_COPILOT_SLACK_WEBHOOK_URL", raising=False)
    settings = Settings()
    assert settings.app_name == "sre-copilot"
    assert settings.environment == "development"
    assert settings.log_level == "info"
    assert settings.prometheus_url == "http://prometheus:9090"
    assert settings.prometheus_timeout_seconds == 5.0
    assert settings.metrics_window_minutes == 30
    assert settings.metrics_step_seconds == 60
    assert settings.slack_webhook_url is None


def test_settings_read_from_env(monkeypatch):
    monkeypatch.setenv("SRE_COPILOT_LOG_LEVEL", "debug")
    monkeypatch.setenv("SRE_COPILOT_SLACK_WEBHOOK_URL", "https://hooks.slack.com/services/T/B/x")
    settings = Settings()
    assert settings.log_level == "debug"
    assert settings.slack_webhook_url == "https://hooks.slack.com/services/T/B/x"


def test_settings_ignores_unrelated_env(monkeypatch):
    monkeypatch.setenv("SRE_COPILOT_TOTALLY_UNKNOWN", "nope")
    settings = Settings()
    assert not hasattr(settings, "totally_unknown")


def test_app_rejects_invalid_log_level_with_a_clear_readable_message(tmp_path):
    """Issue #6: a bad SRE_COPILOT_LOG_LEVEL must fail fast with one readable
    line, not a raw traceback from deep inside logging.basicConfig that never
    even names the offending setting.

    Run in a fresh subprocess: under pytest, logging.basicConfig() is already
    a no-op (pytest's own log-capture plugin has already attached a handler
    to the root logger), which would mask the bug this test targets.
    """
    env = {
        **os.environ,
        "SRE_COPILOT_LOG_LEVEL": "bogus",
        "SRE_COPILOT_CHROMA_PERSIST_DIR": str(tmp_path / "chroma"),
        "SRE_COPILOT_PROMETHEUS_URL": "",
        "SRE_COPILOT_LLM_API_KEY": "",
        "SRE_COPILOT_SLACK_WEBHOOK_URL": "",
    }
    result = subprocess.run(
        [sys.executable, "-I", "-c", "import sre_copilot.main"],
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
    )

    assert result.returncode != 0, "expected app startup to fail on a bad log level"
    last_line = result.stderr.strip().splitlines()[-1]
    assert "SRE_COPILOT_LOG_LEVEL" in last_line.upper()
    # The traceback itself may span many lines; the final, readable message
    # that names the problem must be exactly one line.
    assert "\n" not in last_line
