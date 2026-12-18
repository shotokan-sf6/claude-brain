"""Report HTML: blocks -> one self-contained page in the SHOTOKAN report format (shared style.css, contents list,
<meta name="shotokan-*"> tags the site's Reports page reads). Ported from work\\nfc-2026-12-08\\mkreport.py (2026-12-10).

Blocks (lists / tuples, so specs can be JSON):
  ["p", text]  ["note", text]  ["h3", text]  ["ul", [item | [item, [subitems]]]]  ["ol", [...]]
  ["table", headers, rows]     ["section", key, {args}]  (a data section from sections.py, filled from sf6.db)
  ["flow", {"nodes": [[id, label, row, col, kind], ...], "edges": [[from, to, label], ...], "cols": n}]
      a flow chart drawn as inline SVG (2026-12-17): nodes on a row / column grid, kind start | option | outcome | exploit;
      edges go from the bottom of one box to the top of another (a back edge, to an earlier row, is drawn up the side).
Text is escaped; **bold** becomes <strong>.
"""
import html, os, re

STYLE = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'style.css'), encoding='utf-8').read()


def t(x):
    return re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', html.escape(str(x), quote=False))


def slug(s):
    return re.sub(r'[^a-z0-9]+', '-', s.lower()).strip('-')


def lst(tag, items):
    out = [f'<{tag}>']
    for it in items:
        if isinstance(it, (list, tuple)) and len(it) == 2 and isinstance(it[1], (list, tuple)):
            out.append(f'<li>{t(it[0])}{lst("ul", it[1])}</li>')
        else:
            out.append(f'<li>{t(it)}</li>')
    return ''.join(out) + f'</{tag}>'


def _wrap(text, width):
    words, lines, cur = str(text).split(), [], ''
    for w in words:
        if cur and len(cur) + 1 + len(w) > width:
            lines.append(cur); cur = w
        else:
            cur = f'{cur} {w}'.strip()
    return lines + ([cur] if cur else [])


def flow_svg(spec):
    """Inline SVG flow chart (no scripts, no links: reports stay self-contained)."""
    nodes, edges = spec['nodes'], spec.get('edges', [])
    ncols = spec.get('cols') or (max(n[3] for n in nodes) + 1)
    W, pad, gap = 820, 12, 58
    colw = (W - 2 * pad) / ncols
    bw = colw - 22
    cpl = max(10, int(bw / 7.2))
    lines = {n[0]: _wrap(n[1], cpl) for n in nodes}
    bh = {k: 16 + 17 * len(v) for k, v in lines.items()}
    rows = sorted({n[2] for n in nodes})
    rowh = {r: max(bh[n[0]] for n in nodes if n[2] == r) for r in rows}
    y, rowy = pad + 4, {}
    for r in rows:
        rowy[r] = y; y += rowh[r] + gap
    H = y - gap + pad + 4
    pos = {}
    for n in nodes:
        x = pad + n[3] * colw + (colw - bw) / 2
        pos[n[0]] = (x, rowy[n[2]], bw, bh[n[0]], n[2])
    out = [f"<svg class='flow' viewBox='0 0 {W} {H:.0f}' width='100%' role='img'>",
           "<defs><marker id='fl-arrow' viewBox='0 0 10 10' refX='9' refY='5' markerWidth='7' markerHeight='7' orient='auto-start-reverse'>"
           "<path d='M0,0 L10,5 L0,10 z' class='fl-head'/></marker></defs>"]
    for e in edges:
        a, b = pos[e[0]], pos[e[1]]
        lab = e[2] if len(e) > 2 else ''
        ax, bx = a[0] + a[2] / 2, b[0] + b[2] / 2
        if b[4] > a[4]:
            y1, y2 = a[1] + a[3], b[1]
            ym = y2 - gap / 2
            d = f'M{ax:.0f},{y1:.0f} L{ax:.0f},{ym:.0f} L{bx:.0f},{ym:.0f} L{bx:.0f},{y2 - 2:.0f}'
            lx, ly = (bx, ym - 5) if abs(bx - ax) > 1 else (bx + 6, (y1 + y2) / 2 + 4)
            anchor = 'middle' if abs(bx - ax) > 1 else 'start'
        else:
            side = 1 if a[0] >= b[0] else -1
            sx = a[0] + (a[2] if side > 0 else 0)
            tx = b[0] + (b[2] if side > 0 else 0)
            ox = max(sx, tx) + 9 if side > 0 else min(sx, tx) - 9
            sy, ty = a[1] + a[3] / 2, b[1] + b[3] / 2
            d = f'M{sx:.0f},{sy:.0f} L{ox:.0f},{sy:.0f} L{ox:.0f},{ty:.0f} L{tx + 2 * side:.0f},{ty:.0f}'
            lx, ly, anchor = ox + 4 * side, (sy + ty) / 2, 'start' if side > 0 else 'end'
        out.append(f"<path d='{d}' class='fl-edge' marker-end='url(#fl-arrow)'/>")
        if lab:
            out.append(f"<text x='{lx:.0f}' y='{ly:.0f}' text-anchor='{anchor}' class='fl-label'>{html.escape(str(lab))}</text>")
    for n in nodes:
        x, y0, w, h, _ = pos[n[0]]
        kind = n[4] if len(n) > 4 else 'outcome'
        out.append(f"<rect x='{x:.0f}' y='{y0:.0f}' width='{w:.0f}' height='{h:.0f}' rx='8' class='fl-box fl-{kind}'/>")
        for i, ln in enumerate(lines[n[0]]):
            out.append(f"<text x='{x + w / 2:.0f}' y='{y0 + 21 + 17 * i:.0f}' text-anchor='middle' class='fl-text fl-t-{kind}'>{html.escape(ln, quote=False)}</text>")
    return ''.join(out) + '</svg>'


def blocks(bs, ctx):
    from . import sections
    out = []
    for b in bs:
        k = b[0]
        if k == 'p': out.append(f'<p>{t(b[1])}</p>')
        elif k == 'note': out.append(f"<p class='note'>{t(b[1])}</p>")
        elif k == 'h3': out.append(f'<h3>{t(b[1])}</h3>')
        elif k in ('ul', 'ol'): out.append(lst(k, b[1]))
        elif k == 'table':
            out.append('<table><tr>' + ''.join(f'<th>{t(h)}</th>' for h in b[1]) + '</tr>'
                       + ''.join('<tr>' + ''.join(f'<td>{t(x)}</td>' for x in r) + '</tr>' for r in b[2]) + '</table>')
        elif k == 'flow': out.append(flow_svg(b[1]))
        elif k == 'section':
            out.append(blocks(sections.run(b[1], ctx, **(b[2] if len(b) > 2 else {})), ctx))
        else:
            raise ValueError(f'unknown block {k!r}')
    return ''.join(out)


def page(meta, intro, secs, ctx):
    """meta: title, heading, byline, date, players, summary. secs: [(title, blocks)]."""
    nav = "<nav><p><strong>Contents</strong></p><ol>" + ''.join(f"<li><a href='#{slug(s)}'>{t(s)}</a></li>" for s, _ in secs) + '</ol></nav>'
    head = (f"<!doctype html><html lang='en'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'><title>{t(meta['title'])}</title>\n"
            f'<meta name="shotokan-date" content="{t(meta["date"])}">\n<meta name="shotokan-players" content="{t(meta.get("players", ""))}">\n'
            f'<meta name="shotokan-summary" content="{t(meta.get("summary", ""))}">\n<style>{STYLE}</style></head>\n')
    body = f"<body><h1>{t(meta['heading'])}</h1><p class='byline'>{t(meta.get('byline', ''))}</p>{nav}{blocks(intro, ctx)}"
    for s, bs in secs:
        body += f"<h2 id='{slug(s)}'>{t(s)}</h2>{blocks(bs, ctx)}"
    doc = head + body + '</body></html>\n'
    assert '<script' not in doc and 'http' not in doc.replace('http-equiv', ''), 'reports are self-contained: no scripts or links'
    return doc
