"""The reference's wording, held: `python lint_terms.py [module ...]` (TERMS.md has the rules).

The sheet's own words may stand in an IP's `sheet` field, and elsewhere only inside “ ” where a
caption is quoted. Everything else an entry shows, its model's Spade text included, is searched
for them. Exits 1 with a line a hit."""
import importlib
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

# (pattern, flags, what to write in its place)
BANNED = [
    (r"pre-?flight", re.I, "start bit"),
    (r"\bpackets?\b", re.I, "frame"),
    (r"\bES\b", 0, "strobe, STB"),
    (r"\bHEAD\w*", 0, "strobe, STB"),
    (r"\bhead (marker|splitter)", re.I, "strobe / start-bit separator"),
    (r"\bgap bits?\b|\bthe gap\b(?! of)", re.I, "guard bits"),
    (r"\bpayload\b", re.I, "data bits"),
    (r"endian", re.I, "LSB first / MSB first"),
    (r"\b(BE|LE)\b", 0, "LSB first / MSB first"),
    (r"(?<!de)multiplexer", re.I, "serialiser (the demultiplexer 1:N is the old signal router)"),
    (r"signal router", re.I, "demultiplexer 1:N"),
    (r"rendez", re.I, "synchroniser"),
    (r"one[- ]pass", re.I, "single-pulse gate"),
    (r"and-pass", re.I, "AND gate with pass-through"),
    (r"\bF-F\b", 0, "flip-flop, latch"),
    (r"phase sync", re.I, "join"),
    (r"edge trigger", re.I, "edge detector"),
    (r"indirect transmission", re.I, "special-to-ordinary line converter"),
    (r"dynamic delay", re.I, "programmable delay line"),
    (r"time counter", re.I, "time-interval counter"),
    (r"pattern detector", re.I, "sequence detector"),
    (r"serial decoder", re.I, "serial address decoder"),
    (r"autosynchronous", re.I, "start-bit synchronisation"),
    (r"active element", re.I, "state cell"),
    (r"convolution", re.I, "tree of pair detectors"),
    (r"\bCLK[12]\b", 0, "START, STOP"),
    (r"\brouters?\b", re.I, "demultiplexer 1:N"),
    (r"set-reset|\bSR latch", re.I, "T flip-flop with reset (its set input toggles)"),
]
OLD_IDS = ["one-pass", "one-pass-reset", "indirect-transmission", "phase-sync", "router-1-2", "router-1-4", "and-pass", "ff-toggle", "ff-on-off",
           "edge-trigger", "head-splitter-8", "head-splitter-16", "packet", "mux", "demux", "splitter", "rendez-vous", "dynamic-delay",
           "serial-decoder", "serial-decoder-final", "pattern-detector-linear", "pattern-detector-tree", "pattern-detector-pairs", "time-counter", "sr-latch"]

QUOTED = re.compile(r"“[^”]*”")


def hits(text):
    """[(the banned word as found, what to write)] in `text`, quotations in “ ” left out."""
    bare = QUOTED.sub("“”", text)
    out = []
    for pat, flags, instead in BANNED:
        for m in re.finditer(pat, bare, flags):
            out.append((m.group(0), instead))
    return out


def texts(p):
    """(where, text) for everything an entry shows but its `sheet` field."""
    yield "name", p.name
    yield "summary", p.summary
    yield "function", p.function if isinstance(p.function, str) else " ".join(map(str, p.function))
    for row in p.truth or []:
        yield "truth", " ".join(map(str, row))
    for q in p.ports:
        yield f"port {q.name}", f"{q.name} {q.note}"
    for t in p.timing:
        yield "timing", " ".join(map(str, t))
    for field in ("operation", "limits", "notes", "findings"):
        for t in getattr(p, field):
            yield field, t
    yield "behaviour", p.behaviour
    for e in p.experiments:
        yield f"experiment {e.name}", f"{e.name} {e.note or ''} " + " ".join(str(k) for k in list(e.drive) + list(e.expect) if isinstance(k, str))


def lint(names=None):
    import check
    import check_models as CM
    names = names or check.modules()
    bad = []
    models = CM.load(names)
    for name in names:
        mod = importlib.import_module(f"ips.{name}")
        for p in mod.ips():
            if p.id in OLD_IDS:
                bad.append(f"{name}: {p.id}: old id (TERMS.md, section 3)")
            if not p.sheet.strip():
                bad.append(f"{name}: {p.id}: no `sheet` field")
            for where, text in texts(p):
                for word, instead in hits(text or ""):
                    bad.append(f"{name}: {p.id}: {where}: “{word}” -> {instead}")
            if p.id in models:
                spade = models[p.id][1].build().spade()
                for word, instead in hits(spade):
                    bad.append(f"{name}: {p.id}: model: “{word}” -> {instead}")
    return bad


if __name__ == "__main__":
    bad = lint(sys.argv[1:] or None)
    for b in bad:
        print(b)
    print(f"{len(bad)} to fix" if bad else "ok: no sheet words outside `sheet` and quotations")
    sys.exit(1 if bad else 0)
