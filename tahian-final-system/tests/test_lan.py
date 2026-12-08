"""Phone access: the LAN launcher never enables the debugger, and its advice catches the usual mistakes."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import run_lan  # noqa: E402


def test_launcher_binds_to_the_network_with_debug_and_reloader_off(monkeypatch):
    seen = {}

    class FakeApp:
        config = {"APP_BASE_URL": "http://192.168.1.20:5000", "SESSION_COOKIE_SECURE": False}

        def run(self, **options):
            seen.update(options)

    monkeypatch.setattr(run_lan, "create_app", lambda: FakeApp())
    monkeypatch.setenv("FLASK_DEBUG", "1")                         # even when the environment asks for debug
    monkeypatch.setattr(sys, "argv", ["run_lan.py", "--port", "5055"])
    run_lan.main()
    assert seen == {"host": "0.0.0.0", "port": 5055, "debug": False, "use_reloader": False}


def test_advice_for_a_phone():
    assert run_lan.advice("http://127.0.0.1:5000", "192.168.1.20", 5000, False)[1].startswith("Set  APP_BASE_URL=http://192.168.1.20:5000")
    assert any("ITSELF" in note for note in run_lan.advice("http://localhost:5000", None, 5000, False))
    assert any("does not contain" in note for note in run_lan.advice("http://192.168.1.99:5000", "192.168.1.20", 5000, False))
    assert any("SESSION_COOKIE_SECURE" in note for note in run_lan.advice("http://192.168.1.20:5000", "192.168.1.20", 5000, True))
    assert run_lan.advice("http://192.168.1.20:5000", "192.168.1.20", 5000, False) == []


def test_lan_address_is_an_address_or_none():
    address = run_lan.lan_address()
    assert address is None or address.count(".") == 3
