"""Write `component-basis.html`: the reference of the component sheet.

    python build.py            run every experiment of every IP in GHL, then write the page
    python build.py --cached   reuse the results of experiments that did not change

Everything on the page is made here from three things: the sheet's cells (the drawings), the
IPs of `ips/` (the words, the tables), and what GHL did in their experiments (the timing
diagrams). An experiment that does not hold stops the build.
"""
import base64
import hashlib
import html
import importlib
import io
import json
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ip as I  # noqa: E402
from spade_html import highlight  # noqa: E402
import sheet as S  # noqa: E402

OUT = os.path.join(HERE, "component-basis.html")
CACHE = os.path.join(HERE, "out", "results.json")
JOBS = max(1, (os.cpu_count() or 2) // 2)       # experiments run at a time; half the machine stays free

# the sheet's boxes in reading order: the reference's heading (TERMS.md), rectangle (x0, y0, x1, y1).
# What the sheet calls a box is in its picture and in the `sheet` field of its components.
BOXES = [
    ("Logic gates", (0, 0, 55, 84)), ("Delay elements", (57, 0, 124, 64)), ("Clock generators", (126, 0, 160, 64)), ("Single-pulse gates", (162, 0, 205, 42)),
    ("Demultiplexers", (207, 0, 303, 42)), ("AND gate with pass-through", (305, 0, 348, 41)), ("T flip-flops", (350, 0, 382, 39)), ("Join", (384, 0, 432, 25)),
    ("Edge detector", (162, 44, 224, 73)), ("Special-to-ordinary line converter", (226, 44, 288, 68)),
    ("Serialiser, deserialiser and the frame format", (0, 86, 250, 275)), ("Half adder", (252, 86, 304, 119)),
    ("Start-bit separators", (306, 86, 370, 119)), ("Word splitter", (252, 121, 332, 228)), ("Synchroniser", (334, 121, 427, 186)), ("ROM", (334, 188, 406, 253)),
    ("Programmable delay line", (267, 255, 402, 305)), ("Serial address decoder", (0, 277, 178, 394)), ("Serial equality comparator", (180, 277, 265, 384)),
    ("8-bit serial adder", (267, 307, 396, 407)), ("Sequence detectors", (180, 386, 248, 502)), ("Binary-to-BCD converter", (0, 396, 173, 569)),
    ("Time-interval counter", (250, 409, 406, 457)), ("Seven-segment display", (0, 571, 250, 717)),
]

STATE_NAMES = (["ground", "sensitised S", "sensitised S0", "sensitised S1", "sensitised S00", "sensitised S01", "sensitised S10", "sensitised S11", "sensitised S000"]
               + [f"ordinary transmission, {d}" for d in ("east", "north", "west", "south")]
               + [f"ordinary transmission, {d}, excited" for d in ("east", "north", "west", "south")]
               + [f"special transmission, {d}" for d in ("east", "north", "west", "south")]
               + [f"special transmission, {d}, excited" for d in ("east", "north", "west", "south")]
               + ["confluent", "confluent, excited next", "confluent, excited now", "confluent, excited now and next", "crossing", "crossing", "crossing"])

esc = html.escape


def slug(s):
    return "".join(c if c.isalnum() else "-" for c in s.lower()).strip("-")


# ---- the experiments -------------------------------------------------------------------------

def key_of(ip, e):
    h = hashlib.sha1(repr((ip.region, sorted((str(k), tuple(v)) for k, v in e.drive.items()), sorted(str(k) for k in list(e.expect) + list(e.also)),
                           e.run, e.quiesce, e.sets, e.load, [(p.name, p.cell) for p in ip.ports])).encode())
    return f"{ip.id}/{e.name}/{h.hexdigest()[:12]}"


def run_all(ips, cached):
    """{(ip id, experiment name): seen}; every expectation compared."""
    old = {}
    if cached and os.path.exists(CACHE):
        old = json.load(open(CACHE, encoding="utf-8"))
    new, results = {}, {}
    todo = {key_of(p, e): (p, e) for p in ips for e in p.experiments if key_of(p, e) not in old}
    ran = len(todo)
    I.sheet()                                    # read once, before the threads
    with ThreadPoolExecutor(JOBS) as pool:       # each experiment is a process of the probe's
        fresh = dict(zip(todo, pool.map(lambda pe: I.run(*pe), todo.values())))
    for p in ips:
        for e in p.experiments:
            k = key_of(p, e)
            if k in old:
                seen = {(tuple(json.loads(kk)) if kk.startswith("[") else kk): v for kk, v in old[k].items()}
            else:
                seen = fresh[k]
            for key, want in e.expect.items():
                kk = key if isinstance(key, str) else tuple(key)
                got = seen[kk]
                if e.window:
                    got = [t for t in got if e.window[0] <= t < e.window[1]]
                if list(want) != list(got):
                    raise SystemExit(f"{p.id} / {e.name}: {key} fired at {got}, expected {list(want)}")
            new[k] = {(json.dumps(list(kk)) if isinstance(kk, tuple) else kk): v for kk, v in seen.items()}
            results[(p.id, e.name)] = seen
    os.makedirs(os.path.dirname(CACHE), exist_ok=True)
    json.dump(new, open(CACHE, "w", encoding="utf-8"))
    return results, ran


# ---- drawings --------------------------------------------------------------------------------

def hexcol(c):
    return "#%02x%02x%02x" % tuple(int(v) for v in c)


def glyph_path(s, x, y, c):
    """Path data of the mark of state s in a cell of side c at (x, y): an arrow for a
    transmission state, a ring for a confluent one (a cross in it for a crossing state)."""
    if 9 <= s <= 24:
        a, b, m = 0.28 * c, 0.72 * c, 0.5 * c
        pts = {0: [(a, a), (b, m), (a, b)], 1: [(a, b), (m, a), (b, b)], 2: [(b, a), (a, m), (b, b)], 3: [(a, a), (m, b), (b, a)]}[(s - 9) % 4]
        return "M" + "L".join(f"{x + px:.1f} {y + py:.1f}" for px, py in pts) + "z"
    r, cx, cy = 0.26 * c, x + c / 2, y + c / 2
    d = f"M{cx - r:.1f} {cy:.1f}a{r:.1f} {r:.1f} 0 1 0 {2 * r:.1f} 0a{r:.1f} {r:.1f} 0 1 0 {-2 * r:.1f} 0"
    if s >= 29:
        d += f"M{x + c * .2:.1f} {cy:.1f}H{x + c * .8:.1f}M{cx:.1f} {y + c * .2:.1f}V{y + c * .8:.1f}"
    return d


def drawing(g, col, region, ports=(), core=None, width=860):
    """Cells of `region` as SVG on black, with rulers in the sheet's coordinates, the core framed
    and the ports named. The cells' states go along as text, for the page's hover read-out."""
    x0, y0, x1, y1 = region
    w, h = x1 - x0 + 1, y1 - y0 + 1
    c = max(3, min(18, (width - 40) // w, max(9, 900 // h)))      # a tall drawing: smaller cells, but marks stay
    left, top = 34, 22
    W, H = left + w * c + 8, top + h * c + 8
    cells = "".join(S.CHARS[int(g[y, x])] for y in range(y0, y1 + 1) for x in range(x0, x1 + 1))
    named = ";".join(f"{p.cell[0]},{p.cell[1]},{p.name}" for p in ports)
    out = [f'<svg class="cells" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="cells {x0}..{x1}, {y0}..{y1} of the sheet"'
           f' data-x0="{x0}" data-y0="{y0}" data-w="{w}" data-h="{h}" data-c="{c}" data-l="{left}" data-t="{top}" data-cells="{esc(cells)}" data-ports="{esc(named)}">',
           f'<rect x="{left - 1}" y="{top - 1}" width="{w * c + 2}" height="{h * c + 2}" fill="#000"/>']
    # rulers
    for x in range(x0, x1 + 1):
        if x % 5 == 0:
            px = left + (x - x0) * c + c / 2
            out.append(f'<path d="M{px:.1f} {top - 5}V{top - 1}" stroke="#889" stroke-width="1"/>')
            if x % 10 == 0 or c >= 12:
                out.append(f'<text x="{px:.1f}" y="{top - 8}" class="rul" text-anchor="middle">{x}</text>')
    for y in range(y0, y1 + 1):
        if y % 5 == 0:
            py = top + (y - y0) * c + c / 2
            out.append(f'<path d="M{left - 5} {py:.1f}H{left - 1}" stroke="#889" stroke-width="1"/>')
            if y % 10 == 0 or c >= 12:
                out.append(f'<text x="{left - 8}" y="{py + 3:.1f}" class="rul" text-anchor="end">{y}</text>')
    # a path a state for the cells, and one for their marks
    fill, mark = {}, {}
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            s = int(g[y, x])
            if s:
                px, py = left + (x - x0) * c, top + (y - y0) * c
                fill.setdefault(s, []).append(f"M{px} {py}h{c}v{c}h-{c}z")
                if c >= 9 and s >= 9:
                    mark.setdefault(s, []).append(glyph_path(s, px, py, c))
    for s, d in sorted(fill.items()):
        out.append(f'<path d="{"".join(d)}" fill="{hexcol(col[s])}"/>')
    for s, d in sorted(mark.items()):
        if s <= 16:
            out.append(f'<path d="{"".join(d)}" fill="#000" fill-opacity=".62"/>')
        elif s <= 24:
            out.append(f'<path d="{"".join(d)}" fill="#fff" stroke="#000" stroke-opacity=".55" stroke-width=".6"/>')
        else:
            out.append(f'<path d="{"".join(d)}" fill="none" stroke="#000" stroke-opacity=".7" stroke-width="{max(1.0, c * 0.11):.1f}"/>')
    if core:
        cx0, cy0, cx1, cy1 = core
        out.append(f'<rect x="{left + (cx0 - x0) * c - 1.5}" y="{top + (cy0 - y0) * c - 1.5}" width="{(cx1 - cx0 + 1) * c + 3}" height="{(cy1 - cy0 + 1) * c + 3}" fill="none" stroke="#fff" stroke-width="1" stroke-dasharray="4 3"/>')
    # port names: above, below, left or right of the cell, where they cover the fewest cells and
    # no other name
    boxes = []

    def cost(bx):
        ax0, ay0, ax1, ay1 = bx
        hit = sum(1 for q in boxes if ax0 < q[2] and q[0] < ax1 and ay0 < q[3] and q[1] < ay1)
        out_ = ax0 < 0 or ay0 < 0 or ax1 > W or ay1 > H
        covered = sum(1 for yy in range(max(y0, y0 + int((ay0 - top) // c)), min(y1, y0 + int((ay1 - top) // c)) + 1)
                      for xx in range(max(x0, x0 + int((ax0 - left) // c)), min(x1, x0 + int((ax1 - left) // c)) + 1) if int(g[yy, xx]))
        return 1000 * hit + 200 * out_ + covered

    for p in ports:
        x, y = p.cell
        if not (x0 <= x <= x1 and y0 <= y <= y1):
            continue
        px, py = left + (x - x0) * c, top + (y - y0) * c
        colr = {"in": "#ffd84a", "out": "#7dffb0", "io": "#ffb37d"}.get(p.kind, "#d0d0d8")
        out.append(f'<rect x="{px - .5}" y="{py - .5}" width="{c + 1}" height="{c + 1}" fill="none" stroke="{colr}" stroke-width="1.6"/>')
        tw, th = 6.7 * len(p.name) + 2, 11
        cands = [("middle", px + c / 2, py - 4), ("middle", px + c / 2, py + c + 11), ("end", px - 4, py + c / 2 + 4), ("start", px + c + 4, py + c / 2 + 4)]
        best = None
        for i, (anchor, tx, ty) in enumerate(cands):
            bx0 = tx - tw / 2 if anchor == "middle" else (tx - tw if anchor == "end" else tx)
            bx = (bx0, ty - th + 2, bx0 + tw, ty + 2)
            k = (cost(bx), i)
            if best is None or k < best[0]:
                best = (k, anchor, tx, ty, bx)
        _, anchor, tx, ty, bx = best
        boxes.append(bx)
        out.append(f'<text x="{tx:.1f}" y="{ty:.1f}" class="port" text-anchor="{anchor}" fill="{colr}">{esc(p.name)}</text>')
    out.append("</svg>")
    return "".join(out)


def box_picture(g, col, rect, scale):
    from PIL import Image
    x0, y0, x1, y1 = rect
    im = Image.fromarray(col[g[y0:y1 + 1, x0:x1 + 1]], "RGB")
    buf = io.BytesIO()
    im.save(buf, "PNG", optimize=True)
    w, h = im.width * scale, im.height * scale
    return f'<img class="box" width="{w}" height="{h}" alt="the box as it is on the sheet, cells {x0}..{x1}, {y0}..{y1}" src="data:image/png;base64,{base64.b64encode(buf.getvalue()).decode()}">'


def diagram(ip, e, seen):
    """A timing diagram of an experiment: a row a cell, a square a generation while the run is
    short, a tick a firing where it is long."""
    rows = []
    for key in list(e.drive) + list(e.also) + list(e.expect):
        k = key if isinstance(key, str) else tuple(key)
        if k in [r[0] for r in rows]:
            continue
        kind = "in" if key in e.drive else ("out" if key in e.expect else "tap")
        name = key if isinstance(key, str) else f"({key[0]}, {key[1]})"
        rows.append((k, name, kind, seen.get(k, [])))
    times = [t for r in rows for t in r[3]]
    if not times:
        t_lo, t_hi = 0, min(e.run, 40)
    else:
        t_lo, t_hi = max(0, min(times) - 3), min(e.run, max(times) + 4)
    span = t_hi - t_lo
    label_w, row_h = 120, 20
    fill = {"in": "#c58a00", "out": "#0a8f4a", "tap": "#6b6f80"}
    if span <= 150:
        u = max(5, min(12, 760 // max(span, 1)))
        W, H = label_w + span * u + 16, 26 + len(rows) * row_h + 6
        out = [f'<svg class="wave" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="timing diagram">']
        for t in range(t_lo, t_hi + 1):
            if t % 5 == 0:
                x = label_w + (t - t_lo) * u
                out.append(f'<path d="M{x} 18V{H - 4}" stroke="#d8dae2" stroke-width="1"/>')
                if t % 10 == 0 or u >= 9:
                    out.append(f'<text x="{x + u / 2:.1f}" y="12" class="ax" text-anchor="middle">{t}</text>')
        for i, (k, name, kind, ts) in enumerate(rows):
            y = 24 + i * row_h
            out.append(f'<text x="{label_w - 8}" y="{y + 12}" class="lab" text-anchor="end">{esc(name)}</text>')
            out.append(f'<path d="M{label_w} {y + 15.5}H{label_w + span * u}" stroke="#b9bcc8" stroke-width="1"/>')
            for t in ts:
                if t_lo <= t < t_hi:
                    out.append(f'<rect x="{label_w + (t - t_lo) * u + .5}" y="{y + 2}" width="{u - 1}" height="13" fill="{fill[kind]}"><title>{esc(name)}: generation {t}</title></rect>')
        out.append("</svg>")
        return "".join(out)
    width = 780
    W, H = label_w + width + 16, 26 + len(rows) * row_h + 6
    sx = width / span
    out = [f'<svg class="wave" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="timing diagram">']
    step = 10 ** max(1, len(str(span)) - 1)
    for t in range((t_lo // step) * step, t_hi + 1, step):
        if t >= t_lo:
            x = label_w + (t - t_lo) * sx
            out.append(f'<path d="M{x:.1f} 18V{H - 4}" stroke="#d8dae2" stroke-width="1"/><text x="{x:.1f}" y="12" class="ax" text-anchor="middle">{t}</text>')
    for i, (k, name, kind, ts) in enumerate(rows):
        y = 24 + i * row_h
        out.append(f'<text x="{label_w - 8}" y="{y + 12}" class="lab" text-anchor="end">{esc(name)}</text>')
        out.append(f'<path d="M{label_w} {y + 15.5}H{label_w + width}" stroke="#b9bcc8" stroke-width="1"/>')
        d = "".join(f"M{label_w + (t - t_lo) * sx:.1f} {y + 2}v13" for t in ts if t_lo <= t < t_hi)
        if d:
            n = len([t for t in ts if t_lo <= t < t_hi])
            out.append(f'<path d="{d}" stroke="{fill[kind]}" stroke-width="{max(1.0, sx):.2f}"><title>{esc(name)}: {n} generations excited</title></path>')
    out.append("</svg>")
    return "".join(out)


# ---- the page --------------------------------------------------------------------------------

def table(rows, head=True, cls=""):
    out = [f'<table class="{cls}">']
    for i, r in enumerate(rows):
        tag = "th" if head and i == 0 else "td"
        out.append("<tr>" + "".join(f"<{tag}>{esc(str(c))}</{tag}>" for c in r) + "</tr>")
    out.append("</table>")
    return "".join(out)


def para(text):
    """Text with `code` spans."""
    parts = esc(text).split("`")
    return "".join(f"<code>{p}</code>" if i % 2 else p for i, p in enumerate(parts))


def ip_section(p, g, col, results, hdl):
    o = [f'<section class="ip" id="{esc(p.id)}"><h3>{esc(p.name)} <a class="anchor" href="#{esc(p.id)}">#</a></h3>']
    if p.summary:
        o.append(f'<p class="summary">{para(p.summary)}</p>')
    if p.sheet:
        o.append(f'<p class="sheet"><span>On the sheet</span> {para(p.sheet)}</p>')
    o.append(f'<figure>{drawing(g, col, p.region, p.ports, p.core)}<figcaption>Cells {p.region[0]}..{p.region[2]}, {p.region[1]}..{p.region[3]} of the sheet as drawn'
             + (f"; the dashed frame is the component proper, ({p.core[0]}, {p.core[1]}) to ({p.core[2]}, {p.core[3]}), {p.core[2] - p.core[0] + 1} × {p.core[3] - p.core[1] + 1} cells" if p.core else "")
             + ". Hover a cell for its coordinates and state.</figcaption></figure>")
    if p.findings:
        o.append('<div class="findings"><h4>Findings worth knowing</h4><ul>' + "".join(f'<li class="bad">{para(t)}</li>' if isinstance(t, I.Pitfall) else f"<li>{para(t)}</li>" for t in p.findings) + "</ul></div>")
    if p.function:
        o.append(f'<h4>Function</h4><p class="fn">{para(p.function)}</p>')
    if p.truth:
        o.append(table(p.truth, cls="truth"))
    if p.ports:
        o.append("<h4>Ports</h4>" + table([["Port", "Kind", "Cell (x, y)", "State", "What it is"]] + [[q.name, {"in": "input", "out": "output", "io": "both", "tap": "inner cell"}.get(q.kind, q.kind), f"({q.cell[0]}, {q.cell[1]})", STATE_NAMES[I.quiet(int(g[q.cell[1], q.cell[0]]))], q.note] for q in p.ports]))
    if p.timing:
        o.append("<h4>Timing</h4>" + table([["", "Value", "Note"]] + [list(t) + [""] * (3 - len(t)) for t in p.timing]))
    if p.operation:
        o.append("<h4>How it works</h4>" + "".join(f"<p>{para(t)}</p>" for t in p.operation))
    if p.behaviour:
        o.append(f"<h4>Behaviour</h4><pre>{esc(p.behaviour.strip())}</pre>")
    if p.id in hdl:
        text, written, done, skipped, compiled = hdl[p.id]
        n = len(p.experiments)
        count = lambda k: f"all {n}" if k == n else f"{k} of the {n}"
        note = (f"Compiled by Spade and run a clock a generation, it gives what GHL gave in {count(len(compiled))} experiments below."
                + (f" {len(done) - len(compiled)} more {'starts' if len(done) - len(compiled) == 1 else 'start'} from another state than the text's; a model of the same circuit that starts there gives GHL's result." if len(compiled) < len(done) else "")
                + (" Not covered: " + "; ".join(f"<b>{esc(k)}</b> ({para(v)})" for k, v in skipped.items()) + "." if skipped else ""))
        o.append(f'<h4>Model in Spade</h4><pre class="hdl">{highlight(text.strip())}</pre><p class="q">{note}</p>')
    if p.limits:
        o.append("<h4>Limits</h4><ul>" + "".join(f"<li>{para(t)}</li>" for t in p.limits) + "</ul>")
    if p.notes:
        o.append("<h4>Notes</h4><ul>" + "".join(f"<li>{para(t)}</li>" for t in p.notes) + "</ul>")
    shown = [e for e in p.experiments if e.show]
    for e in shown:
        o.append(f'<figure class="timing">{diagram(p, e, results[(p.id, e.name)])}<figcaption><b>{esc(e.name)}.</b> {para(e.note)} Generations along the top; a mark is a generation at which the cell is excited.</figcaption></figure>')
    if p.experiments:
        o.append(f'<details><summary>Checked in GHL: {len(p.experiments)} experiment{"s" if len(p.experiments) != 1 else ""}</summary><ul>'
                 + "".join(f"<li><b>{esc(e.name)}</b>{': ' + para(e.note) if e.note else ''} <span class=\"q\">({e.run} generations)</span></li>" for e in p.experiments) + "</ul></details>")
    o.append("</section>")
    return "".join(o)


def frame_figure():
    """One frame of 8 data bits three times: in time, and as cells on a wire that runs east and on
    one that runs west. The point: the order of the cells follows the wire, the bit order does not."""
    bits = [("1", "start", "#e0a800")] + [("0", "guard", "#9aa0aa")] * 2 + [(f"d{k}", "data", "#1f9d5c") for k in range(8)]
    c, left, top, gap = 40, 190, 34, 78
    W, H = left + 11 * c + 70, top + 3 * gap + 6
    o = [f'<svg class="framefig" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="one frame in time and as cells on a wire running east and west">']

    def row(y, order, title, sub, arrow):
        o.append(f'<text x="0" y="{y + 16}" class="ft">{esc(title)}</text><text x="0" y="{y + 31}" class="fs">{esc(sub)}</text>')
        for i, k in enumerate(order):
            v, kind, colr = bits[k]
            x = left + i * c
            o.append(f'<rect x="{x}" y="{y}" width="{c - 3}" height="26" rx="2" fill="{colr}"/><text x="{x + (c - 3) / 2}" y="{y + 18}" class="fb" text-anchor="middle">{v}</text>')
            if k == 0:
                o.append(f'<text x="{x + (c - 3) / 2}" y="{y + 40}" class="fs" text-anchor="middle">first</text>')
            if k == 10:
                o.append(f'<text x="{x + (c - 3) / 2}" y="{y + 40}" class="fs" text-anchor="middle">last</text>')
        x0, x1 = left, left + 11 * c - 3
        ay = y - 9
        if arrow == "east":
            o.append(f'<path d="M{x0} {ay}H{x1 + 14}m-7 -4l7 4l-7 4" class="fa"/><text x="{x1 + 20}" y="{ay + 4}" class="fs">{"time" if y == top else "east"}</text>')
        else:
            o.append(f'<path d="M{x1} {ay}H{x0 - 14}m7 -4l-7 4l7 4" class="fa"/><text x="{x0 - 20}" y="{ay + 4}" class="fs" text-anchor="end">west</text>')

    row(top, list(range(11)), "In time", "generation t0, t0 + 1, ...", "east")
    row(top + gap, list(range(10, -1, -1)), "Cells on a wire that runs east", "what the sheet's drawing shows", "east")
    row(top + 2 * gap, list(range(11)), "Cells on a wire that runs west", "the same frame", "west")
    o.append("</svg>")
    return "".join(o)


def load_ips():
    names = sorted(f[:-3] for f in os.listdir(os.path.join(HERE, "ips")) if f.endswith(".py") and f != "__init__.py")
    ips, extra = [], []
    for n in names:
        mod = importlib.import_module(f"ips.{n}")
        ips.extend(mod.ips())
        if hasattr(mod, "extra_checks"):
            extra.append((n, mod.extra_checks))
    return ips, extra


def load_hdl(ips):
    """({ip id: (Spade text, experiments covered, {experiment: why not}, experiments covered once
    compiled)} for every IP with a model, the Spade compiler's version). Each model is first run
    against the IP's experiments; the texts are written to `hdl/` as a project, compiled, and the
    Verilog run against the experiments too."""
    import check_models as CM
    import check_verilog as CV
    src = os.path.join(HERE, "hdl", "src")
    os.makedirs(src, exist_ok=True)
    out, mods = {}, ["cells"]
    for id, (p, spec) in CM.load().items():
        try:
            done, skipped = CM.cover(p, spec)
        except AssertionError as e:
            raise SystemExit(f"model: {e}")
        name, text = CM.text(spec)
        out[id] = (text, spec.written, done, skipped)
        mods.append(name)
        if not spec.written:
            with open(os.path.join(src, name + ".spade"), "w", encoding="utf-8", newline="\n") as f:
                f.write(text)
    stray = {f for f in os.listdir(src) if f.endswith(".spade")} - {f"{n}.spade" for n in mods} - {"main.spade"}
    if stray:
        raise SystemExit(f"hdl/src: no model has {', '.join(sorted(stray))}")
    with open(os.path.join(src, "main.spade"), "w", encoding="utf-8", newline="\n") as f:
        f.write("//! Behavioural models of the Hutton32b component basis, one entity a component.\n"
                "//! Written by doc/wiki/build.py: the list of the models.\n\n"
                + "".join(f"mod {n};\n" for n in mods))
    with open(os.path.join(HERE, "hdl", "swim.toml"), "w", encoding="utf-8", newline="\n") as f:
        f.write('name = "component_basis"\n')
    version = CV.compile_spade()
    try:
        compiled = CV.check(jobs=JOBS)
    except (AssertionError, CV.Unknown) as e:
        raise SystemExit(f"compiled model: {e}")
    return {id: (*x, compiled[id][0]) for id, x in out.items()}, version


def extra_check(name):
    importlib.import_module(f"ips.{name}").extra_checks()


def box_of(p):
    cx, cy = (p.region[0] + p.region[2]) / 2, (p.region[1] + p.region[3]) / 2
    for i, (_, (x0, y0, x1, y1)) in enumerate(BOXES):
        if x0 <= cx <= x1 and y0 <= cy <= y1:
            return i
    return len(BOXES) - 1


def main():
    t0 = time.time()
    g, col = S.read_rle(), S.colours()
    ips, extra = load_ips()
    results, ran = run_all(ips, "--cached" in sys.argv)
    # the modules' own further checks; with --cached, only those of modules that changed
    stamp_file = os.path.join(os.path.dirname(CACHE), "extra.json")
    stamps = json.load(open(stamp_file, encoding="utf-8")) if "--cached" in sys.argv and os.path.exists(stamp_file) else {}
    due = {}
    for name, f in extra:
        h = hashlib.sha1(b"".join(open(os.path.join(HERE, q), "rb").read() for q in (f"ips/{name}.py", "ip.py", "sheet.py", "src/main.rs"))).hexdigest()
        if stamps.get(name) != h:
            due[name] = h
    with ProcessPoolExecutor(JOBS) as pool:      # processes: a module may put its own probe in place
        list(pool.map(extra_check, due))
    stamps.update(due)
    json.dump(stamps, open(stamp_file, "w", encoding="utf-8"))
    hdl, spade_version = load_hdl(ips)
    import lint_terms
    bad = lint_terms.lint()
    if bad:
        raise SystemExit("the sheet's words outside `sheet` and quotations (TERMS.md):\n  " + "\n  ".join(bad[:40]) + (f"\n  ... {len(bad)} in all" if len(bad) > 40 else ""))
    n_exp = sum(len(p.experiments) for p in ips)
    by_box = {}
    for p in ips:
        by_box.setdefault(box_of(p), []).append(p)
    nav, body = [], []
    for i, (title, rect) in enumerate(BOXES):
        members = by_box.get(i, [])
        nav.append(f'<li><a href="#{slug(title)}">{esc(title)}</a>' + ("<ul>" + "".join(f'<li><a href="#{esc(p.id)}">{esc(p.name)}</a></li>' for p in members) + "</ul>" if len(members) > 1 else "") + "</li>")
        scale = 4 if rect[2] - rect[0] < 110 else (3 if rect[2] - rect[0] < 200 else 2)
        body.append(f'<section class="box" id="{slug(title)}"><h2>{esc(title)}</h2><figure>{box_picture(g, col, rect, scale)}<figcaption>The box as it is on the sheet, cells {rect[0]}..{rect[2]}, {rect[1]}..{rect[3]}. Its captions are the sheet&#39;s own words, not this reference&#39;s: where one is wrong, the entry below says so.</figcaption></figure>')
        if not members:
            body.append('<p class="todo">Not documented yet.</p>')
        for p in members:
            body.append(ip_section(p, g, col, results, hdl))
        body.append("</section>")
    legend = "".join(f'<tr><td><span class="sw" style="background:{hexcol(col[s])}"></span></td><td>{s}</td><td>{esc(STATE_NAMES[s])}</td></tr>' for s in [0, 8] + list(range(9, 32)))
    page = TEMPLATE.replace("{NAV}", "".join(nav)).replace("{BODY}", "".join(body)).replace("{LEGEND}", legend) \
        .replace("{N_IP}", str(len(ips))).replace("{N_EXP}", str(n_exp)) \
        .replace("{STATES}", json.dumps(STATE_NAMES)).replace("{CHARS}", S.CHARS).replace("{N_HDL}", str(len(hdl))).replace("{CELLS}", highlight(open(os.path.join(HERE, "hdl", "src", "cells.spade"), encoding="utf-8").read().strip())).replace("{FRAME_FIG}", frame_figure()).replace("{N_FIND}", str(sum(len(p.findings) for p in ips))).replace("{SPADE}", esc(spade_version)).replace("{N_WRIT}", str(sum(x[1] for x in hdl.values()))).replace("{N_COMP}", str(sum(len(x[4]) for x in hdl.values()))).replace("{N_MODEL}", str(sum(len(x[2]) for x in hdl.values()))).replace("{N_PIT}", str(sum(isinstance(f, I.Pitfall) for p in ips for f in p.findings)))
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        f.write(page)
    print(f"{OUT}: {len(ips)} IPs, {n_exp} experiments ({ran} run now), {len(hdl)} models, {len(page) // 1024} KB, {time.time() - t0:.0f} s")


TEMPLATE = open(os.path.join(HERE, "page.template"), encoding="utf-8").read()

if __name__ == "__main__":
    main()
