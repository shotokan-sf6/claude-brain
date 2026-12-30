"""T-302: a script that shipped code imports ships too, and `code check` names an import a repo copy can't find. Made-up folders only."""
import pytest
from shotokan import cli, codesync as CS


@pytest.fixture
def home(tmp_path, monkeypatch):
    def put(rel, text): p = tmp_path / rel; p.parent.mkdir(parents=True, exist_ok=True); p.write_text(text, encoding="utf-8"); return p
    put("tools/lethal.py", "import os\n"); put("repos/tools/tools/lethal.py", "import os\n"); put("repos/brain/tools/lethal.py", "import os\n")
    monkeypatch.setattr(CS, "HOME", str(tmp_path)); monkeypatch.setattr(CS, "SRC", str(tmp_path / "tools"))
    monkeypatch.setattr(CS, "REPOS", [str(tmp_path / "repos/tools/tools"), str(tmp_path / "repos/brain/tools")])
    monkeypatch.setattr(CS, "_who", lambda: ("", "", "", "", ""))
    return put


def test_a_new_script_ships_when_shipped_code_imports_it_also_through_another(home):
    home("tools/lethal.py", "def f():\n    import charge as C\n"); home("tools/charge.py", "from stocks import n\n"); home("tools/stocks.py", "n = 1\n"); home("tools/scratch.py", "x = 1\n")
    assert CS.changed() == ["charge.py", "lethal.py", "stocks.py"]
    CS.sync(); assert CS.changed() == [] and CS.missing_modules() == []


def test_a_new_package_file_brings_its_script_along(home):
    home("tools/shotokan/carry.py", "import charge\n"); home("tools/charge.py", "a = 1\n")
    assert [r.replace("\\", "/") for r in CS.changed()] == ["charge.py", "shotokan/carry.py"]


def test_a_private_script_never_ships_but_its_import_is_named(home):
    home("tools/lethal.py", "import secret\n"); home("tools/secret.py", f"# {CS.LOCAL_MARK}\n")
    assert CS.changed() == ["lethal.py"]; CS.sync()
    assert [m.rsplit(": ", 1)[1] for m in CS.missing_modules()] == ["imports secret.py, which isn't there"] * 2


def test_check_and_ship_name_it(home, capsys):
    home("tools/charge.py", "a = 1\n"); home("repos/brain/tools/lethal.py", "import os, charge, numpy\n")
    assert len(CS.check()) == 1 and "imports charge.py" in capsys.readouterr().out
    assert any("T-302" in name for name, _ in CS.CHECKS)


@pytest.mark.parametrize("sub", ["sync", "check", "changed"])
def test_help_shows_help_and_does_nothing(home, monkeypatch, capsys, sub):
    for f in ("sync", "check", "changed"): monkeypatch.setattr(CS, f, lambda *a: pytest.fail("it ran"))
    cli.main(["code", sub, "--help"]); assert "code sync" in capsys.readouterr().out
