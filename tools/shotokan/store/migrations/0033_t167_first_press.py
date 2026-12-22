r"""0033 (2026-12-21, T-167): the oki string's first press, and its real meaty timing.

oki_strings.kind 'meaty' marked the first real press of an oki string whatever its timing (a late dive kick read as a
meaty beaten by a reversal). This renames the stored kind to 'first press' (no capture needed; also the oki string rows
of sets ingested before this migration).

New oki_strings columns (schema.sql; `ensure()` adds them before this runs): wake_active (the first press's first active
frame minus the defender's first free frame) and meaty (1 / 0). They need the capture frames, and strings whose first
press became active more than shared_core_turns.OKI_WINDOW (12) frames after the wake-up are no longer oki, so the
strings must be rebuilt: run `py tools\turns_backfill.py history\sf6.db --workers 8`, then the steps that read the
strings (ARCHITECTURE.md, "Oki strings and after-block decisions"). Safe to run again.
"""


def up(con):
    n = con.execute("UPDATE oki_strings SET kind = 'first press' WHERE kind = 'meaty'").rowcount
    m = con.execute("SELECT COUNT(*) FROM oki_strings WHERE kind = 'first press' AND wake_active IS NULL").fetchone()[0]
    print(f"  0033: {n} oki_strings rows renamed meaty -> first press")
    if m:
        print(rf"  0033: {m} first presses have no wake-up timing yet; run py tools\turns_backfill.py history\sf6.db --workers 8 "
              r"and the steps after it (work\t167\after.md)")
