"""T-207: `code check` finds a private add-on's file in any repo folder, and the hand-made copies (tools\\batch, the game scripts) that
aren't ours any more; `code sync` never writes a private file. Made-up folders only."""
import os
from pathlib import Path

import pytest
from shotokan import codesync as CS


@pytest.fixture
def home(tmp_path, monkeypatch):
    def put(rel, text): p = tmp_path / rel; p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(text.encode()); return p
    for rel, text in {"tools/batch/record.py": "a = 1\n", "tools/batch/README.md": "long\n", "tools/batch/play.lua": "-- play\n", "tools/capture.lua": "-- v2\n", "tools/shotokan/x.py": "x = 1\n",
                      "repos/brain/tools/batch/record.py": "a = 1\r\n", "repos/brain/tools/batch/README.md": "short\n", "repos/brain/tools/batch/only_there.py": "z\n",
                      "repos/brain/mods/autorun/capture.lua": "-- v2\n", "repos/brain/tools/shotokan/x.py": "x = 1\n", "repos/mods/autorun/play.lua": "-- play\n",
                      "repos/tools/batch/record.py": "a = 1\n", "repos/tools/tools/shotokan/x.py": "x = 1\n", "Docker/web/a.html": "<p>\n"}.items(): put(rel, text)
    monkeypatch.setattr(CS, "HOME", str(tmp_path)); monkeypatch.setattr(CS, "SRC", str(tmp_path / "tools")); monkeypatch.setattr(CS, "REPOS", [str(tmp_path / "repos/brain/tools")])
    monkeypatch.setattr(CS, "_who", lambda: ("", "ThePlayer", "", "", ""))
    CS.put = put
    yield tmp_path
    del CS.put


def names(paths): return [os.path.relpath(p, CS.HOME).replace(os.sep, "/") for p in paths]


def test_copies_in_step_say_nothing(home, capsys):
    assert CS.hand_copies()[0] == [] and names(n.split(": ")[0] for n in CS.hand_copies()[1]) == ["repos/brain/tools/batch/README.md"] and CS.local_only() == []
    assert CS.check() == [] and "may be on purpose" in capsys.readouterr().out


def test_a_batch_or_lua_copy_that_differs_is_named(home, capsys):
    """the tools repo keeps batch\\ beside tools\\, claude-brain inside it; which side is newer isn't known, so it isn't said"""
    CS.put("tools/batch/record.py", "a = 2\n"); CS.put("tools/capture.lua", "-- v3\n"); CS.put("tools/batch/play.lua", "-- play 2\n")
    assert names(CS.hand_copies()[0]) == ["repos/brain/tools/batch/record.py", "repos/brain/mods/autorun/capture.lua", "repos/mods/autorun/play.lua", "repos/tools/batch/record.py"]
    assert len(CS.check()) == 4; out = capsys.readouterr().out; assert "which one is newer" in out and "again" not in out


def test_a_batch_script_a_repo_doesnt_have_is_a_note(home):
    CS.put("tools/batch/phase.py", "p = 1\n"); different, notes = CS.hand_copies()
    assert different == [] and [n.rsplit(": ", 1)[1] for n in notes if "has no" in n] == ["has no phase.py"] * 2 and CS.check() == []


def test_code_ship_names_every_check_by_itself(home):
    from shotokan import codeship as SH
    CS.put("repos/tools/batch/record.py", "a = 0\n"); CS.put("repos/mods/notes.md", f"{CS.LOCAL_MARK}\n")
    found = {name: fn() for name, fn in SH.default_checks() if "skills" not in name and "agents" not in name}
    hit = {name: names(v) for name, v in found.items() if v}
    assert len(hit) == 2 and [v for k, v in hit.items() if "by hand" in k] == [["repos/tools/batch/record.py"]] and [v for k, v in hit.items() if "private add-on" in k] == [["repos/mods/notes.md"]]


def test_an_anonymized_copy_is_the_same(home):
    CS.put("tools/batch/record.py", "# ThePlayer\n"); [CS.put(f"repos/{d}/batch/record.py", "# <player>\n") for d in ("brain/tools", "tools")]; assert CS.hand_copies()[0] == []


@pytest.mark.parametrize("where", ["repos/brain/mods/autorun/menu.lua", "repos/mods/notes.md", "repos/brain/tools/batch/new.py", "Docker/web/static/x.zip.txt"])
def test_a_private_file_is_found_wherever_it_was_copied(home, where):
    CS.put(where, f"-- {CS.LOCAL_MARK}: private\n"); assert names(CS.local_only()) == [where] and CS.check()


def test_code_sync_never_writes_a_private_file(home, capsys):
    CS.put("tools/shotokan/addon.py", f'"""{CS.LOCAL_MARK}"""\n'); CS.put("tools/shotokan/x.py", f"# {CS.LOCAL_MARK}\nx = 2\n")
    assert CS.changed() == [] and CS.sync(["shotokan/addon.py", "shotokan/x.py"]) == [] and not (home / "repos/brain/tools/shotokan/addon.py").exists()
    assert (home / "repos/brain/tools/shotokan/x.py").read_text() == "x = 1\n"


def test_this_file_and_the_module_dont_carry_the_mark():
    assert not [p for p in (Path(CS.__file__), Path(__file__)) if CS.LOCAL_MARK in p.read_text(encoding="utf-8")]
