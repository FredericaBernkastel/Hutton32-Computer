"""The component sheet as data, and experiments on it through `basis-probe` (GHL).

Nothing here steps a cell: the pattern file is read for pictures and for finding wires, and
every generation is GHL's (`src/main.rs`).

States of Hutton32b (the table's order of a transition is C, N, E, S, W):
     0        ground
     1..8     sensitised: S, S0, S1, S00, S01, S10, S11, S000
     9..12    ordinary transmission, quiescent: east, north, west, south      (13..16 excited)
    17..20    special transmission, quiescent:  east, north, west, south      (21..24 excited)
    25..28    confluent
    29..31    crossing
"""
import os
import re
import subprocess

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
H32C = os.path.normpath(os.path.join(HERE, "..", ".."))        # this repository
SHEET = os.path.join(H32C, "component-basis.rle")
RULE_FILE = os.path.join(H32C, "doc", "Hutton32b.rule")
PROBE = os.path.join(HERE, "target", "release", "basis-probe" + (".exe" if os.name == "nt" else ""))

EAST, NORTH, WEST, SOUTH = 0, 1, 2, 3
STEP = [(1, 0), (0, -1), (-1, 0), (0, 1)]        # (dx, dy), y down
ARROW = "→↑←↓"


def is_ots(s):
    return 9 <= s <= 16


def is_sts(s):
    return 17 <= s <= 24


def is_ts(s):
    return 9 <= s <= 24


def is_conf(s):
    return 25 <= s <= 31


def direction(s):
    return (s - 9) % 4


def excited(s):
    return 13 <= s <= 16 or 21 <= s <= 24


def excite(s):
    """The excited form of a quiescent transmission state."""
    assert 9 <= s <= 12 or 17 <= s <= 20, s
    return s + 4


def colours():
    text = open(RULE_FILE, encoding="utf-8").read()
    col = np.zeros((32, 3), np.uint8)
    for line in text.split("@COLORS", 1)[1].split("@", 1)[0].splitlines():
        f = line.split()
        if len(f) == 4 and all(x.isdigit() for x in f):
            col[int(f[0])] = [int(x) for x in f[1:]]
    return col


def read_rle(path=SHEET):
    text = open(path, encoding="utf-8").read()
    lines = [ln for ln in text.splitlines() if ln and not ln.startswith("#")]
    m = re.match(r"\s*x\s*=\s*(\d+)\s*,\s*y\s*=\s*(\d+)", lines[0])
    width, height = int(m.group(1)), int(m.group(2))
    data = "".join(lines[1:])
    rows, row, i, count = [], [], 0, 0
    while i < len(data):
        ch = data[i]
        if ch.isdigit():
            count = count * 10 + int(ch)
        elif ch == "$":
            rows.append(row)
            rows.extend([] for _ in range(max(count, 1) - 1))
            row, count = [], 0
        elif ch == "!":
            break
        else:
            if ch == ".":
                v = 0
            elif "A" <= ch <= "X":
                v = ord(ch) - 64
            else:
                assert "p" <= ch <= "y", ch
                i += 1
                v = (ord(ch) - ord("p") + 1) * 24 + ord(data[i]) - 64
            row.extend([v] * max(count, 1))
            count = 0
        i += 1
    rows.append(row)
    g = np.zeros((height, width), np.uint8)
    for y, r in enumerate(rows[:height]):
        g[y, :len(r)] = r
    return g


def probe(script, frames=None):
    """Run a script of `basis-probe`; returns ({watch: [(generation, state), ...]}, generation).
    `frames`: {path: (w, h)} of `frames` commands in the script, read back as arrays [t, y, x]."""
    r = subprocess.run([PROBE], input=script, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(r.stderr.strip() or "basis-probe failed")
    watches, generation = {}, 0
    for line in r.stdout.splitlines():
        f = line.split()
        if f[0] == "watch":
            v = [int(x) for x in f[2:]]
            watches[f[1]] = list(zip(v[0::2], v[1::2]))
        elif f[0] == "generation":
            generation = int(f[1])
    if frames is None:
        return watches, generation
    out = {}
    for path, (w, h) in frames.items():
        a = np.fromfile(path, np.uint8)
        out[path] = a.reshape(-1, h, w)
    return watches, generation, out


def q(path):
    return '"' + path.replace("\\", "/") + '"'


def pulses(changes):
    """The generations at which a watched cell became excited, from its list of changes."""
    return [t for t, s in changes if excited(s)]


def excited_at(changes, upto):
    """The set of generations in [0, upto) at which the cell is excited."""
    out = set()
    for (t, s), nxt in zip(changes, changes[1:] + [(upto, 0)]):
        if excited(s):
            out.update(range(t, min(nxt[0], upto)))
    return out


# one character a state, for dumps: ground, sensitised 1..8 (8, the labels' state, as #), ordinary
# transmission quiescent > ^ < v and excited R U L D, special transmission quiescent e n w s and
# excited E N W S, confluent o p q O (25..28), crossing x y z (29..31)
CHARS = ".1234567#>^<vRULDenwsENWSopqOxyz"


def dump(g, x0, y0, x1, y1, ruler=True):
    """Cells x0..x1, y0..y1 of grid `g` as text, a row a line."""
    out = []
    if ruler:
        out.append("     " + "".join(str((x // 10) % 10) if x % 10 == 0 else " " for x in range(x0, x1 + 1)))
        out.append("     " + "".join(str(x % 10) for x in range(x0, x1 + 1)))
    for y in range(y0, y1 + 1):
        out.append(f"{y:4d} " + "".join(CHARS[g[y, x]] if 0 <= y < g.shape[0] and 0 <= x < g.shape[1] else " " for x in range(x0, x1 + 1)))
    return "\n".join(out)


def picture(g, x0, y0, x1, y1, scale=8):
    """Cells x0..x1, y0..y1 as an image in the rule's colours."""
    from PIL import Image
    im = Image.fromarray(colours()[g[y0:y1 + 1, x0:x1 + 1]], "RGB")
    return im.resize((im.width * scale, im.height * scale), Image.NEAREST)


if __name__ == "__main__":
    import sys
    a = sys.argv[1:]
    if a and a[0] == "dump":
        print(dump(read_rle(), *[int(v) for v in a[1:5]]))
    elif a and a[0] == "png":
        picture(read_rle(), *[int(v) for v in a[1:5]], scale=int(a[6]) if len(a) > 6 else 8).save(a[5])
    else:
        print("python sheet.py dump X0 Y0 X1 Y1 | png X0 Y0 X1 Y1 OUT.png [SCALE]")
