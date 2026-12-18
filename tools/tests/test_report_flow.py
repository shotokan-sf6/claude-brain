"""Report "flow" block: an inline SVG flow chart, self-contained (2026-12-17)."""
from shotokan.reports import render


SPEC = {"cols": 3, "nodes": [["a", "Blocked oki 2HP", 0, 1, "start"], ["b", "Frame trap <5LP>", 1, 1, "option"],
                             ["c", "Counter-hit", 2, 0, "outcome"], ["d", "Back to the frame trap", 2, 2, "exploit"]],
        "edges": [["a", "b", ""], ["b", "c", "hit"], ["d", "b", ""]]}


def test_flow_block_draws_boxes_edges_and_escapes():
    svg = render.blocks([["flow", SPEC]], ctx=None)
    assert svg.startswith("<svg class='flow'") and svg.endswith("</svg>")
    assert svg.count("<rect") == 4 and svg.count("class='fl-edge'") == 3
    assert "&lt;5LP&gt;" in svg and "<5LP>" not in svg
    assert ">hit</text>" in svg


def test_flow_page_stays_self_contained():
    doc = render.page({"title": "t", "heading": "h", "date": "2026-12-17"}, [["flow", SPEC]], [], ctx=None)
    assert "<script" not in doc and "http" not in doc
