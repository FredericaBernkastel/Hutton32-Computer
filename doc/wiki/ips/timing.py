"""Delays, clock generators, single-pulse gates, the line converter and the join (boxes at x 57..205,
226..288, 384..432 of the sheet, y 0..68).

`extra_checks()` holds what an `Experiment` cannot say: checks of cells that are not excitations, and
sweeps of the ports against the models below (the same models the `behaviour` fields write out)."""
import random

import ip as I
import sheet as S
from ip import IP, Port, Experiment, Pitfall, Remark, at

STREAM = "1011000111010010000101111100110"


def noise(seed, a, b, p):
    """Generations in [a, b), each taken with probability p: a reproducible random stream."""
    r = random.Random(seed)
    return [t for t in range(a, b) if r.random() < p]


# ---------------------------------------------------------------- DELAY

def straight(core, y, x1):
    """The cells that put a straight wire along row `y` in the place of a circuit's `core`."""
    x0, y0, cx1, y1 = core
    return [(x, v, 9 if v == y else 0) for v in range(y0, y1 + 1) for x in range(x0, x1)]


def line(id, name, region, core, a, y, distance, extra, summary, operation, limits=()):
    lat = distance + extra
    t0 = 8
    rnd = noise(extra, 8, 108, 0.5)
    return IP(
        id=id, name=name, group="Delay", region=region, core=core, summary=summary,
        sheet=f"Box “DELAY”, captioned “{extra}”. The ports have no captions.",
        findings=[Remark(f"The caption's number is not the latency. “{extra}” is what the circuit adds to a straight wire between the same two cells; from IN to OUT a signal takes {lat} generations.")],
        ports=[Port("IN", "in", a, "last cell of the input wire"), Port("OUT", "out", y, "first cell of the output wire")],
        function=f"OUT(t + {lat}) = IN(t)",
        timing=[("latency IN → OUT", f"{lat} generations", f"{distance} cells apart: a straight wire takes {distance}"),
                ("delay added", f"{extra} generation" + ("s" if extra > 1 else ""), "over a straight wire between the same two cells"),
                ("bit period", "1 generation", "consecutive generations are independent bits")],
        operation=operation,
        behaviour=f"""state: d[1..{lat}], bits, all 0 at rest
each generation:
    d[1] <- IN;  d[k] <- d[k-1] for k = 2..{lat}
OUT = d[{lat}]                 # OUT(t + {lat}) = IN(t), for every t""",
        limits=list(limits),
        experiments=[
            Experiment("one pulse", drive={"IN": [t0]}, expect={"OUT": [t0 + lat]}, run=t0 + lat + 24),
            Experiment("straight wire in its place", sets=straight(core, a[1], y[0]), drive={"IN": [t0]}, expect={"OUT": [t0 + distance]}, run=t0 + lat + 24, note=f"The circuit's cells replaced by a straight wire: {distance} generations, {extra} fewer."),
            Experiment("stream", drive={"IN": at(STREAM, t0)}, expect={"OUT": at(STREAM, t0 + lat)}, run=t0 + lat + 40, show=True, note=f"IN = {STREAM}, a bit a generation, the earliest first."),
            Experiment("random stream", drive={"IN": rnd}, expect={"OUT": [t + lat for t in rnd]}, run=120 + lat, note="100 generations, each a one with probability 1/2."),
        ])


BIG, BIG_MIN, BIG_REST = 13324, 13316, 13367


def big_delay():
    ring = [56 + 110 * k for k in range(121)]
    first = [1174 + 1210 * k for k in range(11)]
    return IP(
        id="delay-13289", name="Long delay, 13289 generations", group="Delay", region=(58, 47, 100, 63), core=(62, 48, 95, 62),
        sheet="Box “DELAY”, captioned “13289”. The ports have no captions.",
        findings=[
            Remark("The caption's number is not the latency. “13289” is what the circuit adds to a straight wire between the same two cells; from IN to OUT a pulse takes 13324 generations."),
            Pitfall("A second pulse that comes too early can break the circuit for good. After a spacing of 13315 generations, one less than the smallest allowed, every later pulse is lost as well. Spacings of 13305 to 13315 other than 13310 all leave the ring damaged."),
            Pitfall("It is a timer for one pulse, not a delay line for a stream: two pulses in consecutive generations give no output, and two pulses 500 generations apart give outputs at wrong times."),
        ],
        summary="Delays a single pulse by 13289 generations more than a wire: a ring of 110 generations whose turns are counted by two counters of 11, each of which counts by building a wire cell by cell across a break of ten cells.",
        ports=[Port("IN", "in", (61, 55), "last cell of the input wire"), Port("OUT", "out", (96, 55), "first cell of the output wire"),
               Port("RING", "tap", (78, 55), "excited once a turn of the ring"),
               Port("CARRY", "tap", (93, 57), "the first counter's output: every 11th turn"),
               Port("STOP", "tap", (77, 53), "special transmission cell that opens the ring at the end")],
        function=f"OUT(t + {BIG}) = IN(t), for pulses at least {BIG_MIN} generations apart",
        timing=[("latency IN → OUT", f"{BIG} generations", "35 cells apart: a straight wire takes 35"),
                ("delay added", "13289 generations", "over a straight wire between the same two cells"),
                ("turn of the ring", "110 generations", "RING fires 56 + 110 k generations after IN, k = 0..120"),
                ("first counter", "every 11th turn, 1210 generations", "CARRY fires 1174 + 1210 k generations after IN, k = 0..10"),
                ("second counter", "11 carries", "OUT fires once, 50 generations after the last CARRY"),
                ("smallest pulse spacing", f"{BIG_MIN} generations", f"{BIG_MIN - 1} loses the second pulse and breaks the ring"),
                ("back in its initial state", f"{BIG_REST} generations after IN", "")],
        operation=[
            "Ring. IN joins the ring in the cell (62, 55), an OR. The pulse runs east through the upper serpentine, x 62..75, y 52..54, where it crosses twelve confluent cells of the row y = 53 alternately upwards and downwards, reaches the confluent cell (78, 54), goes south through (78, 55) to the confluent cell (78, 56) and west through the lower serpentine, the mirror image with twelve confluent cells in the row y = 57, back to (62, 55). A turn takes 110 generations. The confluent cells of the row y = 55, x = 63, 65, …, 77, are never excited; the delay is the same without them.",
            "First counter. The confluent cell (78, 54) also sends each turn's pulse east into the wire (79, 54), (80, 54), which ends in open ground: the cells (81, 54)..(90, 54) are empty. A single pulse followed by at least five zeros, arriving at the end of an ordinary wire, makes Hutton32 build one more wire cell in the same direction. Each of the first ten turns so lengthens the wire by one cell. After ten the break is closed, and the 11th pulse runs through to (91, 54) and the confluent cell (93, 54).",
            "Reset of the first counter. From (93, 54) the pulse goes south as the carry, through (93, 55)..(93, 57), and north into (93, 53), (93, 52), then west along the row y = 50. The confluent cells (91, 50), (88, 50), (85, 50) and (82, 50) each send a copy south to a confluent cell of the row y = 52, which spreads it through the special transmission cells of the rows y = 52 and y = 53. All ten cells (81, 53)..(90, 53) point south at the built cells and are excited once: an excited special transmission cell destroys the ordinary cell it points at. The break is open again before the next turn's pulse comes.",
            "Second counter. The same construction upside down: the carries run west along the row y = 58 and build the cells (90, 58)..(81, 58), one a carry. The 11th carry passes, runs down x = 78 and along y = 62, and on its way excites through the row y = 60 the ten special cells of the row y = 59, which clear the break.",
            "Output and stop. The passed pulse climbs x = 95 to the confluent cell (95, 55), which excites OUT and sends a copy on north, west along y = 48 and south through the confluent cell (77, 52) into the special transmission cell (77, 53). That one destroys the ring's cell (77, 54). The pulse still in the ring arrives at the open end (76, 54), rebuilds the cell and is used up by it. The ring is whole and empty.",
            "The sum: 121 turns are started before the output, the last one 120 × 110 = 13200 generations after the first, and the way from IN to the counters and from there through both to OUT takes the other 124.",
        ],
        behaviour=f"""state: age, a counter, or none                    # none at rest
each generation:
    if IN and (age is none or age >= {BIG_MIN}):      # a pulse may enter while the last one's
        start a new age at 0 (the old one runs on)  # output is still {BIG - BIG_MIN} generations off
    OUT = 1 exactly when an age equals {BIG}
    drop an age after {BIG}
# i.e. OUT(t + {BIG}) = IN(t) for pulses at least {BIG_MIN} generations apart.
# A pulse less than {BIG_MIN} generations after the last one is a violation: the output is not specified,
# and a spacing of 13305..13315 (except 13310) breaks the ring for good.
# The same as counters, for a pulse at IN at generation 0 (tap signals):
#   RING(56 + 110 k) for k = 0..120;  turn := k
#   CARRY(1174 + 1210 j) for j = 0..10:  turn mod 11 = 10
#   OUT({BIG}):  j = 10, 50 generations after the last CARRY""",
        limits=[
            f"One pulse at a time. The next may come {BIG_MIN} generations after the last, before OUT has fired for it; {BIG_MIN - 1} generations is too early. (Every spacing from {BIG_MIN} to {BIG_REST} generations was run.)",
            "A spacing of 13305 to 13315 generations, except 13310, damages the circuit for good. The second pulse then reaches the open end (76, 54) while the ring's cell (77, 54) is being rebuilt, and changes what is built: a cell of the ring is left missing or of a wrong kind. The second pulse is lost, and after a spacing of 13315 every later one too.",
            "It does not carry bits: two pulses in consecutive generations give no output at all, because a pulse followed by another is a different construction order at the counters' open ends.",
            "Some shorter spacings merge harmlessly (110 generations: the second pulse falls on the first in the ring, one output); most give outputs at wrong times (500 generations: 6944 and 20204).",
            "The empty cells of the two breaks, (81..90, 54) and (81..90, 58), are part of the circuit: nothing else may be placed there.",
        ],
        experiments=[
            Experiment("one pulse", drive={"IN": [0]}, expect={"OUT": [BIG], "RING": ring, "CARRY": first, "STOP": [BIG + 30]}, run=13600, note="The ring's turns, the carries, the output and the stop."),
            Experiment("straight wire in its place", sets=straight((62, 48, 95, 62), 55, 96), drive={"IN": [0]}, expect={"OUT": [35]}, run=200, note="The circuit's cells replaced by a straight wire: 35 generations, 13289 fewer."),
            Experiment("start and first carry", drive={"IN": [0]}, expect={"RING": ring[:12], "CARRY": first[:1], "OUT": []}, run=1300, show=True, note="The first 1300 generations: eleven turns, the first carry."),
            Experiment("smallest spacing", drive={"IN": [0, BIG_MIN]}, expect={"OUT": [BIG, BIG + BIG_MIN]}, run=BIG + BIG_MIN + 100),
            Experiment("one generation too early", drive={"IN": [0, BIG_MIN - 1]}, expect={"OUT": [BIG]}, run=BIG + BIG_MIN + 100, note="The second pulse is lost."),
            Experiment("broken by a pulse too early", drive={"IN": [0, BIG_MIN - 1, 30000, 50000]}, expect={"OUT": [BIG]}, run=64000, note="After a spacing of 13315 the later pulses are lost too, though they come at a permitted distance."),
            Experiment("two pulses in a row", drive={"IN": [0, 1]}, expect={"OUT": []}, run=2 * BIG + 100, note="No output."),
            Experiment("spacing 110", drive={"IN": [0, 110]}, expect={"OUT": [BIG]}, run=2 * BIG + 100, note="The second pulse merges with the first in the ring."),
            Experiment("spacing 500", drive={"IN": [0, 500]}, expect={"OUT": [6944, 20204]}, run=2 * BIG + 100, note="Too early: outputs at wrong times."),
            Experiment("without the row y = 55", drive={"IN": [0]}, sets=[(x, 55, 0) for x in range(63, 78, 2)], expect={"OUT": [BIG], "RING": ring}, run=13600, note="The confluent cells (63..77, 55) removed: the same delay."),
        ])


def delays():
    return [
        line("delay-1", "Delay element, 1 generation", (80, 18, 92, 20), (86, 19, 86, 19), (85, 19), (87, 19), 2, 1,
             "One confluent cell in a wire: one generation more than the wire.",
             ["The confluent cell (86, 19) has one input, the cell (85, 19), and passes it to (87, 19). A signal spends two generations in a confluent cell (states 26 and 27) and one in a wire cell. The states 26, 27 and 28 hold two consecutive bits, so a stream passes unbroken."]),
        line("delay-2", "Delay element, 2 generations", (80, 26, 92, 29), (85, 27, 86, 28), (84, 28), (87, 28), 3, 2,
             "A detour of two cells in a wire: two generations more than the wire.",
             ["The wire leaves its row at (85, 28), which points north, passes (85, 27) and (86, 27) and comes back to the row at (86, 28): four cells where the straight wire has two. A detour always adds an even number of generations; an odd one needs a confluent cell."]),
        line("delay-51", "Delay element, 51 generations", (80, 34, 92, 42), (82, 35, 90, 41), (81, 38), (90, 38), 9, 51,
             "A wire folded into five columns, each through three confluent cells: 51 generations more than the wire.",
             ["The wire climbs x = 82, runs through the five columns x = 84..88 alternately down and up between the rows y = 35 and y = 41, and comes back along y = 41 and x = 90. In each column it crosses the confluent cells of the rows y = 36, 38 and 40.",
              "The path from IN to OUT is 45 steps, 36 more than the straight 9, and its 15 confluent cells add one generation each: 36 + 15 = 51.",
              "Neighbouring columns do not disturb each other: a confluent cell passes a signal only to transmission cells beside it, and beside the confluent cells of a column are confluent cells, not transmission cells. That is why the columns can stand side by side."]),
        big_delay(),
    ]


# ---------------------------------------------------------------- CLOCK

# name of the caption, top row, length of the ring, period, phase of Y on the sheet, x of Y, START -> Y, the ring's path
CLOCKS = [
    ("1", 14, 5, 1, 0, 130, 4, "(128, 15), the confluent cell (129, 15), (129, 14), (128, 14)"),
    ("2 [6]", 22, 6, 2, 1, 130, 4, "(128, 23), the confluent cell (129, 23), (129, 22), the confluent cell (128, 22)"),
    ("3 [6]", 30, 6, 3, 0, 130, 4, "(128, 31), the confluent cell (129, 31), (129, 30), the confluent cell (128, 30)"),
    ("4 [8]", 38, 8, 4, 3, 131, 5, "(128, 39), (129, 39), the confluent cell (130, 39), (130, 38), (129, 38), the confluent cell (128, 38)"),
    ("5", 45, 5, 5, 1, 130, 4, "(128, 46), the confluent cell (129, 46), (129, 45), (128, 45)"),
    ("7", 52, 7, 7, 5, 131, 5, "(128, 53), (129, 53), the confluent cell (130, 53), (130, 52), (129, 52), (128, 52)"),
    ("9", 59, 9, 9, 0, 132, 6, "(128, 60), (129, 60), (130, 60), the confluent cell (131, 60), (131, 59), (130, 59), (129, 59), (128, 59)"),
]


def clock(cap, y, ring, period, phase, xo, lat, path):
    n = cap.split()[0]
    low = y + 1
    start = [(127, low, 9)]
    k = ring // period
    word = "1101000110"[:ring] if ring > 5 else "11010"
    recirculate = lambda ts, end: sorted({t + lat + ring * j for t in ts for j in range(end) if t + lat + ring * j < end})
    conf = 2 if "confluent cell (128" in path else 1
    found, notes = [], []
    if period == 1:
        found = [Remark("The output is not a clock but a constant 1: with every place of the ring taken, Y is excited in every generation and never returns to 0.")]
    elif k > 1:
        found = [Remark(f"One pulse does not start it at its period. In an emptied ring a single pulse at START comes round every {ring} generations; the period {period} needs {k} pulses, {period} generations apart.")]
    if "[" in cap:
        notes = [f"The second number of the caption, “[{ring}]”, equals the length of the ring measured here. That it is meant as the ring's length is a reading; the sheet does not say."]
    fill = f"{k} pulses {period} generation{'s' if period > 1 else ''} apart" if k > 1 else "one pulse"
    return IP(
        id=f"clock-{n}", name=f"Clock generator, period {period}" if period > 1 else "Constant-1 source (clock generator, period 1)", group="Clock", region=(127, y - 1, 140, y + 2), core=(128, y, xo - 1, low),
        sheet=f"Box “CLOCK”, captioned “{cap}”. The output has no caption.",
        findings=found, notes=notes,
        summary=f"Emits a one every {period} generations: a closed ring of {ring} generations with {fill} in it." if period > 1 else f"Emits a one every generation: a closed ring of {ring} generations with every place filled.",
        ports=[Port("Y", "out", (xo, low), "first cell of the output wire"),
               Port("START", "in", (127, low), "optional and empty on the sheet: an east-pointing cell placed here feeds the ring")],
        function=f"Y(t) = 1 when t mod {period} = {phase}, t from the sheet's own state" if period > 1 else "Y(t) = 1 for every t, from the sheet's own state",
        timing=[("period", f"{period} generation{'s' if period > 1 else ''}", ""),
                ("length of the ring", f"{ring} generations", "one turn"),
                ("pulses in the ring", str(k), "ring length / period"),
                ("pulse width", "1 generation", "" if period > 1 else "adjoining pulses: Y is constantly excited"),
                ("latency START → Y", f"{lat} generations", "with an east-pointing cell in START")],
        operation=[
            f"The ring is {path}, and back. A wire cell takes one generation and a confluent cell two: {ring - 2 * conf} + 2 × {conf} = {ring} generations a turn. The confluent cell before Y has two cells beside it that do not point at it, Y and the ring's next cell, and excites both: each turn a copy of what is in the ring leaves by Y.",
            f"The ring is a memory of {ring} bits that repeats whatever is in it. The sheet has {fill} in it, which gives the period {period}." + (f" With one pulse instead of {k} the same cells are a clock of period {ring}." if "[" in cap else (f" A ring of {ring} with all places taken has the period 1; the clock generator of period 5 is the same ring with a single pulse." if n == "1" else "")),
            "It is started by drawing it with a cell already excited. An empty ring stays empty. To start it from a signal, place an east-pointing cell at START: it joins the ring's first cell as an OR, and a pulse sent through it stays in the ring.",
        ],
        behaviour=f"""state: r[0..{ring - 1}], bits                       # one bit a generation of the ring
       d[1..{lat - 1}], bits, 0                     # START's way to Y; absent on the sheet (START = 0)
Y = r[0]
each generation:
    r[0] <- r[{ring - 1}] OR d[{lat - 1}];  r[k] <- r[k-1] for k = 1..{ring - 1}
    d[1] <- START;  d[k] <- d[k-1] for k = 2..{lat - 1}
# i.e. Y(t) = Y(t - {ring}) OR START(t - {lat})
initial state on the sheet, generation 0: Y(t) = 1 when t mod {period} = {phase}, that is
    r[k] = 1 when (-k) mod {period} = {phase}
from rest: r all 0""",
        limits=["There is no input that stops it: a pulse can be added through START, not taken out.",
                "With every signal taken out the output is 0 for ever."] + ([f"Two pulses sent to START a multiple of {ring} generations apart are one pulse in the ring."] if n != "1" else []),
        experiments=[
            Experiment("as drawn", quiesce=False, expect={"Y": [t for t in range(64) if t % period == phase]}, run=64, show=True, note="The sheet's own state."),
            Experiment("long run", quiesce=False, expect={"Y": [t for t in range(1000) if t % period == phase]}, run=1000),
            Experiment("from rest", expect={"Y": []}, run=64, note="Every signal taken out: silent."),
            Experiment("started with one pulse", sets=start, drive={"START": [5]}, expect={"Y": recirculate([5], 80)}, run=80, note=f"One pulse in an empty ring: period {ring}, the length of the ring."),
            Experiment("started as drawn", sets=start, drive={"START": [5 + period * j for j in range(k)]}, expect={"Y": list(range(5 + lat, 80, period))}, run=80, note=f"{fill[0].upper() + fill[1:]} through START: the sheet's clock."),
            Experiment("any word repeats", sets=start, drive={"START": at(word, 5)}, expect={"Y": recirculate(at(word, 5), 80)}, run=80, note=f"The word {word}, its earliest bit first, sent through START comes out every {ring} generations."),
            Experiment("a pulse on a pulse", sets=start, drive={"START": [5, 5 + 2 * ring]}, expect={"Y": recirculate([5], 80)}, run=80, note="A second pulse two turns later falls on the first."),
        ])


# ---------------------------------------------------------------- SINGLE-PULSE GATES

def gate_model(ins, rst, n, warm=True):
    """Y of the single-pulse gate with re-arm: IN and RST generations in, Y's generations in [0, n) out."""
    ins, rst = set(ins), set(rst)
    gate, c1, c2, y, out = 1, 0, 0, 0, []
    for t in range(n):
        if y:
            out.append(t)
        d = (t - 4) in ins if warm or t >= 4 else True
        s = (t - 4) in rst
        gate, c1, c2, y = (int(not (c2 or s)) if gate else int(s)), int(d and gate), c1, c2
    return out


def single_pulse():
    lat = 7
    rnd = noise(3, 10, 90, 0.4)
    first = lambda ts: [min(ts) + lat]
    ex = lambda name, ts, **k: Experiment(name, drive={"IN": ts}, expect={"Y": first(ts)}, run=max(ts) + 40, **k)
    return IP(
        id="single-pulse-gate", name="Single-pulse gate", group="One pass", region=(179, 18, 193, 22), core=(184, 19, 187, 21),
        sheet="Box “ONE PASS”, the upper circuit; input “in”, output “o”.",
        findings=[
            Remark("It works once in its life. The first pulse destroys a cell of the wire, nothing restores it, and every later pulse is lost without a sign."),
            Pitfall("The copy on the sheet is about to be used up: the sheet draws three pulses in its input wire, and with them in place no pulse of yours gets through. Take them out before use."),
        ],
        summary="Lets the first pulse through and cuts its own wire behind it: every later pulse is stopped. It works once.",
        ports=[Port("IN", "in", (183, 20), "last cell of the input wire"), Port("Y", "out", (188, 20), "first cell of the output wire"),
               Port("GATE", "tap", (187, 20), "the cell that is destroyed")],
        function="Y(t + 7) = IN(t) for the first t at which IN is 1; 0 ever after",
        timing=[("latency IN → Y", "7 generations", "5 cells apart, two of the cells between confluent"),
                ("pulses passed", "1", "also of a run of ones in consecutive generations: only its first bit"),
                ("dead time", "for ever", "there is no reset")],
        operation=[
            "The signal runs from IN through the confluent cells (184, 20) and (186, 20) and the wire cell GATE (187, 20) to Y. Both confluent cells also excite the special transmission line above them, (184, 19), (185, 19), (186, 19), which ends in the south-pointing cell (187, 19), aimed at GATE.",
            "The copy taken at (184, 20) reaches (187, 19) in the generation in which the signal itself is in GATE, 6 generations after IN. In the next one the signal is in Y and GATE is destroyed: an excited special transmission cell turns the ordinary cell it points at into ground. The bit right behind the first one therefore already finds no cell.",
            "The second copy, taken at (186, 20), comes one generation later and finds ground: a special transmission cell builds there an ordinary cell in its own direction, south. GATE is now ground or a south-pointing cell, never again one that points east at Y. Later pulses switch it between the two.",
            "The special cell (187, 21) points north at GATE. It keeps a south-pointing GATE from reaching any further: an ordinary cell that points at a special one is destroyed when it is excited, and passes nothing on.",
        ],
        behaviour="""state: used, a bit, 0 as drawn (without the demonstration's signal)
       d[1..7], bits, 0
each generation:
    d[1] <- IN AND NOT used
    used <- used OR IN
    d[k] <- d[k-1] for k = 2..7
Y = d[7]                       # Y(t + 7) = IN(t) for the first one only""",
        limits=["It cannot be used twice: nothing in the circuit builds GATE in its first direction again. The single-pulse gate with re-arm can be.",
                "The sheet draws it with three ones in flight, (180..182, 20): the first passes and the other two are stopped."],
        experiments=[
            Experiment("as drawn", quiesce=False, expect={"IN": [1, 2, 3], "Y": [8]}, run=40, note="The sheet's own state: three ones, of which the first comes out."),
            Experiment("a pulse after the drawn ones", quiesce=False, drive={"IN": [30]}, expect={"Y": [8]}, run=80, note="The three drawn pulses left in: the pulse at 30 is stopped."),
            ex("one pulse", [8]),
            ex("a run of ones", list(range(8, 18))),
            Experiment("stream", drive={"IN": at(STREAM, 8)}, expect={"Y": [15]}, run=64, show=True, note=f"IN = {STREAM}, the earliest bit first: one output."),
            ex("random stream", rnd, note="80 generations, a one with probability 0.4."),
            ex("much later", [8, 500]),
            Experiment("from rest", expect={"Y": []}, run=40),
        ])


RSTQ = (184, 36, 190, 36)       # the demonstration's input; the inverters' ones stay in


def single_pulse_rearm():
    lat = 7
    burst = list(range(20, 27))
    a, b = noise(11, 10, 200, 0.15), noise(12, 10, 200, 0.06)
    c, d = noise(13, 10, 200, 0.5), noise(14, 10, 200, 0.3)

    def ex(name, ins, rst, run, want=None, **k):
        y = gate_model(ins, rst, run)
        assert want is None or y == want, (name, y)
        return Experiment(name, quiesce=RSTQ, drive={"IN": ins, "RST": rst}, expect={"Y": y}, run=run, **k)
    return IP(
        id="single-pulse-gate-rearm", name="Single-pulse gate with re-arm", group="One pass", region=(183, 33, 200, 38), core=(190, 34, 194, 37),
        sheet="Box “ONE PASS”, the lower circuit; inputs “RST” and “in”, output “o”.",
        findings=[
            Pitfall("It does not pass one bit but a window of 3 generations: ones in the two generations after the first pulse pass as well."),
            Pitfall("RST is not a reset but a toggle. It opens a closed gate and closes an open one; two pulses at RST in a row leave the gate as it was."),
            Pitfall("Started with every cell unexcited it sends three ones nobody asked for (generations 3 to 5) and closes itself: the first real pulse is lost."),
        ],
        summary="Lets one pulse through and closes behind it until a pulse at RST opens it again.",
        ports=[Port("IN", "in", (190, 36), "last cell of the input wire"), Port("RST", "in", (189, 34), "last cell of the re-arm wire: a pulse toggles the gate"),
               Port("Y", "out", (193, 36), "first cell of the output wire")],
        function="Y(t + 7) = IN(t) while open; the first pulse closes it, RST opens it (or closes an open one)",
        timing=[("latency IN → Y", "7 generations", "3 cells apart"),
                ("window", "3 generations", "bits in the two generations after the first pulse still pass; the next are stopped"),
                ("RST → IN", "1 generation", "the first generation after RST at which IN is let through"),
                ("IN → RST", "3 generations", "the smallest distance at which RST opens the gate the pulse closes"),
                ("output at rest", "0", "the two inverters inside are excited every generation")],
        operation=[
            "Data path: two inverters in series. The confluent cell (191, 36) has IN on its west and the never driven cell (192, 36) on its east, Hutton32b's XNOR arrangement, so it is a NOT; its north output (191, 35) leads through (192, 35) into the confluent cell (193, 35), whose other input (194, 35) is never driven either: the second NOT. Its output is Y, south of it. The first one's south output ends in the stub (191, 37), (192, 37).",
            "The gate is the cell (193, 34), north of the second NOT. The XNOR arrangement needs a transmission cell on each of the two free sides. While (193, 34) is there, (193, 35) inverts; when it is ground, the same confluent cell is the plain AND of its two inputs, and (194, 35) is always 0: it is never excited.",
            "Closing. When the second NOT is excited it excites both Y and (193, 34). That cell points east at the special transmission cell (194, 34), and an ordinary cell that points at a special one and is excited becomes ground. The pulse removes the gate as it leaves. Two more generations are already inside the confluent cell's delay, so up to three consecutive bits pass.",
            "Opening. RST passes the confluent cell (190, 34), which turns it into a signal of the special line (191, 34), (192, 34). That line points east at the place of the gate: into ground it builds an east-pointing ordinary cell, the gate, in a single generation. If the gate is there, the same pulse destroys it.",
        ],
        behaviour="""state: gate, a bit, 1 as drawn; c1, c2, y, bits, 0
       i[1..4], r[1..4], bits, 0            # the inputs' delay lines
outputs: Y = y
each generation (all right-hand sides are the old values):
    if gate: gate <- NOT (c2 OR r[4])       # closed by its own output, or by RST
    else:    gate <- r[4]                   # opened by RST
    c1 <- i[4] AND gate
    c2 <- c1
    y  <- c2
    i[1] <- IN;  i[k] <- i[k-1];  r[1] <- RST;  r[k] <- r[k-1]    (k = 2..4)
# where i[4] at generation t is IN(t - 4) and r[4] is RST(t - 4)
start from complete rest (no excited cell at all): the same with i[1..4] = 1 at generation 0""",
        limits=["RST toggles. A pulse at RST while the gate is open closes it; two pulses in consecutive generations open and close it. Send RST exactly once after each passed pulse, at least 3 generations after it.",
                "It passes a window of 3 generations, not one bit: for one pulse out, the input's ones must not come in consecutive or next-but-one generations.",
                "Started from complete rest it sends three spurious ones (generations 3, 4, 5) while the first inverter wakes, and is closed by them. The sheet draws it with the inverters excited."],
        experiments=[
            Experiment("as drawn", quiesce=False, expect={"IN": [1, 4, 5, 6], "Y": [8]}, run=48, note="The sheet's own demonstration, 1 0 0 1 1 1, the earliest bit first: the first passes."),
            ex("one pulse, re-arm, one pulse", [20, 28, 50, 60], [36], 80, [27, 57], show=True, note="The pulse at 28 is stopped, RST at 36 opens the gate, 50 passes, 60 is stopped."),
            ex("window of three", burst, [], 60, [27, 28, 29], note="Seven ones in consecutive generations: three pass."),
            ex("one, zero, one", [20, 22, 23], [], 60, [27, 29], note="The window counts generations, not ones."),
            ex("RST and IN together", [20, 40, 60], [40], 80, [27, 67], note="IN in the generation of RST is stopped; the gate stays open for the next."),
            ex("IN one generation after RST", [20, 41, 60], [40], 80, [27, 48]),
            ex("RST 3 after IN", [20, 60], [23], 80, [27, 67], note="The gate is opened again."),
            ex("RST 2 after IN", [20, 60], [22], 80, [27], note="Too early: RST meets the gate before the pulse has removed it."),
            ex("RST on an open gate", [50], [30], 80, [], note="It closes it."),
            ex("RST twice", [20, 50], [30, 31], 80, [27], note="Opened and closed."),
            ex("IN held", list(range(20, 80)), [40], 80, [27, 28, 29, 48, 49, 50]),
            ex("random, sparse", a, b, 220),
            ex("random, dense", c, d, 220),
            Experiment("from rest", expect={"Y": [3, 4, 5]}, run=40, note="Every signal taken out, the inverters' too: three spurious ones."),
            Experiment("closed after a start from rest", drive={"IN": [30]}, expect={"Y": [3, 4, 5]}, run=60),
        ])


# ---------------------------------------------------------------- LINE CONVERTER

def converter():
    lat = 27
    a, b = noise(21, 20, 140, 0.5), noise(22, 20, 140, 0.5)
    cold = [3, 4, 5, 6, 7, 8]
    inwire = (237, 65, 247, 65)
    return IP(
        id="line-converter", name="Special-to-ordinary line converter", group="Indirect transmission", region=(237, 63, 277, 67), core=(248, 64, 266, 66),
        sheet="Box “INDIRECT TRANSMISSION”. Neither the circuit nor its ports have captions.",
        findings=[
            Pitfall("The special line must not touch the receiver. If it is made one cell longer, the first pulse destroys the receiving confluent cell and nothing arrives."),
            Pitfall("The crossing wire is drawn with an open end. A pulse on X changes its last cell and leaves a cell beyond it; put a terminator at (248, 63) before using it."),
            Pitfall("Started with every cell unexcited Y sends six ones nobody asked for, generations 3 to 8."),
        ],
        summary="Takes a stream over from a special transmission line to an ordinary wire without a signal passing between them: the line builds and destroys one cell, and the receiver watches whether the cell is there.",
        ports=[Port("A", "in", (247, 65), "last cell of the ordinary input wire"), Port("Y", "out", (267, 65), "first cell of the ordinary output wire"),
               Port("LINE", "tap", (257, 65), "last cell of the special transmission line"),
               Port("X", "in", (248, 66), "a second wire that crosses the line's beginning, from the south"),
               Port("X'", "out", (248, 64), "the crossing wire's continuation to the north")],
        function="Y(t + 27) = A(t)",
        timing=[("latency A → Y", "27 generations", "20 cells apart"), ("bit period", "1 generation", "any stream"),
                ("latency A → LINE", "10 generations", "9 cells of special line; a longer line adds one a cell"),
                ("latency X → X'", "2 generations", "the crossing takes no more than a wire"),
                ("output at rest", "0", "")],
        operation=[
            "Sender. The confluent cell (248, 65) hands the stream from the ordinary wire to the special transmission line (249, 65)..(257, 65). The line ends one cell before the receiver and points at the place (258, 65), ground at the start. An excited special cell that points at ground builds an ordinary cell in its direction in one generation, and one that points at an ordinary cell destroys it. Every one of the stream so changes the place, every zero leaves it: the place holds the parity of the ones sent so far.",
            "Sensor. The confluent cell (259, 65) has the place on its west and the never driven cell (260, 65) on its east; (259, 64) and (259, 66) are transmission cells that do not point at it. With the place filled this is Hutton32b's XNOR arrangement with both inputs 0, and the cell is excited every generation. With the place empty it is an AND with an input that is always 0, and is silent. It reads whether the cell exists, not a signal in it.",
            "Decoder. The sensor's two outputs run north and south of the row to the confluent cell (263, 65). The northern way has a confluent cell in it, (261, 64), the southern has none, so the northern copy is one generation older. (263, 65) is the XNOR of the two: 0 exactly when the place has changed from one generation to the next. The confluent cell (266, 65), its second input (266, 64) never driven, inverts that: a one for each change, which is a one for each one sent.",
            "Because only changes count, it does not matter whether the place is filled or empty at the start.",
            "What it is for: a special transmission line cannot be joined to an ordinary wire or to a confluent cell directly, since an excited special cell destroys either. In the other direction a confluent cell is enough, as (248, 65) shows.",
            "The confluent cell (248, 65) also has a wire through it from south to north, X to X'. A confluent cell with an input and an output opposite each other on both axes is a crossing in this rule (states 29, 30, 31): each signal goes straight on in one generation and does not mix with the other.",
        ],
        behaviour="""state: d[1..27], bits, 0;  x[1..2], bits, 0
each generation:
    d[1] <- A;  d[k] <- d[k-1] for k = 2..27
    x[1] <- X;  x[2] <- x[1]
Y  = d[27]                     # Y(t + 27) = A(t), for every t
X' = x[2]                      # X'(t + 2) = X(t), independent of A
# Inside: place(t + 11) = place(t + 10) XOR A(t);  Y(t + 27) = place(t + 11) XOR place(t + 10)
start from complete rest: Y is also 1 in generations 3..8 (the inverter wakes before its input does)""",
        limits=["Started from complete rest Y carries six spurious ones, generations 3 to 8; the sheet draws the two inverting cells excited, and then there are none.",
                "The special line must end one cell before the confluent cell (259, 65). In contact with it, the first pulse destroys the confluent cell.",
                "The crossing wire ends on the sheet in open ground north of (248, 64): a single pulse in it turns (248, 64) into a special transmission cell and leaves a cell at (248, 63). The experiments put a confluent cell at (248, 63) as a terminator.",
                "Nothing may be placed in (258, 65)."],
        experiments=[
            Experiment("as drawn", quiesce=False, expect={"A": [1, 3, 4, 7, 8, 9], "Y": [28, 30, 31, 34, 35, 36]}, run=60, show=True, also=["LINE"], note="The sheet's own demonstration."),
            Experiment("random stream", quiesce=inwire, drive={"A": a}, expect={"Y": [t + lat for t in a], "LINE": [t + 10 for t in a]}, run=180, note="120 generations, a one with probability 1/2."),
            Experiment("all ones", quiesce=inwire, drive={"A": list(range(10, 60))}, expect={"Y": list(range(37, 87))}, run=110),
            Experiment("place filled at the start", quiesce=inwire, sets=[(258, 65, 9)], drive={"A": a}, expect={"Y": [t + lat for t in a]}, window=(40, 180), run=180, note="The same output."),
            Experiment("crossing", quiesce=inwire, sets=[(248, 63, 25)], drive={"A": a, "X": b}, expect={"Y": [t + lat for t in a], "X'": [t + 2 for t in b]}, run=180, note="Two random streams through (248, 65) at once."),
            Experiment("crossing wire as drawn", quiesce=inwire, drive={"X": [10]}, expect={"X'": [12, 13]}, run=60, note="One pulse into the open end: X' is excited twice, the second time as a special cell that builds."),
            Experiment("from rest", expect={"Y": cold}, run=60, note="Every signal taken out: six spurious ones."),
            Experiment("line in contact", quiesce=inwire, sets=[(258, 65, 17)], drive={"A": [10]}, expect={"Y": []}, run=80, note="A tenth cell of special line in (258, 65): the pulse does not arrive."),
        ])


# ---------------------------------------------------------------- JOIN

def join_model(a, b, n):
    """Y of the join: A and B generations in, Y's generations in [0, n) out."""
    a, b = set(a), set(b)
    bolt_a = bolt_b = 1
    f, out = set(), []
    for t in range(n):
        if t - 6 in f:
            out.append(t)
        back = t - 10 in f
        if (t - 7 in a or t - 7 in b) and not bolt_a and not bolt_b:
            f.add(t)
        bolt_a ^= int(t - 6 in a or back)
        bolt_b ^= int(t - 6 in b or back)
    return out


def join():
    lat = 13

    def ex(name, a, b, run, want=None, **k):
        y = join_model(a, b, run)
        assert want is None or y == want, (name, y)
        return Experiment(name, drive={"A": a, "B": b}, expect={"Y": y}, run=run, **k)
    return IP(
        id="join", name="Join (waits for a pulse on both inputs)", group="Phase sync", region=(399, 13, 417, 21), core=(409, 14, 413, 20),
        sheet="Box “PHASE SYNC”. Neither the circuit nor its ports have captions.",
        findings=[
            Remark("It does not bring two streams into phase. It takes one pulse from each input and gives a single pulse, 13 generations after the later one."),
            Pitfall("A second pulse on the same input before the other has come cancels the first, without a sign: A, A, B gives nothing."),
            Pitfall("A pair that comes too early is lost and can take the next pair with it: with pairs at 20, 25 and 80 only the first gives an output."),
        ],
        summary="Waits for a pulse on each of two inputs, whatever their distance in time, and then sends one pulse, timed by the later one.",
        ports=[Port("A", "in", (408, 14), "last cell of the upper input wire"), Port("B", "in", (408, 20), "last cell of the lower input wire"),
               Port("Y", "out", (414, 17), "first cell of the output wire")],
        function="Y(max(tA, tB) + 13) = 1 for one pulse at A at tA and one at B at tB",
        timing=[("latency, later input → Y", "13 generations", "9 cells apart"),
                ("waiting time", "unlimited", "the first pulse is held as a missing cell"),
                ("smallest repetition", "12 generations", "from the later pulse of a pair to the first of the next"),
                ("output at rest", "0", "")],
        operation=[
            "The confluent cell (411, 17) is the gate. Three cells point at it: (410, 17) from the west, which carries the signal, and the bolts (411, 16) from the north and (411, 18) from the south, which are never excited. A confluent cell is excited when every transmission cell that points at it is, so a bolt that is there holds the gate shut.",
            "A pulse at A is split at (409, 14). One copy goes on to the confluent cell (411, 14) and into the special transmission cell (411, 15), which points south at the upper bolt and destroys it. The other goes down through (409, 15) and (409, 16) to (409, 17) and (410, 17), and is at the gate just when the bolt is gone. B does the same from below, with (411, 19) and the lower bolt; both signals meet in (409, 17), an OR.",
            "The first pulse removes its own bolt and is stopped by the other one. The second removes the other and finds the gate open. If both come together, both bolts go at once and one pulse passes.",
            "The passed pulse goes through (412, 17) to the confluent cell (413, 17), which excites Y and sends two copies back, by (413, 16) and (413, 15) to the confluent cell (412, 15), and by (413, 18) and (413, 19) to (412, 19). They excite the two special cells once more, which now point at ground and build the bolts again. The circuit is in its initial state 18 generations after the later pulse.",
        ],
        behaviour="""state: boltA, boltB, bits, 1 (present)
       a[1..7], b[1..7], f[1..10], bits, 0     # delay lines
each generation (all right-hand sides are the old values):
    fire = (a[7] OR b[7]) AND NOT boltA AND NOT boltB
    back = f[10]
    boltA <- boltA XOR (a[6] OR back)
    boltB <- boltB XOR (b[6] OR back)
    a[1] <- A;  b[1] <- B;  f[1] <- fire;  a, b, f shift by one
Y = f[6]
# a[k] at generation t is A(t - k), f[k] is fire(t - k): Y(t) = fire(t - 6), fire at max(tA, tB) + 7""",
        limits=["One pulse at each input, then the next pair. A second pulse at A before B has come builds A's bolt again, and that first pulse is forgotten: the bolts toggle. B then waits for the next pulse at A.",
                "The first pulse of the next pair must come at least 12 generations after the later pulse of the last one. At 11 it meets the bolts before they are rebuilt.",
                "It does not carry a stream: between the later pulse and the bolts' return a further pulse can pass as a second output."],
        experiments=[
            Experiment("as drawn", quiesce=False, expect={"A": [2], "B": [8], "Y": [21]}, run=60, note="The sheet's own demonstration: B six generations after A."),
            ex("four pairs", [20, 60, 110, 150], [20, 64, 100, 180], 220, [33, 77, 123, 193], show=True, note="Together; A first by 4; B first by 10; A first by 30."),
            ex("far apart", [10], [1000], 1040, [1013]),
            ex("A alone", [10], [], 100, []),
            ex("B alone", [], [10], 100, []),
            ex("smallest repetition", [20, 32, 48], [20, 36, 52], 100, [33, 49, 65], note="The next pair begins 12 generations after the later pulse of the last."),
            ex("one generation too early", [20, 31], [20, 31], 100, [33], note="11 generations: the second pair is lost."),
            ex("an early pair costs the next", [20, 25, 80, 120], [20, 25, 80, 120], 160, [33, 133], note="The pairs at 25 and at 80 give no output; the one at 120 does."),
            ex("A twice before B", [20, 30], [40], 100, [], note="The second pulse at A takes the first one back."),
            ex("B waits after A twice", [20, 30, 80], [40], 120, [93], note="A at 80 completes the pair with B at 40."),
            ex("random, sparse", noise(31, 5, 200, 0.05), noise(32, 5, 200, 0.05), 230, note="Outside the intended use: the model of the behaviour field still holds."),
            ex("random, dense", noise(33, 5, 200, 0.4), noise(34, 5, 200, 0.4), 230, note="The same."),
        ])


def ips():
    return delays() + [clock(*c) for c in CLOCKS] + [single_pulse(), single_pulse_rearm(), converter(), join()]


# ---------------------------------------------------------------- what an Experiment cannot say

def _cells(ip, e, cells, n):
    """The states of `cells` at generation n of experiment `e` of `ip`."""
    probe, seen = S.probe, {}

    def with_watches(script):
        run_at = script.rindex("run ")
        w, g = probe(script[:run_at] + "".join(f"watch c{i} {x} {y}\n" for i, (x, y) in enumerate(cells)) + f"run {n + 1}\n")
        seen.update(w)
        return w, g
    S.probe = with_watches
    try:
        I.run(ip, e)
    finally:
        S.probe = probe
    return [[s for t, s in seen[f"c{i}"] if t <= n][-1] for i in range(len(cells))]


def extra_checks():
    by = {p.id: p for p in ips()}
    g = I.sheet()

    # The long delay is in its initial state again BIG_REST generations after IN, and not one earlier
    p = by["delay-13289"]
    x0, y0, x1, y1 = p.region
    cells = [(x, y) for y in range(y0, y1 + 1) for x in range(x0, x1 + 1)]
    rest = [I.quiet(int(g[y, x])) for x, y in cells]
    e = Experiment("rest", drive={"IN": [0]})
    assert _cells(p, e, cells, BIG_REST) == rest, "delay-13289: not at rest"
    assert _cells(p, e, cells, BIG_REST - 1) != rest, "delay-13289: at rest earlier than said"

    # ... and a second pulse in the last generations before BIG_MIN leaves the ring damaged
    joint = [(75, 54), (76, 54), (77, 54)]
    whole = [int(g[y, x]) for x, y in joint]
    for d in range(13302, 13318):
        damaged = _cells(p, Experiment("damage", drive={"IN": [0, d]}), joint, 13500) != whole
        assert damaged == (13305 <= d <= 13315 and d != 13310), f"delay-13289: spacing {d}, damaged: {damaged}"

    # Single-pulse gate: the gate cell after a pulse is ground or points south
    p = by["single-pulse-gate"]
    for ts in ([8], [8, 9], [8, 10, 20], list(range(8, 30))):
        s, = _cells(p, Experiment("gate", drive={"IN": ts}), [(187, 20)], 60)
        assert s in (0, 12), f"single-pulse-gate: the gate is state {s}"

    # Line converter: a line in contact with the confluent cell destroys it
    p = by["line-converter"]
    s, = _cells(p, Experiment("contact", sets=[(258, 65, 17)], drive={"A": [10]}), [(259, 65)], 60)
    assert s == 0, f"line-converter: the confluent cell is state {s}"
    # ... and a pulse on the crossing wire as drawn changes the wire's end
    seen = _cells(p, Experiment("open end", quiesce=(237, 65, 247, 65), drive={"X": [10]}), [(248, 64), (248, 63)], 50)
    assert seen == [18, 8], f"line-converter: the crossing wire's end is {seen}"

    # Join: every distance of the two pulses from -12 to 12, and the initial state 18 generations on
    p = by["join"]
    x0, y0, x1, y1 = p.core
    cells = [(x, y) for y in range(y0, y1 + 1) for x in range(x0, x1 + 1)]
    rest = [int(g[y, x]) for x, y in cells]
    for d in range(-12, 13):
        a, b = 20, 20 + d
        e = Experiment("distance", drive={"A": [a], "B": [b]}, expect={"Y": []}, run=80)
        assert I.run(p, e)["Y"] == [max(a, b) + 13], f"join: distance {d}"
    assert _cells(p, Experiment("rest", drive={"A": [20], "B": [20]}), cells, 38) == rest, "join: not at rest"
