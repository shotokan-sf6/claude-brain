"""T-268: metric labels and meanings are shown on the site, so they never credit a person: "(Name: ...)" or "(Name, 2026-12-26)"
belongs in a code comment. The manual's leak check stops a publish when one carries the owner's name."""
import re

from shotokan import metrics as M

CREDIT = re.compile(r'\(([A-Z][a-z]+)(?:: |,? (?:approved |via \w+,? ?)?20\d\d-)')


def test_no_credit_to_a_person():
    assert [(m.key, f, x.group(0)) for m in M.ALL for f in ('label', 'meaning') for x in CREDIT.finditer(str(getattr(m, f, '') or ''))] == []


def test_the_rule_sees_a_credit():
    assert CREDIT.search('on 2026-12-26 (Someone: leave throws out).') and CREDIT.search('left out (Someone, 2026-12-26)')
