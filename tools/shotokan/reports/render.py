"""Report HTML: blocks -> one self-contained page in the SHOTOKAN report format (shared style.css, contents list,
<meta name="shotokan-*"> tags the site's Reports page reads). Ported from work\\nfc-2026-12-08\\mkreport.py (2026-12-10).

Blocks (lists / tuples, so specs can be JSON):
  ["p", text]  ["note", text]  ["h3", text]  ["ul", [item | [item, [subitems]]]]  ["ol", [...]]
  ["table", headers, rows]     ["section", key, {args}]  (a data section from sections.py, filled from sf6.db)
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
