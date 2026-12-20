"""Small SVG charts drawn on the server, so the pages need no JavaScript."""
import math
from html import escape as esc

# University of Florida colors: blue, orange and Bottlebrush red, with neutral greys for text and grid lines.
INK, SOFT, LINE, BLUE, ORANGE, RED, PALE = "#16181d", "#565b6b", "#d5d8de", "#0021a5", "#fa4616", "#d32737", "#dfe2e8"


def trend_svg(rows):
    """PHQ-9 and GAD-7 totals over time on one 0 to 27 axis, with the usual cutoff of 10 drawn as a dashed line."""
    w, h, pl, pr, pt, pb = 640, 230, 34, 78, 14, 28
    n = len(rows)
    px = lambda i: pl + (w - pl - pr) * (0.5 if n == 1 else i / (n - 1))
    py = lambda v: pt + (h - pt - pb) * (1 - v / 27.0)
    out = [f'<svg class="chart" viewBox="0 0 {w} {h}" role="img" aria-label="PHQ-9 and GAD-7 totals over time">']
    for v in (0, 9, 18, 27):
        out.append(f'<line x1="{pl}" x2="{w - pr}" y1="{py(v):.1f}" y2="{py(v):.1f}" stroke="{LINE}"/>'
                   f'<text x="{pl - 6}" y="{py(v) + 4:.1f}" font-size="11" fill="{SOFT}" text-anchor="end">{v}</text>')
    out.append(f'<line x1="{pl}" x2="{w - pr}" y1="{py(10):.1f}" y2="{py(10):.1f}" stroke="{RED}" stroke-dasharray="4 4" opacity=".7"/>'
               f'<text x="{w - pr + 6}" y="{py(10) + 4:.1f}" font-size="11" fill="{RED}">cutoff 10</text>')
    for key, color in (("phq9_total", BLUE), ("gad7_total", ORANGE)):
        pts = [(px(i), py(r[key])) for i, r in enumerate(rows)]
        if len(pts) > 1:
            out.append('<polyline fill="none" stroke="%s" stroke-width="2.5" points="%s"/>' % (color, " ".join("%.1f,%.1f" % p for p in pts)))
        for (x, y), r in zip(pts, rows):
            out.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4" fill="{color}"><title>{esc(r["created_at"][:10])}: {r[key]}</title></circle>')
    for i, r in enumerate(rows):
        out.append(f'<text x="{px(i):.1f}" y="{h - 8}" font-size="11" fill="{SOFT}" text-anchor="middle">{esc(r["created_at"][5:10])}</text>')
    out.append("</svg>")
    return "".join(out)


def dots_svg(tp, fn, fp, tn, cols=40):
    """One dot per person. People who were flagged come first, then the people who were not."""
    order = [("tp", tp), ("fp", fp), ("fn", fn), ("tn", tn)]
    style = {"tp": (BLUE, BLUE, 1), "fp": (ORANGE, ORANGE, 1), "fn": ("#fff", BLUE, 1.6), "tn": (PALE, PALE, 1)}
    total = tp + fn + fp + tn
    rows = math.ceil(total / cols)
    step, r = 16, 5.2
    out = [f'<svg class="chart" viewBox="0 0 {cols * step} {rows * step + 4}" role="img" aria-label="{total} people, coloured by screening outcome">']
    i = 0
    for kind, count in order:
        fill, stroke, sw = style[kind]
        for _ in range(count):
            out.append('<circle cx="%d" cy="%d" r="%s" fill="%s" stroke="%s" stroke-width="%s"/>' %
                       (step * (i % cols) + step // 2, step * (i // cols) + step // 2 + 2, r, fill, stroke, sw))
            i += 1
    out.append("</svg>")
    return "".join(out)
