"""SEVEN-SEGMENT DIGITS (frame x 0..250, y 571..717): two latches and three digits built from them.

A segment is lit while its cells are excited in every generation. What holds it lit is one cell,
its GATE, that is either ground or an ordinary transmission cell. The expected values of the longer
experiments are computed from the port models `toggle_latch` and `clear_latch` below, which are the
`behaviour` fields in Python; the short ones are written out.

`extra_checks()` holds what an excitation of a port cannot say: the states of the gate cells, the
whole picture of the digits 0..9, the extent and the settling time of the segments, and that the
filling of the third digit carries no signal. `python ips/display.py` runs it.
"""
import os
import random
import sys
import tempfile

if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np  # noqa: E402

import sheet as S  # noqa: E402
from ip import IP, Port, Experiment, Pitfall, Remark, quiet, sheet  # noqa: E402

GROUP = "7-segment"
SEG = "GFEDCBA"                      # the order of the input wires, from west to east
DIGITS = ["ABCDEF", "BC", "ABDEG", "ABCDG", "BCFG", "ACDFG", "ACDEFG", "ABC", "ABCDEFG", "ABCDFG"]

# ---------------------------------------------------------------- the models


def toggle_latch(sets, rsts, n, s, r):
    """The latch of the first digit. `s`, `r`: from the input to the gate's change by T and by
    RST. Returns the gate's presence P[0..n) and its excitation E[0..n)."""
    sets, rsts = set(sets), set(rsts)
    P, E = [0] * n, [0] * n
    for t in range(1, n):
        read = t >= 15 and E[t - 15]
        P[t] = P[t - 1] ^ int(t - s in sets or bool(t - r in rsts and read))
        E[t] = P[t] & P[t - 1]
    return P, E


def clear_latch(sets, rsts, n, s, r):
    """The latch of the second and third digit; P as above."""
    sets, rsts = set(sets), set(rsts)
    P = [0] * n
    for t in range(1, n):
        P[t] = 1 - P[t - 1] if t - s in sets else 0 if t - r in rsts else P[t - 1]
    return P


def empty_ring_out(ts, rsts, n):
    """OUT of `seg-latch-clear` when its source ring is empty at the start."""
    P, H = clear_latch(ts, rsts, n, 7, 7), [0] * n
    for t in range(n):
        H[t] = int(t >= 5 and H[t - 5] or t - 8 in ts)
    return [t for t in range(2, n) if P[t - 2] and H[t - 2]]


def ones(v, delay, n):
    """The generations below n at which a signal `v`, seen `delay` generations later, is 1."""
    return [t + delay for t, x in enumerate(v) if x and t + delay < n]


def span(a, b):
    return list(range(a, b))


# ---------------------------------------------------------------- the digits' data

IN_A = [(x, 688) for x in range(13, 28, 2)]
GATE_A = [(32, 644), (31, 637), (31, 667), (32, 674), (74, 671), (74, 643), (32, 616)]
Y_A = [(32, 643), (31, 636), (31, 666), (32, 673), (74, 670), (74, 642), (32, 615)]
SET_A = [64, 68, 36, 28, 87, 109, 80]           # input to the gate's change
RST_A = [59, 66, 34, 27, 80, 108, 88]
LIT_A = [106, 116, 82, 72, 128, 150, 122]       # input to the whole segment lit
DARK_A = [107, 120, 86, 77, 127, 155, 136]      # RST to the whole segment dark
CELLS_A = [176, 182, 180, 178, 175, 175, 176]

IN_B = [(x, 715) for x in range(143, 158, 2)]
GATE_B = [(137, 658), (117, 624), (116, 682), (137, 679), (145, 677), (145, 631), (140, 611)]
Y_B = [(136, 659), (116, 623), (117, 683), (136, 678), (146, 678), (144, 630), (141, 610)]
CELLS_B = [324, 324, 323, 324, 324, 323, 323]
# the rectangle of each segment's cells, its feed included (x0, y0, x1, y1)
BOX_A = [(32, 641, 65, 647), (31, 618, 42, 643), (31, 646, 42, 671), (32, 669, 65, 676), (64, 646, 74, 673), (64, 618, 74, 645), (32, 613, 65, 619)]
BOX_B = [(113, 644, 149, 659), (104, 607, 116, 643), (104, 653, 121, 689), (113, 677, 149, 697), (146, 653, 157, 689), (144, 608, 157, 644), (113, 599, 149, 613)]
SHIFT = 88                                       # the third digit is the second, 88 cells east


def east(cells):
    return [(x + SHIFT, y) for x, y in cells]


def streams(seed, n, p_set, p_rst):
    """Random pulses in [0, n) on the seven inputs and RST."""
    rng = random.Random(seed)
    return {k: [t for t in range(n) if rng.random() < (p_rst if k == "RST" else p_set)] for k in list(SEG) + ["RST"]}


def frames_of(period, lead, masks):
    """RST every `period` generations and `lead` later the bits of the next mask."""
    d = {k: [] for k in list(SEG) + ["RST"]}
    for i, m in enumerate(masks):
        d["RST"].append(i * period)
        for k in range(7):
            if m >> k & 1:
                d[SEG[k]].append(i * period + lead)
    return d


def expect_a(d, n):
    return {"Y" + k: ones(toggle_latch(d.get(k, []), d.get("RST", []), n, SET_A[i], RST_A[i])[1], 1, n) for i, k in enumerate(SEG)}


def expect_b(d, n):
    return {"Y" + k: ones(clear_latch(d.get(k, []), d.get("RST", []), n, 189, 188), 2, n) for k in SEG}


def digit_ports(ins, ys, gates, boxes):
    where = dict(A="top", B="upper right", C="lower right", D="bottom", E="lower left", F="upper left", G="middle")
    return ([Port(k, "in", ins[i], f"a pulse toggles segment {k}, the {where[k]} one, x {boxes[i][0]}..{boxes[i][2]}, y {boxes[i][1]}..{boxes[i][3]}") for i, k in enumerate(SEG)]
            + [Port("RST", "in", ins[7], "a pulse turns every lit segment off")]
            + [Port("Y" + k, "out", ys[i], f"first cell of the feed of segment {k}; its gate is {gates[i]}") for i, k in enumerate(SEG)])


# ---------------------------------------------------------------- the IPs


def latch_a():
    n = 120
    rnd = streams(5, 90, 0.10, 0.12)
    s, r = rnd["A"], rnd["RST"]
    wide = (28, 612, 70, 622)
    ex = lambda name, sets, rsts, out, run, **k: Experiment(name, drive={"T": sets, "RST": rsts}, expect={"OUT": out}, run=run, quiesce=False, load=wide, **k)
    return IP(
        id="seg-latch-toggle", name="Segment latch, toggle with read-back reset", group=GROUP,
        region=(29, 614, 36, 621), core=(30, 615, 34, 619),
        summary="Holds one segment lit or dark in the presence of a single cell: T toggles it, RST turns it off. The latch of the first digit, drawn here at segment A.",
        sheet='The box is captioned “7-segment”; the latch has no caption of its own. Its inputs are branches of the wires captioned “A” and “RST”.',
        findings=[
            Remark("A pulse on T toggles the latch, it does not set it: a pulse to a lit segment turns it off."),
            Pitfall("RST works only through the light it reads back: a RST less than 13 generations after T is lost."),
            Pitfall("A second RST 1 to 14 generations after the first lights the segment again.")],
        ports=[Port("T", "in", (31, 619), "last cell of the segment's input wire"), Port("RST", "in", (34, 620), "last cell of the reset wire"),
               Port("OUT", "out", (32, 615), "first cell of the segment's feed"), Port("GATE", "tap", (32, 616), "ground: dark; north-pointing ordinary cell: lit")],
        function="T(t) toggles GATE at t + 5; RST(t) removes GATE at t + 8 if GATE was excited at t - 7; OUT is 1 in every generation while GATE stands, from 2 generations after it is built until 1 after it is removed",
        truth=[["T", "RST", "GATE before", "GATE after"], ["0", "0", "P", "P"], ["1", "0", "P", "NOT P"], ["0", "1", "0", "0"], ["0", "1", "1", "0"]],
        timing=[("T → OUT on", "7 generations", "gate built after 5, excited after 6"), ("T → OUT off", "6 generations", "a pulse on T while lit"), ("RST → OUT off", "9 generations", "gate removed after 8"),
                ("shortest T spacing", "1 generation", "each pulse toggles"), ("RST after T, earliest that clears", "13 generations", "12 is ignored"), ("RST after RST", "15 generations or more", "1 to 14: the second pulse lights the segment again")],
        operation=[
            "Source. The cells (30, 615), (30, 616), (31, 615) and the confluent cell (31, 616) are a ring with a signal in every cell: the confluent cell is excited in every generation and offers a one to the cell east of it.",
            "Gate. That cell, (32, 616), is ground in the dark state and nothing leaves the source. In the lit state it is a north-pointing ordinary transmission cell, which the confluent cell excites in every generation; it passes the stream of ones through (32, 615), (33, 615) and (33, 616) to the confluent cell (34, 616) and so to the segment.",
            "Writing. The special transmission cell (32, 617) points at the gate. When it is excited and the gate is ground, the next generation has a quiescent ordinary cell of the same direction there; when it is excited and the gate is a transmission cell, the next generation has ground there. Either way it takes one generation, and there is no intermediate sensitised state. A pulse on T runs through (32, 619) and the confluent cell (32, 618), which turns the ordinary signal into a special one, and so toggles the gate.",
            "Reset. The confluent cell (34, 616) also feeds the wire (34, 617), (34, 618) down to the confluent cell (34, 619), where it meets RST from the south: the AND of RST and the segment's own light. Its output joins the T path at (32, 619). RST therefore becomes a toggle in a lit latch and nothing in a dark one.",
            "The read-back is 15 generations old when it acts: 7 from the gate to (34, 618) and 8 from there to the gate again. This is why RST ignores a gate younger than 16 generations, and why a second RST less than 15 generations after the first still sees the old light and toggles the gate back.",
        ],
        behaviour="""state: P (gate present), all histories 0 at rest
every generation t:
    E(t)   = P(t) AND P(t-1)                                  // the gate cell is excited
    cmd(t) = T(t-5) OR ( RST(t-8) AND E(t-15) )
    P(t)   = P(t-1) XOR cmd(t)
    OUT(t) = E(t-1)
// T and a RST that acts, arriving at the gate in one generation, are one toggle (OR, not two)""",
        limits=["T toggles: a pulse on T of a lit latch turns it off.", "RST must come 13 generations or more after the last T, and 15 or more after the last RST.",
                "The source ring must keep its signals: once the circuit is quiesced, no pulse on T lights the segment."],
        experiments=[
            ex("on, reset, on, off by T", [4, 50, 80], [30], span(11, 39) + span(57, 86), 100, show=True, note="T at 4 lights, RST at 30 clears, T at 50 lights, T at 80 turns off."),
            ex("RST in the dark", [], [10, 11, 20], [], 60, note="Nothing happens."),
            ex("RST 13 after T clears", [4], [17], span(11, 26), 70),
            ex("RST 12 after T is ignored", [4], [16], span(11, 70), 70),
            ex("second RST after 14 relights", [4], [40, 54], span(11, 49) + span(64, 100), 100, note="The second pulse builds the gate again at 62."),
            ex("second RST after 15 is harmless", [4], [40, 55], span(11, 49), 100),
            ex("T twice, spacing 1", [4, 5], [], [], 40, note="The gate stands for one generation and is never excited."),
            ex("random pulses", s, r, ones(toggle_latch(s, r, n, 5, 8)[1], 1, n), n, note="90 generations of random T and RST against the model of the behaviour field."),
            Experiment("source ring emptied", drive={"T": [4]}, expect={"OUT": []}, run=60, load=wide, note="Every signal taken out, the ring's too: a pulse on T no longer lights anything."),
        ],
        notes=["The six other latches of the digit are the same circuit, turned or mirrored; their timing at the gate is the same (the digit's random experiment)."])


def latch_b():
    n = 120
    rnd = streams(6, 90, 0.3, 0.3)
    s, r = rnd["F"], rnd["RST"]
    e = streams(5, 60, 0.12, 0.05)
    e_t, e_r = e["F"], e["RST"]
    wide = (102, 605, 118, 644)
    ex = lambda name, sets, rsts, out, run, **k: Experiment(name, drive={"T": sets, "RST": rsts}, expect={"OUT": out}, run=run, quiesce=False, load=wide, **k)
    return IP(
        id="seg-latch-clear", name="Segment latch, toggle with direct clear", group=GROUP,
        region=(113, 621, 119, 632), core=(115, 623, 118, 628),
        summary="Holds one segment in the presence of a single cell that switches a confluent cell between blocking and crossing: T toggles it, RST clears it unconditionally. The latch of the second and third digit, drawn here at segment F.",
        sheet='The box is captioned “7-segment”; the latch and the digits it belongs to have no caption of their own.',
        findings=[
            Remark("A pulse on T toggles the latch, it does not set it: a pulse to a lit segment turns it off."),
            Pitfall("T and RST in one generation neither light nor clear the latch reliably: T alone acts, so a dark latch lights and a lit one goes dark.")],
        ports=[Port("T", "in", (116, 629), "last cell of the segment's input wire"), Port("RST", "in", (118, 629), "reset wire, level with T"),
               Port("OUT", "out", (116, 623), "first cell of the segment's feed"), Port("GATE", "tap", (117, 624), "ground: dark; north-pointing ordinary cell: lit")],
        function="T(t) toggles GATE at t + 7; RST(t) clears it at t + 7; OUT(t + 2) = GATE(t)",
        truth=[["T", "RST", "GATE before", "GATE after"], ["0", "0", "P", "P"], ["1", "0", "P", "NOT P"], ["0", "1", "P", "0"], ["1", "1", "0", "1"], ["1", "1", "1", "0"]],
        timing=[("T → OUT", "9 generations", "gate changes after 7"), ("RST → OUT off", "9 generations", "gate removed after 7"), ("shortest spacing of any two commands", "1 generation", "")],
        operation=[
            "Source. The confluent cell (115, 626) and the cells (116, 626), (116, 627), (115, 627) are a ring that a signal goes round in 5 generations; it holds five signals, one a generation. The confluent cell also feeds the branch (115, 625), (116, 625), which points north into the confluent cell (116, 624) with a one in every generation. A pulse on T enters the ring too, from the confluent cell (116, 628) into (116, 627): in a full ring it changes nothing, an empty ring it fills by one signal.",
            "Valve. The confluent cell (116, 624) has two inputs at a right angle, the source from the south and the cell (115, 624) from the west, which is never driven. While the cell east of it, the gate (117, 624), is ground, the confluent cell is an AND with one input at 0 and stays at rest. When the gate is a transmission cell that does not point at it, the confluent cell has an input and an output on both axes: it becomes a crossing and passes each input straight on. The source then crosses it from south to north into (116, 623), and the cell stands in the crossing state 30 (29 where the source runs east or west).",
            "Writing. A pulse on T passes the confluent cell (116, 628) and runs up the special cells (117, 628) to (117, 625). The last one points at the gate: excited, it builds a quiescent ordinary cell of its own direction on ground and removes a transmission cell that is there, in one generation.",
            "Clearing. The gate, when it stands, points at the special transmission cell (117, 623), which points back at it. An ordinary transmission cell that points at a special one and receives a signal becomes ground in the next generation instead of being excited. RST runs up (118, 629) to (118, 625) into the confluent cell (118, 624) beside the gate, and that excited confluent cell is the gate's input: RST removes the gate and does nothing where there is none. The special cell (117, 623) never carries a signal.",
        ],
        behaviour="""state: P (gate present), all histories 0 at rest; H (the source ring), 1 in its history: full
every generation t:
    if   T(t-7):   P(t) = NOT P(t-1)      // also when RST(t-7)
    elif RST(t-7): P(t) = 0
    else:          P(t) = P(t-1)
    H(t)   = H(t-5) OR T(t-8)             // always 1 while the ring is full
    OUT(t) = P(t-2) AND H(t-2)""",
        limits=["T toggles: a pulse on T of a lit latch turns it off.", "T and RST that reach the gate in one generation act as T alone. To light a latch whatever its state, RST must reach the gate one generation ahead of T.",
                "The source ring must be full. After the circuit was quiesced one pulse on T gives an OUT of one 1 in five generations; five pulses on T in consecutive generations fill the ring."],
        experiments=[
            ex("on, reset, on, off by T", [4, 40, 60], [25], span(13, 34) + span(49, 69), 80, show=True, note="T at 4 lights, RST at 25 clears, T at 40 lights, T at 60 turns off."),
            ex("RST one generation after T", [4], [5], [13], 40, note="The gate stands for one generation; OUT carries a single one."),
            ex("RST twice, spacing 1; RST in the dark", [4], [20, 21, 40], span(13, 29), 60),
            ex("T and RST together, from dark", [4], [4], span(13, 60), 60),
            ex("T and RST together, from lit", [4, 30], [30], span(13, 39), 60),
            ex("RST, then T one generation later", [4, 30], [29], span(13, 38) + span(39, 60), 60, note="A lit latch cleared and lit again: OUT is 0 for one generation."),
            ex("random pulses", s, r, ones(clear_latch(s, r, n, 7, 7), 2, n), n, note="90 generations of random T and RST against the model of the behaviour field."),
            Experiment("source ring emptied, T once", drive={"T": [4]}, expect={"OUT": span(14, 60)[::5]}, run=60, load=wide, note="Every signal taken out, the ring's too: the pulse itself enters the ring, and OUT is 1 in one generation of five."),
            Experiment("source ring emptied, T five times", drive={"T": span(4, 9)}, expect={"OUT": [15] + span(17, 60)}, run=60, load=wide, note="Five pulses in consecutive generations fill the ring; the fifth leaves the gate standing."),
            Experiment("source ring emptied, random pulses", drive={"T": e_t, "RST": e_r}, expect={"OUT": empty_ring_out(e_t, e_r, 90)}, run=90, load=wide, note="60 generations of random T and RST against the model of the behaviour field, the ring empty at the start."),
        ],
        notes=["The other latches of the two digits are the same circuit, turned or mirrored."])


def digit_a():
    q = (13, 688, 27, 688)
    masks = list(range(128))
    all128 = frames_of(32, 9, masks)
    n128 = 128 * 32 + 160
    rnd = streams(1, 220, 0.05, 0.05)
    stag = {k: [20 * i] for i, k in enumerate(SEG)} | {"RST": [300]}
    fast = {"C": [9, 40], "RST": [0, 31]}
    ok = {"C": [9, 41], "RST": [0, 32]}
    swap = {"A": [150], "B": [0, 150], "C": [0], "D": [150], "E": [150], "G": [150]}
    own = {k: [0] for k in "GFEDCA"}
    E = lambda name, d, run, **k: Experiment(name, drive=d, expect=expect_a(d, run), run=run, quiesce=q, **k)
    table = "\n".join(f"    {k}: s = {SET_A[i]}, r = {RST_A[i]}" for i, k in enumerate(SEG))
    return IP(
        id="seven-segment-a", name="Seven-segment digit, wired from outside", group=GROUP, region=(13, 613, 82, 688),
        summary="A digit of seven latched segments, each toggled by a pulse on its own wire and all turned off by RST. The wires run around the digit and are not equalised: every segment has its own latency.",
        sheet='The box is captioned “7-segment”; the input wires are captioned “G”, “F”, “E”, “D”, “C”, “B”, “A” and “RST”.',
        findings=[
            Pitfall("A pulse on a segment input toggles the segment, it does not set it: without RST a new digit is the exclusive OR of the old and the new word."),
            Remark("The segments do not change together: from the input to the first lit cell it takes 30 generations (D) to 111 (B)."),
            Pitfall("RST is lost on a segment that was lit too recently: with loads 31 generations apart instead of 32, segment C misses it and the next word turns C off."),
            Pitfall("Two RST pulses 1 to 14 generations apart light the lit segments again.")],
        ports=digit_ports(IN_A, Y_A, GATE_A, BOX_A),
        function="a pulse on input X toggles segment X; a pulse on RST turns every lit segment off; between pulses the segments hold",
        truth=[["digit", "A", "B", "C", "D", "E", "F", "G"]] + [[str(i)] + ["1" if k in s else "0" for k in "ABCDEFG"] for i, s in enumerate(DIGITS)],
        timing=[("input → Y on", ", ".join(f"{k} {SET_A[i] + 2}" for i, k in enumerate(SEG)), "generations; 1 less when the pulse turns the segment off"),
                ("RST → Y off", ", ".join(f"{k} {RST_A[i] + 1}" for i, k in enumerate(SEG)), "generations"),
                ("input → whole segment lit", ", ".join(f"{k} {LIT_A[i]}" for i, k in enumerate(SEG)), "generations"),
                ("RST → whole segment dark", ", ".join(f"{k} {DARK_A[i]}" for i, k in enumerate(SEG)), "generations"),
                ("RST → segment pulses, all in one generation", "9 generations or more", "segment A decides"),
                ("RST → next RST, with that lead", "32 generations or more", "segment C decides"),
                ("size", "70 × 76 cells", "with the input wires")],
        operation=[
            "What is seen. A segment is a block of parallel wires, seven wide, that end in stubs or confluent cells. Dark, all its cells are quiescent (states 9 to 12, blue); lit, all of them are excited in every generation (13 to 16, red). About 180 cells change. The light enters at the feed Y, is spread over the block by a slanted row of confluent cells and runs along it at one cell a generation, so a segment lights and darkens as a front that crosses it.",
            "What holds it. Each segment has one latch of the kind `seg-latch-toggle`: a source of ones and one cell, the gate, that is there or not. The segment has no memory of its own.",
            "Wiring. The eight wires enter from the south at y = 688. Each input wire goes to the T of its latch. The seven bits are parallel, one segment a wire, and have no weights: from west to east the wires at x = 13, 15, 17, 19, 21, 23, 25 are G, F, E, D, C, B, A, and x = 27 is RST. RST is a trunk at x = 27 with a branch to the read-back AND of each latch. Where a wire crosses another it runs through a confluent cell with an input and an output on both axes, which passes both signals straight on.",
            "The sheet's own state has a pulse on G, F, E, D, C and A and none on B and RST: the digit 6 appears.",
        ],
        behaviour=f"""parameters per segment, input to gate (s) and RST to gate (r):
{table}
state per segment X: P_X (gate present), all histories 0 at rest
every generation t, for each segment X:
    E_X(t)   = P_X(t) AND P_X(t-1)
    cmd_X(t) = X(t - s_X) OR ( RST(t - r_X) AND E_X(t-15) )
    P_X(t)   = P_X(t-1) XOR cmd_X(t)
    Y_X(t)   = E_X(t-1)                       // segment X lit
segments = (P_A, P_B, P_C, P_D, P_E, P_F, P_G)""",
        limits=["A pulse on a segment input toggles: to show a new digit, clear first or send only the segments that change.",
                "To load a digit: RST at t, the segments' pulses together at t + 9 or later, the next RST 32 generations or more after the last. One generation less and segment C misses the RST and is then toggled off instead of on.",
                "Two RST pulses less than 15 generations apart light the lit segments again.",
                "The figures above are for the latches. The picture needs up to 155 generations to settle."],
        experiments=[
            Experiment("the sheet's own state", expect=expect_a(own, 200), run=200, quiesce=False, note="Pulses on G, F, E, D, C, A at generation 0: the digit 6."),
            E("1, then the word for 2 without RST", swap, 280, note="B and C at 0; A, B, D, E, G at 150: the segments become A, C, D, E, G."),
            E("each input by itself, then RST", stag, 420, show=True, note="A pulse on G, F, E, D, C, B, A, 20 generations apart, RST at 300."),
            E("all 128 pictures", all128, n128, note="RST every 32 generations, the seven bits 9 generations after it: every subset of the segments once."),
            E("C reloaded after 32 generations", ok, 200), E("C reloaded after 31 generations fails", fast, 200, note="The second RST is ignored and the second pulse turns C off."),
            E("segment pulse 8 generations after RST: A fails", {"A": [0, 108], "RST": [100]}, 260, note="RST and A reach the gate in one generation and act as one toggle: A stays dark."),
            E("segment pulse 9 generations after RST: A holds", {"A": [0, 109], "RST": [100]}, 260),
            E("two RST 14 generations apart", {k: [0] for k in SEG} | {"RST": [150, 164]}, 300, note="All seven segments are lit again after the second RST."),
            E("random pulses", rnd, 380, note="220 generations of random pulses on all eight inputs against the model of the behaviour field."),
        ],
        notes=["The settling times of the whole segments, the cell counts and the pictures of the digits 0 to 9 are held by `extra_checks()`."])


def digit_bc(id, name, region, shift, summary, extra_operation, notes, caption, extra_findings=()):
    mv = (lambda cells: [(x + shift, y) for x, y in cells])
    ins = mv(IN_B)
    q = (ins[0][0], 715, ins[7][0], 715)
    all128 = frames_of(2, 0, list(range(128)))
    rnd = streams(2, 220, 0.2, 0.2)
    stag = {k: [20 * i] for i, k in enumerate(SEG)} | {"RST": [300]}
    load = {k: [0] for k in "BC"} | {"RST": [0, 100]}
    for k in "ABDEG":
        load.setdefault(k, []).append(100)
    each = {"A": [0, 1], "RST": [0, 1]}
    swap = {"A": [150], "B": [0, 150], "C": [0], "D": [150], "E": [150], "G": [150]}
    own = {k: [0] for k in list(SEG) + ["RST"]}
    E = lambda name, d, run, **k: Experiment(name, drive=d, expect=expect_b(d, run), run=run, quiesce=q, **k)
    return IP(
        id=id, name=name, group=GROUP, region=region, summary=summary,
        sheet=caption,
        findings=[
            Pitfall("Without RST a pulse on a segment input toggles the segment, it does not set it: a new word sent alone gives the exclusive OR of the old and the new digit."),
            Pitfall("RST and the new word belong in the same generation: RST is one generation faster and clears first. Loaded in every generation instead of every second, a segment that is 1 twice in a row goes dark.")] + list(extra_findings),
        ports=digit_ports(ins, mv(Y_B), mv(GATE_B), [(a + shift, b, c + shift, d) for a, b, c, d in BOX_B]),
        function="RST(t) together with a seven-bit parallel word on A..G, all in generation t, loads that word: from t + 191 on segment X is lit exactly if X(t) = 1. Without RST a pulse on X toggles segment X",
        truth=[["digit", "A", "B", "C", "D", "E", "F", "G"]] + [[str(i)] + ["1" if k in s else "0" for k in "ABCDEFG"] for i, s in enumerate(DIGITS)],
        timing=[("input → Y", "191 generations", "the same for all seven segments"), ("RST → Y off", "190 generations", "the same for all seven, one less than the inputs"),
                ("input → whole segment lit", "261 generations", "all seven in the same generation"), ("RST → whole segment dark", "262 generations", ""),
                ("shortest period of loads", "2 generations", "RST and word in one generation; at 1 a segment that is lit in two words in a row goes dark"),
                ("shortest spacing of toggles", "1 generation", ""), ("size", f"{region[2] - region[0] + 1} × {region[3] - region[1] + 1} cells", "with the input wires")],
        operation=[
            "What is seen. A segment is a block of parallel wires, nine wide, with pointed ends. Dark, all its cells are quiescent (states 9 to 12, blue); lit, all are excited in every generation (13 to 16, red). The light enters at the feed Y, is spread by a slanted row of confluent cells and runs along the block at one cell a generation. A segment with its feed has 323 or 324 cells.",
            "What holds it. Each segment has one latch of the kind `seg-latch-clear`: a source of ones, a confluent cell as a valve, and one cell, the gate, that is there or not. RST clears without looking at the segment's state, so it may come at any time and any number of times.",
            "Equal paths. The meanders between the segments are delay lines. They bring every input to its gate in 189 generations and RST to every gate in 188, and the feeds are equally long too, so that all segments light in the same generation.",
            f"The load. RST is one generation shorter than the inputs. RST and a word sent in one generation reach the gates one after the other: the gates are cleared, and in the next generation the word's ones build theirs. The word is parallel, one segment a wire and all bits in one generation, and its bits have no weights: from west to east the seven wires at x = {", ".join(str(x) for x, _ in ins[:7])}, y = 715, are G, F, E, D, C, B, A, and x = {ins[7][0]} is RST. The sheet's own state is such a load, with all eight inputs at 1, and shows the digit 8.",
        ] + extra_operation,
        behaviour="""state per segment X in A..G: P_X (gate present), all histories 0 at rest;
    H_X (the source ring), 1 in its history: full
every generation t, for each segment X:
    if   X(t-189):   P_X(t) = NOT P_X(t-1)      // has priority over RST
    elif RST(t-188): P_X(t) = 0
    else:            P_X(t) = P_X(t-1)
    H_X(t) = H_X(t-5) OR X(t-190)               // always 1 while the ring is full
    Y_X(t) = P_X(t-2) AND H_X(t-2)              // segment X lit
segments = (P_A, P_B, P_C, P_D, P_E, P_F, P_G)""",
        limits=["The source rings must be full. After the digit was quiesced, five pulses in consecutive generations on all seven inputs fill them and show an 8.",
                "Without RST an input toggles: a pulse to a lit segment turns it off.",
                "A load clears first: a segment that is lit in the old and in the new word is dark for one generation, and this dark front runs through the segment.",
                "Loads can follow each other every 2 generations, but the picture needs 262 generations from a load to settle, and a front needs about 72 to cross a segment."],
        experiments=[
            Experiment("the sheet's own state", expect=expect_b(own, 320), run=320, quiesce=False, note="All eight inputs at generation 0: the digit 8."),
            E("each input by itself, then RST", stag, 540, note="A pulse on G, F, E, D, C, B, A, 20 generations apart, RST at 300."),
            E("1, then the word for 2 without RST", swap, 390, note="B and C at 0; A, B, D, E, G at 150: the segments become A, C, D, E, G."),
            E("load 1, then 2", load, 340, show=True, note="RST and B, C at 0; RST and A, B, D, E, G at 100."),
            E("all 128 pictures", all128, 480, note="A load every 2 generations: every subset of the segments once."),
            E("a load every generation fails", each, 240, note="A = 1 twice in a row with RST: the second pulse toggles the gate off."),
            Experiment("source rings emptied, five pulses", drive={k: span(0, 5) for k in SEG}, expect={"Y" + k: [193] + span(195, 230) for k in SEG}, run=230,
                       note="Every signal taken out, the rings' too: five pulses in consecutive generations on every input fill the rings and light all segments."),
            E("random pulses", rnd, 440, note="220 generations of random pulses on all eight inputs against the model of the behaviour field."),
        ],
        notes=notes)


def ips():
    held = "The settling times of the whole segments, the cell counts and the pictures of the digits 0 to 9 are held by `extra_checks()`."
    return [
        latch_a(), latch_b(), digit_a(),
        digit_bc("seven-segment-b", "Seven-segment digit, compact, equal delays", (102, 599, 160, 715), 0,
                 "A digit of seven latched segments with its wiring inside. All paths are equally long: RST and a seven-bit parallel word sent in one generation load the digit at once.",
                 [], [held], "The box is captioned “7-segment”; this digit and its inputs have no captions."),
        digit_bc("seven-segment-c", "Seven-segment digit, compact, filled", (189, 596, 248, 715), SHIFT,
                 "The compact digit with every free cell filled with a quiescent transmission cell. Same circuit, same ports 88 cells further east, same timing.",
                 ["The filling. Every cell of the compact digit is here, 88 cells further east. The cells that are ground there are quiescent ordinary transmission cells of all four directions here, except around the confluent and special cells and the gates, where ground is left so that nothing joins or blocks them. No signal of the circuit points into the filling, and it stays quiescent."],
                 [held, "The directions of the filling show no order; what it is for is not evident from the cells (open question)."],
                 "The box is captioned “7-segment”; this digit and its inputs have no captions.",
                 [Remark("The filling is not circuitry: every experiment gives the same generations at the ports as on the unfilled digit.")]),
    ]


# ---------------------------------------------------------------- what the ports do not show


def _excited(a):
    return ((a >= 13) & (a <= 16)) | ((a >= 21) & (a <= 24)) | ((a >= 26) & (a <= 31))


def _film(region, ins, drive, run, every=1):
    """The region's states every `every`-th generation from 0, the inputs quiesced first."""
    x0, y0, x1, y1 = region
    w, h = x1 - x0 + 1, y1 - y0 + 1
    fd, path = tempfile.mkstemp(suffix=".raw")
    os.close(fd)
    os.remove(path)
    try:
        lines = [f"load {S.q(S.SHEET)} {x0} {y0} {w} {h}"]
        lines += [f"set {x} {y} 10" for x, y in ins]
        lines += [f"at {t} {ins[k][0]} {ins[k][1]} 14" for k, ts in drive.items() for t in ts]
        lines += [f'frames {S.q(path)} {x0} {y0} {w} {h} {every}', f"run {run}"]
        return S.probe("\n".join(lines) + "\n", {path: (w, h)})[2][path]
    finally:
        if os.path.exists(path):
            os.remove(path)


def _eq(what, got, want):
    if got != want:
        raise AssertionError(f"display / {what}: {got}, expected {want}")


def extra_checks():
    g = sheet()
    # the third digit holds the second one, and only quiescent ordinary cells or ground besides
    b, c = g[599:716, 102:161], g[599:716, 102 + SHIFT:161 + SHIFT]
    _eq("c holds b", bool((b[b != 0] == c[b != 0]).all()), True)
    _eq("c's filling", bool(np.isin(c[b == 0], [0, 9, 10, 11, 12]).all()), True)

    # the valve of `seg-latch-clear` (segments F and A of the second digit): at rest while the gate is
    # ground, in the crossing state while it stands; the special cell the gate points at is never excited
    f = _film((102, 599, 160, 715), IN_B, {1: [0], 6: [0], 7: [300]}, 520)
    for what, (x, y), crossing in [("F", (116, 624), 30), ("A", (140, 610), 29)]:
        v = f[:, y - 599, x - 102]
        _eq(f"valve {what}", (set(v[:190].tolist()), set(v[190:489].tolist()), set(v[489:].tolist())), ({25}, {crossing}, {25}))
    _eq("the special cell (117, 623)", set(f[:, 623 - 599, 117 - 102].tolist()), {20})

    for name, region, ins, gates, sets, rsts, lit, dark, cells, boxes in [
            ("a", (13, 613, 82, 688), IN_A, GATE_A, SET_A, RST_A, LIT_A, DARK_A, CELLS_A, BOX_A),
            ("b", (102, 599, 160, 715), IN_B, GATE_B, [189] * 7, [188] * 7, [261] * 7, [262] * 7, CELLS_B, BOX_B),
            ("c", (189, 596, 248, 715), east(IN_B), east(GATE_B), [189] * 7, [188] * 7, [261] * 7, [262] * 7, CELLS_B, [(a + SHIFT, b, c + SHIFT, d) for a, b, c, d in BOX_B])]:
        x0, y0, x1, y1 = region
        rest = np.array([[quiet(int(s)) if (x + x0, y + y0) in ins else int(s) for x, s in enumerate(row)] for y, row in enumerate(g[y0:y1 + 1, x0:x1 + 1])], np.uint8)
        dim = _excited(rest)
        body = []
        # one segment at a time: its gate's states, its cells, when all are lit and all dark again
        for k in range(7):
            f = _film(region, ins, {k: [0], 7: [300]}, 640)
            gx, gy = gates[k][0] - x0, gates[k][1] - y0
            gate = f[:, gy, gx]
            _eq(f"{name} {SEG[k]} gate built", (int(gate[sets[k] - 1]), 9 <= int(gate[sets[k]]) <= 12), (0, True))
            _eq(f"{name} {SEG[k]} gate removed", (int(gate[299 + rsts[k]]) != 0, int(gate[300 + rsts[k]])), (True, 0))
            on = _excited(f[299]) & ~dim
            body.append(on)
            _eq(f"{name} {SEG[k]} cells", int(on.sum()), cells[k])
            ys, xs = np.nonzero(on)
            _eq(f"{name} {SEG[k]} rectangle", tuple(int(v) for v in (xs.min() + x0, ys.min() + y0, xs.max() + x0, ys.max() + y0)), boxes[k])
            full = _excited(f)[:, on].all(1)
            none = ~_excited(f)[:, on].any(1)
            _eq(f"{name} {SEG[k]} lit from", int(np.argmax(full)), lit[k])
            _eq(f"{name} {SEG[k]} stays lit", bool(full[lit[k]:300].all()), True)
            _eq(f"{name} {SEG[k]} dark from", 300 + int(np.argmax(none[300:])) - 300, dark[k])
            _eq(f"{name} {SEG[k]} rests again", bool((f[-1] == rest).all()), True)
        _eq(f"{name}: segments share no cell", int(np.sum(body, axis=0).max()), 1)
        # the digits 0..9, one after the other: exactly the cells of their segments are lit
        lead, period = (9, 400) if name == "a" else (0, 400)
        drive = {k: [i * period + lead for i, s in enumerate(DIGITS) if SEG[k] in s] for k in range(7)}
        drive[7] = [i * period for i in range(10)]
        f = _film(region, ins, drive, 10 * period, period - 1)      # frame i + 1 is within digit i
        for i, s in enumerate(DIGITS):
            want = dim.copy()
            for k in range(7):
                if SEG[k] in s:
                    want |= body[k]
            _eq(f"{name}: picture of {i}", bool((_excited(f[i + 1]) == want).all()), True)


if __name__ == "__main__":
    extra_checks()
    print("ok    display: extra_checks")
