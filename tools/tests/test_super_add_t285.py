"""T-285: a composed super route that borrows the super's added damage from other lengths scales it to its own length."""
import combo_library as L


def _g(rows):
    return {(rt, 'midscreen'): [('5MP', 'counter hit', d, 0, 1.0, None, None, True, None)] * n for rt, d, n in rows}


def _out(route, dmg):
    return dict(route=route, starter='5MP', position='midscreen', drive=0, super=0, seen=5, killed=0, best=dmg, max_dist=1.0, flagged={},
                damage={'counter hit': dict(n=5, best=dmg, median=dmg)})


def test_borrowed_scales_down_with_length():
    short = [(3000, 1), (3200, 1)]
    assert L.borrowed(short, 6, 2) < 2000
    assert L.borrowed(short, 6, 2) < L.borrowed(short, 3, 2) < L.borrowed(short, 1, 2) == 3100


def test_borrowed_never_raises():
    assert L.borrowed([(1000, 6), (1200, 6)], 1, 1) == 1100


def test_long_route_from_short_combos():
    g = _g([('5MP', 700, 3), ('5MP > SA2', 3900, 2), ('2MP > 5MP', 1100, 3), ('A > B > C > D > 5MP', 2000, 3)])
    r = {x['route']: x for x in L.compose(g, [_out('A > B > C > D > 5MP', 2000)])}['A > B > C > D > 5MP > SA2']
    assert r['super_add'] == int(3200 * 1120 / 1931)
    assert r['damage']['counter hit']['median'] == 2000 + r['super_add']


def test_own_length_is_used_as_measured():
    g = _g([('A > B > C > D > 5MP', 2000, 3), ('A > B > C > D > 5MP > SA2', 3000, 2), ('5MP', 700, 3), ('5MP > SA2', 3900, 2), ('E > B > C > D > 5MP', 2100, 3)])
    r = {x['route']: x for x in L.compose(g, [_out('E > B > C > D > 5MP', 2100)])}['E > B > C > D > 5MP > SA2']
    assert r['super_add'] == 1000
