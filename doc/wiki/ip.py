"""Components of the sheet as data, and experiments on them that GHL runs (`sheet.probe`).

An IP is a rectangle of the sheet, named cells of it (ports), claims about it, and the experiments
that hold the claims: each drives ports at given generations, watches ports and states what must
be seen. `check(ip)` runs every experiment and fails on the first that GHL does not bear out, so
nothing reaches the page that was not run.

Conventions (see README.md):
  * coordinates are the sheet's own, x to the east, y to the south;
  * a signal is a cell that is excited at a generation; a stream carries one bit a generation
    unless an IP says otherwise;
  * driving a port at generation t means: the port's cell, a quiescent transmission state, is set
    to its excited form when the universe stands at generation t (as if the cell before it had
    been excited at t - 1);
  * a watched port "fires at t" when its cell is excited at generation t.
"""
from dataclasses import dataclass, field

import sheet as S

_SHEET = None


def sheet():
    global _SHEET
    if _SHEET is None:
        _SHEET = S.read_rle()
    return _SHEET


@dataclass
class Port:
    name: str
    kind: str                 # "in", "out", "io" or "tap" (an inner cell worth watching)
    cell: tuple               # (x, y) on the sheet
    note: str = ""


@dataclass
class Experiment:
    """`drive`: {port or (x, y): [generations]}; `expect`: {port or (x, y): [generations at which
    the cell is excited]} within generations [0, run). `quiesce`: before generation 0 every signal
    in flight inside the rectangle (or the IP's own `region` for True) is taken out: excited
    transmission states become quiescent, confluent states 26..28 become 25. `sets`: cells set
    before generation 0, [(x, y, state)], after the quiescing. `window`: only generations
    [a, b) of the watched cells are compared (None: all)."""
    name: str
    drive: dict = field(default_factory=dict)
    expect: dict = field(default_factory=dict)
    run: int = 64
    quiesce: object = True
    sets: list = field(default_factory=list)
    window: tuple = None
    note: str = ""
    show: bool = False        # drawn in the page as a timing diagram
    also: list = field(default_factory=list)   # ports recorded for the diagram, not compared
    load: tuple = None        # (x0, y0, x1, y1) to load instead of the IP's region


class Pitfall(str):
    """A negative finding, in red on the page: whoever follows the caption, the name or intuition
    gets wrong data, loses data, damages the circuit, or has output nobody asked for."""


class Remark(str):
    """Any other finding, in the page's normal type: what a caption or a name means, a property
    that explains the circuit. Nothing goes wrong for want of it."""


@dataclass
class IP:
    id: str
    name: str
    group: str                          # the frame's title on the sheet
    region: tuple                       # (x0, y0, x1, y1) inclusive: what is loaded and drawn
    summary: str = ""
    ports: list = field(default_factory=list)
    function: str = ""                  # the function, as a formula or a sentence
    truth: list = None                  # optional table: [header row, rows...]
    timing: list = field(default_factory=list)       # [(what, value, note)]
    operation: list = field(default_factory=list)    # paragraphs: how it works, cell by cell
    limits: list = field(default_factory=list)       # what it must not be asked to do
    experiments: list = field(default_factory=list)
    core: tuple = None                  # (x0, y0, x1, y1) of the component proper, without the
                                        # demonstration's wires and terminators (None: region)
    behaviour: str = ""                 # the behaviour at the ports, generation by generation, as
                                        # pseudo-code exact enough to be written down in an HDL
    notes: list = field(default_factory=list)        # anything else worth saying (open questions too)
    sheet: str = ""                     # what the sheet calls the component, its ports and its terms,
                                        # quoted; the only place for the sheet's own words (TERMS.md)
    findings: list = field(default_factory=list)     # `Pitfall`s and `Remark`s: what is worth knowing
                                        # before use; each held by an experiment

    def __post_init__(self):
        for f in self.findings:
            if not isinstance(f, (Pitfall, Remark)):
                raise TypeError(f"{self.id}: a finding is a Pitfall or a Remark: {f[:60]!r}")

    def port(self, name):
        for p in self.ports:
            if p.name == name:
                return p
        raise KeyError(f"{self.id}: no port {name}")

    def cell(self, key):
        return tuple(key) if isinstance(key, (tuple, list)) else self.port(key).cell


def quiet(state):
    """A state with its signal taken out."""
    if 13 <= state <= 16 or 21 <= state <= 24:
        return state - 4
    if 26 <= state <= 28:
        return 25
    return state


def run(ip, e):
    """Run experiment `e` of `ip` in GHL: {key: sorted generations at which the cell is excited}
    for every driven and expected cell (driven cells included, to draw them)."""
    g = sheet()
    x0, y0, x1, y1 = e.load or ip.region
    lines = [f"load {S.q(S.SHEET)} {x0} {y0} {x1 - x0 + 1} {y1 - y0 + 1}"]
    state = {}
    if e.quiesce:
        qx0, qy0, qx1, qy1 = (x0, y0, x1, y1) if e.quiesce is True else e.quiesce
        for y in range(qy0, qy1 + 1):
            for x in range(qx0, qx1 + 1):
                s = int(g[y, x])
                if quiet(s) != s:
                    state[(x, y)] = quiet(s)
    for x, y, s in e.sets:
        state[(x, y)] = s
    for (x, y), s in state.items():
        lines.append(f"set {x} {y} {s}")
    for key, times in e.drive.items():
        x, y = ip.cell(key)
        s = state.get((x, y), int(g[y, x]))
        s = quiet(s)
        assert 9 <= s <= 12 or 17 <= s <= 20, f"{ip.id}/{e.name}: port {key} at {(x, y)} is state {s}, no transmission state"
        for t in times:
            lines.append(f"at {t} {x} {y} {s + 4}")
    keys = list(dict.fromkeys(list(e.drive) + list(e.also) + list(e.expect)))
    names = {}
    for i, key in enumerate(keys):
        x, y = ip.cell(key)
        names[f"w{i}"] = key
        lines.append(f"watch w{i} {x} {y}")
    lines.append(f"run {e.run}")
    watches, _ = S.probe("\n".join(lines) + "\n")
    out = {}
    for w, key in names.items():
        k = key if isinstance(key, str) else tuple(key)
        out[k] = sorted(S.excited_at(watches[w], e.run))
    return out


def check(ip, verbose=False):
    """Run every experiment of `ip`; returns {experiment name: seen}. Raises on a mismatch."""
    results = {}
    for e in ip.experiments:
        seen = run(ip, e)
        for key, want in e.expect.items():
            k = key if isinstance(key, str) else tuple(key)
            got = seen[k]
            if e.window:
                a, b = e.window
                got = [t for t in got if a <= t < b]
            if list(want) != got:
                raise AssertionError(f"{ip.id} / {e.name}: {key} fired at {got}, expected {list(want)}")
        results[e.name] = seen
        if verbose:
            print(f"  ok  {ip.id} / {e.name}")
    return results


def latency(ip, drive, out, f, run_for=96, quiesce=True, t0=24):
    """The delay L for which the port `out` spells f(inputs) L generations after the inputs were
    driven: `drive` is {cell or port: bit string}, sent a bit a generation from t0; `f` maps the
    tuple of the inputs' bits at one generation to the output's bit. None if no delay fits."""
    keys = list(drive)
    n = len(drive[keys[0]])
    e = Experiment("latency", drive={k: at(drive[k], t0) for k in keys}, expect={out: []}, run=run_for, quiesce=quiesce)
    seen = set(run(ip, e)[out if isinstance(out, str) else tuple(out)])
    want = [f(tuple(drive[k][i] == "1" for k in keys)) for i in range(n)]
    for lat in range(0, run_for - t0 - n):
        if all((t0 + lat + i in seen) == bool(want[i]) for i in range(n)):
            return lat
    return None


def bits(times, t0, n, period=1):
    """The bits a list of firing generations spells from t0 on: n bits, one every `period`."""
    s = set(times)
    return "".join("1" if t0 + i * period in s else "0" for i in range(n))


def at(bitstring, t0, period=1):
    """The generations at which a bit string, sent from t0 on one bit every `period`, is 1."""
    return [t0 + i * period for i, b in enumerate(bitstring) if b == "1"]
