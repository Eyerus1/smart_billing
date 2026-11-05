"""Minimal dependency-free SVG chart helpers.

Charts are rendered server-side so the application works on an offline
machine (a requirement for the supermarket counter) instead of relying on a
CDN-hosted charting library.
"""
from html import escape


def _v(obj, key, default=0):
    """Read a field from a dict or a sqlite3.Row."""
    try:
        val = obj[key]
    except (KeyError, IndexError):
        return default
    return default if val is None else val


def _nice_max(v):
    if v <= 0:
        return 1.0
    import math

    exp = math.floor(math.log10(v))
    base = 10 ** exp
    for m in (1, 1.2, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10):
        if v <= m * base:
            return m * base
    return 10 * base


def line_chart(points, value_key="revenue", label_key="label", height=220, width=760,
               color="#0f766e", fill="rgba(15,118,110,0.12)", band=None, currency=""):
    """points: list of dicts. band: (low_key, high_key) for a confidence area."""
    if not points:
        return '<p class="muted">No data yet.</p>'
    pad_l, pad_r, pad_t, pad_b = 52, 12, 14, 26
    vals = [float(_v(p, value_key, 0)) for p in points]
    hi = _nice_max(max(vals + ([float(_v(p, band[1], 0)) for p in points if band] if band else [])) or 1)
    inner_w = width - pad_l - pad_r
    inner_h = height - pad_t - pad_b
    n = len(points)

    def x(i):
        return pad_l + (inner_w * i / max(n - 1, 1))

    def y(v):
        return pad_t + inner_h * (1 - (v / hi if hi else 0))

    path = " ".join(("M" if i == 0 else "L") + f"{x(i):.1f},{y(v):.1f}" for i, v in enumerate(vals))
    area = f"M{x(0):.1f},{pad_t + inner_h} " + " ".join(
        f"L{x(i):.1f},{y(v):.1f}" for i, v in enumerate(vals)) + f" L{x(n-1):.1f},{pad_t+inner_h} Z"

    out = [f'<svg viewBox="0 0 {width} {height}" class="chart" preserveAspectRatio="none" role="img">']
    for k in range(5):
        yy = pad_t + inner_h * k / 4
        val = hi * (1 - k / 4)
        out.append(f'<line x1="{pad_l}" y1="{yy:.1f}" x2="{width-pad_r}" y2="{yy:.1f}" stroke="#e6e9ef"/>')
        out.append(f'<text x="{pad_l-8}" y="{yy+4:.1f}" text-anchor="end" class="ax">{val:,.0f}</text>')
    if band:
        top = " ".join(f"L{x(i):.1f},{y(float(_v(p, band[1], 0))):.1f}" for i, p in enumerate(points))
        bot = " ".join(f"L{x(i):.1f},{y(float(_v(p, band[0], 0))):.1f}" for i, p in enumerate(reversed(points)))
        out.append(f'<path d="M{x(0):.1f},{y(float(points[0][band[1]])):.1f} {top} {bot} Z" fill="rgba(15,118,110,0.10)" stroke="none"/>')
    out.append(f'<path d="{area}" fill="{fill}" stroke="none"/>')
    out.append(f'<path d="{path}" fill="none" stroke="{color}" stroke-width="2.2" stroke-linejoin="round"/>')
    step = max(1, n // 8)
    for i, p in enumerate(points):
        if i % step == 0 or i == n - 1:
            out.append(f'<text x="{x(i):.1f}" y="{height-8}" text-anchor="middle" class="ax">{escape(str(_v(p, label_key, "")))}</text>')
    out.append("</svg>")
    return "".join(out)


def bar_chart(rows, label_key="label", value_key="value", height=260, width=760,
              color="#0f766e", currency="", horizontal=False):
    if not rows:
        return '<p class="muted">No data yet.</p>'
    rows = rows[:12]
    hi = _nice_max(max(float(_v(r, value_key, 0)) for r in rows) or 1)
    if horizontal:
        pad_l, pad_r, pad_t = 150, 60, 8
        row_h = (height - 20) / len(rows)
        out = [f'<svg viewBox="0 0 {width} {height}" class="chart">']
        for i, r in enumerate(rows):
            v = float(_v(r, value_key, 0))
            w = (width - pad_l - pad_r) * (v / hi)
            yy = pad_t + i * row_h
            out.append(f'<text x="{pad_l-8}" y="{yy+row_h/2+4:.1f}" text-anchor="end" class="ax">{escape(str(_v(r, label_key, ""))[:22])}</text>')
            out.append(f'<rect x="{pad_l}" y="{yy+row_h*0.16:.1f}" width="{w:.1f}" height="{row_h*0.68:.1f}" rx="3" fill="{color}"/>')
            out.append(f'<text x="{pad_l+w+6:.1f}" y="{yy+row_h/2+4:.1f}" class="ax">{v:,.0f}</text>')
        out.append("</svg>")
        return "".join(out)

    pad_l, pad_r, pad_t, pad_b = 52, 12, 12, 42
    inner_w, inner_h = width - pad_l - pad_r, height - pad_t - pad_b
    bw = inner_w / len(rows) * 0.6
    out = [f'<svg viewBox="0 0 {width} {height}" class="chart">']
    for k in range(5):
        yy = pad_t + inner_h * k / 4
        out.append(f'<line x1="{pad_l}" y1="{yy:.1f}" x2="{width-pad_r}" y2="{yy:.1f}" stroke="#e6e9ef"/>')
        out.append(f'<text x="{pad_l-8}" y="{yy+4:.1f}" text-anchor="end" class="ax">{hi*(1-k/4):,.0f}</text>')
    for i, r in enumerate(rows):
        v = float(_v(r, value_key, 0))
        h = inner_h * (v / hi)
        cx = pad_l + inner_w * (i + 0.5) / len(rows)
        out.append(f'<rect x="{cx-bw/2:.1f}" y="{pad_t+inner_h-h:.1f}" width="{bw:.1f}" height="{h:.1f}" rx="3" fill="{color}"/>')
        out.append(f'<text transform="translate({cx:.1f},{height-12}) rotate(-30)" text-anchor="end" class="ax">{escape(str(_v(r, label_key, ""))[:14])}</text>')
    out.append("</svg>")
    return "".join(out)


def donut(rows, label_key="label", value_key="value", size=240, colors=None):
    total = sum(float(_v(r, value_key, 0)) for r in rows) or 1
    colors = colors or ["#0f766e", "#14b8a6", "#f59e0b", "#6366f1", "#ef4444",
                        "#8b5cf6", "#0ea5e9", "#84cc16", "#f472b6"]
    r, cx, cy, sw = size / 2 - 14, size / 2, size / 2, 22
    import math

    out = [f'<svg viewBox="0 0 {size} {size}" class="chart-donut">']
    circ = 2 * math.pi * r
    acc = 0.0
    for i, row in enumerate(rows[:9]):
        v = float(_v(row, value_key, 0))
        frac = v / total
        dash = circ * frac
        out.append(
            f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{colors[i % len(colors)]}" '
            f'stroke-width="{sw}" stroke-dasharray="{dash:.2f} {circ-dash:.2f}" '
            f'stroke-dashoffset="{-acc:.2f}" transform="rotate(-90 {cx} {cy})"/>')
        acc += dash
    out.append(f'<text x="{cx}" y="{cy-2}" text-anchor="middle" class="donut-total">{total:,.0f}</text>')
    out.append(f'<text x="{cx}" y="{cy+16}" text-anchor="middle" class="ax">total</text>')
    out.append("</svg>")
    return "".join(out)
