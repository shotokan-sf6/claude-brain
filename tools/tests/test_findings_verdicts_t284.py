"""T-284: the recount's prediction line reads every wording of a right call, and leaves ungraded sets out."""
import pytest
from shotokan.findings import _winner_called


@pytest.mark.parametrize("verdict, want", [
    ("Right winner, right score", True), ("Right winner, wrong score", True), ("Right result and score", True),
    ("Right (winner and score)", True), ("Correct (winner and score)", True),
    ("Wrong winner, wrong score", False), ("Wrong winner, right score", False), ("Wrong (winner); 3 games", False),
    ("Incomplete set: no grade", None), ("Not graded (incomplete set)", None), ("No winner", None), ("", None),
    ("Right winner (not blind)", None), ("Excluded: result seen", None)])
def test_verdicts(verdict, want):
    assert _winner_called("Ken 2-1", verdict) is want


def test_known_result_is_left_out():
    assert _winner_called("(known: 2-0) Ken 2-1", "Right winner, right score") is None
