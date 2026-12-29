"""A target combo's later hit doesn't lend its reach to the button that starts it."""
import json
import shared_core_whiffs as W


def _lib(tmp_path, monkeypatch, moves):
    (tmp_path / 'frame_data').mkdir()
    (tmp_path / 'frame_data' / 'testchar_boxes.json').write_text(json.dumps({'moves': {str(i): dict(name=n, per_frame={}, **r) for i, (n, r) in enumerate(moves)}}), encoding='utf-8')
    monkeypatch.setattr(W, '__file__', str(tmp_path / 'shared_core_whiffs.py'))
    monkeypatch.setattr(W, '_BOX', {})
    return W.box_lib('Test Char')['_by_input']


def test_the_target_combos_hit_is_left_out(tmp_path, monkeypatch):
    r = _lib(tmp_path, monkeypatch, [('ATK_5MK', {'reach': 1.87}), ('ATK_5MK_MK', {'reach': 2.49}), ('ATK_5LK', {'reach': 1.30}), ('ATK_5LK_TC_2', {'reach': 1.74}),
                                     ('ATK_5MP', {'reach': 1.29}), ('ATK_5MPTC_P', {'reach': 1.36})])
    assert r == {'5MK': 1.87, '5LK': 1.30, '5MP': 1.29}


def test_parts_of_the_button_itself_stay(tmp_path, monkeypatch):
    r = _lib(tmp_path, monkeypatch, [('ATK_2HP', {'reach': 0.78}), ('ATK_2HP_H', {'reach': 1.17}), ('ATK_2HK_GRD', {'reach_start': 1.89, 'reach': 1.18}), ('NGS', {'throw_reach': 0.8})])
    assert r == {'2HP': 1.17, '2HK': 1.89, 'LPLK': 0.8}
