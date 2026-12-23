"""Demultiplexers, the AND gate with pass-through, the T flip-flops, the edge detector,
the half adder and the start-bit separators: gates that are cells written and erased by special
transmission cells, wire crossings, and what is made of them.

The `*_model` functions are the `behaviour` fields as Python: the experiments compare GHL's
output with them on random streams."""
import random

from ip import IP, Port, Experiment, Pitfall, Remark, at


def stream(seed, p, t0, t1):
    """Random generations of [t0, t1), each with probability p; fixed by the seed."""
    rng = random.Random(seed)
    return [t for t in range(t0, t1) if rng.random() < p]


# --------------------------------------------------------------------------- demultiplexers

def demux2_model(ctl, data):
    out = {"Y0": [], "Y1": []}
    for d in data:
        out["Y1" if sum(c <= d - 2 for c in ctl) % 2 else "Y0"].append(d + 12)
    return out


def demux4_model(ctl, data):
    """The four gates one by one, valid for every CTL stream."""
    ctl = sorted(ctl)
    pair = {0: ctl[1::2], 1: ctl[0::2]}          # the pulses that switch the pair of branch 0, 1
    out = {f"Y{i}": [] for i in range(4)}
    for d in data:
        a = sum(c <= d - 1 for c in ctl) % 2
        if sum(c <= d - 1 for c in pair[a]) % 2 == 0:
            out["Y3" if a else "Y0"].append(d + 34)
        if sum(c <= d + 1 for c in pair[a]) % 2 == 1:
            out["Y1" if a else "Y2"].append(d + 34)
    return out


def demux2():
    def ex(name, ctl, data, run, **k):
        return Experiment(name, drive={"CTL": ctl, "DATA": data}, expect=demux2_model(ctl, data), run=run, **k)
    ones = list(range(10, 50))
    return IP(
        id="demux-1-2", name="Demultiplexer 1:2, select stepped by pulses", group="Demultiplexers", region=(236, 31, 249, 38), core=(238, 32, 244, 37),
        summary="Sends the stream DATA to one of two outputs. The select is a bit held in the circuit, and every pulse on CTL inverts it.",
        ports=[
            Port("CTL", "in", (238, 33), "select step: every 1 switches to the other output"),
            Port("DATA", "in", (238, 35), "the stream to be switched"),
            Port("Y0", "out", (245, 34), "upper output, selected on the sheet"),
            Port("Y1", "out", (245, 36), "lower output"),
            Port("G0", "tap", (242, 34), "special transmission cell that writes and erases the gate cell (243, 34)"),
            Port("G1", "tap", (242, 36), "special transmission cell that writes and erases the gate cell (243, 36)")],
        function="Y0(t + 12) = DATA(t) AND NOT s(t), Y1(t + 12) = DATA(t) AND s(t); s(t) = parity of the CTL pulses at generations up to t − 2",
        truth=[["s", "DATA", "Y0", "Y1"], ["0", "0", "0", "0"], ["0", "1", "1", "0"], ["1", "0", "0", "0"], ["1", "1", "0", "1"]],
        timing=[("latency DATA → Y0, Y1", "12 generations", "both outputs"),
                ("CTL before DATA", "2 generations", "a CTL pulse at t switches DATA from t + 2 on; DATA at t + 1 still takes the old output"),
                ("bit period of DATA", "1 generation", "no bit is lost or doubled while the output is switched"),
                ("shortest distance of CTL pulses", "1 generation", "every excited generation of CTL is a pulse of its own")],
        operation=[
            "Two gates, each a confluent cell with one gate cell. DATA is split by the confluent cell (239, 35): the upper copy reaches the confluent cell (244, 34) from the north, the lower one the confluent cell (244, 36) from the south. West of each lies the place of a gate cell, (243, 34) and (243, 36). While the place is ground the confluent cell has one input and passes the data. While an east-pointing transmission cell stands there, never excited, the confluent cell has a second input that is always 0, and nothing passes.",
            "The gate cells are the state. On the sheet (243, 34) is ground and (243, 36) is present: Y0 is selected. Exactly one of the two is present at any time.",
            "A CTL pulse goes around (238, 32)–(240, 32), crosses the upper data wire in the confluent cell (240, 33) and excites, through the confluent cell (242, 35), the special transmission cells (242, 34) and (242, 36), both pointing east. An excited special transmission cell that points at ground writes an ordinary transmission cell of its own direction there; one that points at an ordinary transmission cell erases it to ground. One pulse therefore writes one gate cell and erases the other in the same generation.",
            "The confluent cell (240, 33) is a wire crossing: it has an input on the west and one on the north, and transmission cells pointing away on the east and south. A signal goes straight on and does not turn, two at once pass without influence, and the crossing costs one generation like a wire cell."],
        behaviour="""state: s : bit                       // 0: Y0 selected (as on the sheet), 1: Y1 selected
       data_d[1..11], ctl_d[1]       // delay lines, 0 at the start
every generation t:
    s_now   = parity of CTL over generations <= t - 2       // s_now(t) = s_now(t-1) XOR CTL(t-2)
    Y0(t + 12) = DATA(t) AND NOT s_now
    Y1(t + 12) = DATA(t) AND s_now
start: s = 0; signals before generation 0 are 0. No start-up transient.""",
        limits=["There is no reset: the output that is selected is known only from the number of CTL pulses since the pattern was loaded.",
                "The signal on CTL must be 0 at rest. A level of 1 switches every generation."],
        sheet="Box “SIGNAL ROUTER”, captioned “1-2”; inputs “CTL” and “DATA”. The outputs have no captions.",
        findings=[Remark("CTL is not a select level: its value does not name an output. Every 1 on it switches to the other output, so CTL held at 1 deals the bits of DATA out to the two outputs in turn.")],
        experiments=[
            ex("one switch", [30], ones, 70, show=True, also=["G0", "G1"], note="DATA is 1 at generations 10 to 49, one CTL pulse at 30: the bit of generation 31 is the last on Y0, the bit of 32 the first on Y1."),
            ex("no CTL pulse", [], stream(1, .5, 5, 60), 80, note="Every bit goes to Y0."),
            ex("CTL alone", [10, 20, 21], [], 50, note="A CTL pulse never reaches an output."),
            ex("random streams", stream(2, .1, 10, 180), stream(3, .6, 10, 180), 200),
            ex("CTL half the generations", stream(4, .5, 10, 180), stream(5, .6, 10, 180), 200),
            ex("CTL every generation", list(range(10, 180)), stream(6, .7, 10, 180), 200, note="The outputs take alternate bits."),
        ])


def demux4():
    cells = {"Y0": (298, 29), "Y1": (298, 31), "Y2": (298, 33), "Y3": (298, 35)}

    def ex(name, ctl, data, run, **k):
        return Experiment(name, drive={"CTL": ctl, "DATA": data}, expect=demux4_model(ctl, data), run=run, **k)
    every2 = list(range(10, 200, 2))
    e2data = stream(12, .7, 5, 200)
    # with pulses two or more apart the model is the plain modulo-4 counter: asserted here
    for ctl in ([60, 120, 180, 240], every2):
        for d in range(5, 200):
            n = sum(c <= d - 1 for c in ctl) % 4
            assert demux4_model(ctl, [d])[f"Y{n}"] == [d + 34] and sum(map(len, demux4_model(ctl, [d]).values())) == 1
    return IP(
        id="demux-1-4", name="Demultiplexer 1:4, select stepped by pulses", group="Demultiplexers", region=(279, 25, 302, 39), core=(283, 26, 297, 38),
        summary="Sends the stream DATA to one of four outputs. The select is a counter modulo 4 held in the circuit, and every pulse on CTL steps it: Y0, Y1, Y2, Y3 and round.",
        ports=[Port("CTL", "in", (282, 32), "select step: every pulse moves on to the next output"),
               Port("DATA", "in", (282, 34), "the stream to be switched")]
        + [Port(k, "out", c, f"output {k[1]}, counted from the top" + (", selected on the sheet" if k == "Y0" else "")) for k, c in cells.items()],
        function="Yk(t + 34) = DATA(t) AND (n(t) = k), k = 0..3; n(t) = number of CTL pulses at generations up to t − 1, modulo 4 (CTL pulses at least 2 generations apart)",
        truth=[["n", "Y0", "Y1", "Y2", "Y3"], ["0", "DATA", "0", "0", "0"], ["1", "0", "DATA", "0", "0"], ["2", "0", "0", "DATA", "0"], ["3", "0", "0", "0", "DATA"]],
        timing=[("latency DATA → Y0..Y3", "34 generations", "the same for all four, taken in column x = 298"),
                ("CTL before DATA", "1 generation", "a CTL pulse at t switches DATA from t + 1 on; DATA at t still takes the old output"),
                ("bit period of DATA", "1 generation", "no bit is lost or doubled while the output is switched"),
                ("shortest distance of CTL pulses", "2 generations", "with pulses in consecutive generations bits are lost or doubled")],
        operation=[
            "Eight gates of the kind used in the 1:2 demultiplexer, in two stages: two for DATA and two for the CTL pulse itself in the first, four for DATA in the second. A gate is a confluent cell in the data path beside a place that holds either ground (open) or a transmission cell pointing at the confluent cell and never excited (closed). A pulse in the special transmission cell that points at the place writes the gate cell if it is absent and erases it if it is present.",
            "First stage. DATA is split by the confluent cell (285, 34) and reaches the confluent cells (287, 27), gate cell (287, 28), and (287, 37), gate cell (287, 36). Every CTL pulse switches both gate cells, so that DATA goes into the upper and the lower branch alternately. On the sheet the upper one is open.",
            "The same CTL pulse also switches the gate cells (289, 30) and (289, 34) of a 1:2 demultiplexer for the pulse itself. Its own copy arrives at the confluent cells (290, 30) and (290, 34) after they were switched, so it goes on into the branch that DATA is being sent to.",
            "Second stage. The pulse that goes into the upper branch switches the gate cells (293, 27) and (295, 30), one that goes into the lower branch the gate cells (295, 34) and (293, 37). In each branch one of the two is open. The data of a branch reach both confluent cells of the branch, and leave through the open one.",
            "A pulse therefore toggles the first stage and the pair of the branch that becomes active; the pair of the branch left behind stays. The sequence is upper outer (Y0), lower inner (Y1), upper inner (Y2), lower outer (Y3), and again Y0: a counter modulo 4 in the gate cells. The two inner paths exchange their rows in the crossing (297, 31).",
            "The second stage's inner gate cells (295, 30) and (295, 34) are switched one generation before the outer ones (293, 27) and (293, 37), while the data pass them one generation later. That difference of two generations is harmless while the branch being switched is not in use, and is what fails when CTL pulses follow each other in consecutive generations."],
        behaviour="""normal use (CTL pulses at least 2 generations apart):
state: n : 0..3                      // 0 on the sheet
every generation t:
    n_now = (number of CTL pulses at generations <= t - 1) mod 4
    Yk(t + 34) = DATA(t) AND (n_now == k)       for k = 0..3
start: n = 0; signals before generation 0 are 0. No start-up transient.

exact for every CTL stream:
state: a : bit = 0                   // branch: 0 upper, 1 lower
       p[0], p[1] : bit = 0          // second-stage pair of the upper, of the lower branch
on a CTL pulse at generation c:   a = NOT a;  then p[a] = NOT p[a]      (one update a pulse, in order)
write a@g, p@g for the values after all pulses at generations <= g. For DATA(t) = 1:
    b = a@(t-1)
    if NOT p[b]@(t-1):  output (b == 0 ? Y0 : Y3) is 1 at t + 34
    if     p[b]@(t+1):  output (b == 0 ? Y2 : Y1) is 1 at t + 34
(both or neither may hold when pulses follow each other in consecutive generations)""",
        limits=["CTL pulses in consecutive generations: bits of DATA appear on two outputs or on none. The behaviour is still determined; see the exact model.",
                "There is no reset: the selected output is known only from the number of CTL pulses since the pattern was loaded."],
        sheet="Box “SIGNAL ROUTER”, captioned “1-4”; inputs “CTL” and “DATA”. The outputs have no captions.",
        findings=[Remark("CTL carries no output number, neither as a level nor as a serial word: only the count of its pulses selects."),
                  Pitfall("Two CTL pulses in consecutive generations are one generation too close: a bit of DATA sent then comes out on two outputs, and in a longer run of pulses bits come out on none. The 1:2 demultiplexer has no such limit.")],
        experiments=[
            ex("one round", [30, 50, 70, 90], list(range(10, 110)), 150, show=True, note="DATA is 1 at generations 10 to 109; CTL pulses at 30, 50, 70 and 90 lead it through Y1, Y2, Y3 and back to Y0."),
            ex("CTL alone", [10, 30, 50, 70], [], 120, note="A CTL pulse never reaches an output."),
            ex("random streams", [c for c in stream(10, .1, 10, 200) if c % 2 == 0], stream(11, .6, 5, 200), 250),
            ex("CTL every second generation", every2, e2data, 250, note="The shortest distance at which every bit goes to exactly one output, the one the count says."),
            ex("two consecutive CTL pulses", [30, 31], list(range(20, 45)), 90, note="One generation too close: the bit of generation 30 comes out twice, on Y0 and on Y2."),
            ex("CTL every generation", list(range(10, 200)), stream(13, .7, 5, 200), 250, note="Beyond the limit, against the exact model."),
        ])


# --------------------------------------------------------------------------- AND gate with pass-through

def and_tap():
    ends = [(330, 27, 25), (326, 23, 25)]

    def ex(name, a, b, run, **k):
        return Experiment(name, drive={"A": a, "B": b}, expect={"AB": [t + 8 for t in a if t + 1 in b], "Aout": [t + 10 for t in a]}, run=run, sets=ends, **k)
    A, B = "0011010111", "0101001101"
    return IP(
        id="and-tap", name="AND gate with pass-through", group="AND gate with pass-through", region=(322, 23, 330, 31), core=(323, 24, 329, 30),
        summary="Passes the stream A on to the east and sends A AND b out to the north: a tap for a row of partial products.",
        ports=[Port("A", "in", (323, 27), "from the west"), Port("B", "in", (326, 30), "from the south"),
               Port("Aout", "out", (328, 27), "A, to the east"), Port("AB", "out", (326, 24), "A AND b, to the north")],
        function="Aout(t + 10) = A(t);  AB(t + 8) = A(t) AND b(t + 1)",
        truth=[["A", "b", "Aout", "AB"], ["0", "0", "0", "0"], ["0", "1", "0", "0"], ["1", "0", "1", "0"], ["1", "1", "1", "1"]],
        timing=[("latency A → Aout", "10 generations", "5 cells apart"), ("latency A → AB", "8 generations", ""), ("latency b → AB", "7 generations", "b must arrive one generation after the bit of A it belongs to"),
                ("bit period", "1 generation", "consecutive generations are independent bits"), ("outputs at rest", "0", "")],
        operation=[
            "The confluent cell (324, 27) copies A into three paths: north around (324, 26)–(325, 25), east through (325, 27), south around (324, 28)–(325, 29).",
            "The confluent cells (326, 25) and (326, 29) are wire crossings: each has an input on the west and one on the south and transmission cells pointing away on the east and north. A signal goes straight on, at the cost of one wire cell, and two that meet do not influence each other.",
            "b goes north through the crossing (326, 29) into (326, 28) and there points at the confluent cell (326, 27), whose other input is the middle copy of A from (325, 27). East of that cell is ground, so it is no crossing but the AND of the two. The product goes north through the crossing (326, 25) to AB.",
            "The upper copy of A crosses (326, 25) to the east and comes down (328, 25), (328, 26); the lower copy crosses (326, 29) and comes up (328, 29), (328, 28). The two are equally long and meet in (328, 27) as an OR: Aout is A, whatever b is. b itself goes nowhere else."],
        behaviour="""no state beyond delay lines
every generation t:
    Aout(t) = A(t - 10)
    AB(t)   = A(t - 8) AND b(t - 7)
start: signals before generation 0 are 0. No start-up transient.""",
        limits=["Both outputs must be continued by a wire or ended by a confluent cell. On the sheet (329, 27) and (326, 24) point at ground, and a signal there builds cells: the last cell stays excited for 5 generations, and a single signal appends one cell to the wire. The experiments put confluent cells at (330, 27) and (326, 23).",
                "b in the same generation as A meets the previous bit of A."],
        sheet="Box “AND-PASS”; “A” on the west and on the east side, “b” on the south, “A×b” on the north. The sign × stands for AND.",
        findings=[Pitfall("A and b in the same generation do not meet: b must arrive one generation after the bit of A it belongs to. Otherwise it is combined with the bit of A before."),
                  Pitfall("Do not leave an output open, as it is on the sheet: the first pulse that reaches an open end adds a cell to the wire.")],
        experiments=[
            ex("truth table", at("0011", 16), at("0101", 17), 48, note="A = 0011 and, one generation later, b = 0101."),
            ex("streams", at(A, 16), at(B, 17), 48, show=True, note=f"A = {A} from generation 16, b = {B} from generation 17."),
            ex("b alone", [], stream(20, .5, 5, 60), 80, note="b reaches neither output."),
            ex("random streams", stream(21, .5, 5, 180), stream(22, .5, 5, 180), 200),
            ex("b in the same generation", [16], [16], 40, note="A single bit of A and a single bit of b in the same generation: AB stays 0."),
            Experiment("open output", drive={"A": [10, 30]}, expect={"Aout": [20, 40], (329, 27): [21, 22, 23, 24, 25, 41], (330, 27): [42, 43, 44, 45, 46]}, run=60, note="The cells as on the sheet, two signals 20 generations apart: the first appends the wire cell (330, 27), the second runs on into it."),
        ])


# --------------------------------------------------------------------------- T flip-flops

def t_flip_flop():
    def want(p, run):
        return [t for t in range(run) if sum(c <= t - 8 for c in p) % 2]

    def ex(name, p, run, **k):
        return Experiment(name, drive={"T": p}, expect={"Q": want(p, run)}, run=run, **k)
    return IP(
        id="t-flip-flop", name="T flip-flop", group="T flip-flops", region=(367, 18, 378, 22), core=(371, 19, 373, 21),
        summary="Every pulse on T inverts the output, which is a level: a 1 in every generation while it is on.",
        ports=[Port("T", "in", (370, 20), "the toggle input"),
               Port("Q", "out", (374, 20), "1 every generation while on"),
               Port("W", "tap", (372, 21), "special transmission cell that writes and erases the state cell (372, 20)")],
        function="Q(t) = parity of the pulses on T at generations up to t − 8",
        truth=[["Q", "T", "next Q"], ["0", "0", "0"], ["0", "1", "1"], ["1", "0", "1"], ["1", "1", "0"]],
        timing=[("latency T → Q", "8 generations", "for on and for off"), ("shortest distance of pulses", "1 generation", "every excited generation is a pulse of its own; Q is then 1 for one generation"),
                ("shortest output pulse", "1 generation", "")],
        operation=[
            "The state is the cell (372, 20): ground for off, a north-pointing transmission cell for on. A pulse on T goes through the confluent cell (371, 20) and the special transmission cells (371, 21) and (372, 21); the latter points north at the state cell, writes it when it is ground and erases it when it is there.",
            "The confluent cell (373, 20) has two inputs that face each other, (373, 19) from the north and (373, 21) from the south, and neither is ever driven. With transmission cells that do not point at it on both other sides it is Hutton32b's XNOR of two zeros, a source of ones. The east side is the output wire (374, 20); the west side is the state cell. Without the state cell the confluent cell is the AND of two zeros, and silent.",
            "The state cell is excited by the confluent cell while it is on. It points at (372, 19), which points back at it: a stub that swallows the signal."],
        behaviour="""state: q : bit = 0                   // the cell (372, 20)
       delay line of T
every generation t:
    Q(t) = q(t),  q(t) = q(t - 1) XOR T(t - 8)
start: q = 0 (as on the sheet); signals before generation 0 are 0. No start-up transient.""",
        limits=["There is no reset: the state is known only from the number of pulses since the pattern was loaded."],
        sheet="Box “F-F”, the upper circuit; “on” and “off” are drawn as two captions that join in its one input wire. The output has no caption.",
        findings=[Pitfall("There is no separate on and off. Both captions lead to the same wire, and a pulse there switches off if the output is on and on if it is off: an “on” sent twice ends in off."),
                  Remark("T is read in every generation, not at its edges: a T that stays 1 for several generations toggles in each of them.")],
        experiments=[
            ex("on and off", [10, 30], 60, show=True, also=["W"], note="Pulses at generations 10 and 30: Q is 1 at 18 to 37."),
            Experiment("the sheet's demonstration", expect={"Q": [9]}, run=40, quiesce=False, note="Two pulses in consecutive generations: on for one generation."),
            ex("at rest", [], 60),
            ex("two pulses in consecutive generations", [10, 11], 40, note="T is 1 for two generations: Q is 1 for one generation and off again."),
            ex("random pulses", stream(30, .1, 5, 180), 200),
            ex("dense random pulses", stream(31, .6, 5, 180), 200),
            ex("a pulse every generation", list(range(10, 60)), 90, note="Q alternates."),
        ])


def t_reset_model(on, off, run, full=True):
    on, off = set(on), set(off)
    G, g, L = 0, [], []
    for t in range(run):
        L.append(int(t - 3 in on or (L[t - 5] if t >= 5 else full)))
        s, r = t - 7 in on, t - 7 in off
        G = int(s) if not G else int(not (s or r))
        g.append(G)
    return [t for t in range(run) if (g[t - 2] if t >= 2 else 0) and (L[t - 7] if t >= 7 else full)]


def t_flip_flop_reset():
    wires = (368, 32, 370, 34)          # the demonstration's pulses; the loop keeps its ones

    def ex(name, on, off, run, **k):
        return Experiment(name, drive={"T": on, "R": off}, expect={"Q": t_reset_model(on, off, run)}, run=run, quiesce=wires, **k)
    empty = [10]
    return IP(
        id="t-flip-flop-reset", name="T flip-flop with reset", group="T flip-flops", region=(367, 30, 381, 35), core=(371, 31, 376, 34),
        summary="Every pulse on T inverts the output, a pulse on R clears it; while on, the output is a level, a 1 in every generation.",
        ports=[Port("T", "in", (370, 32), "toggle, last cell of the wire"), Port("R", "in", (370, 34), "reset, taken in the same column as T"),
               Port("Q", "out", (376, 32), "1 every generation while on"), Port("LOOP", "tap", (372, 32), "a cell of the loop that supplies the ones"),
               Port("W", "tap", (374, 33), "special transmission cell that writes the state cell (375, 33)")],
        function="A T pulse at t inverts Q from t + 9 on. An R pulse at t makes Q 0 from t + 9 on. T and R in the same generation invert Q.",
        truth=[["Q", "T", "R", "next Q"], ["0", "0", "0", "0"], ["0", "1", "0", "1"], ["0", "0", "1", "0"], ["0", "1", "1", "1"], ["1", "0", "0", "1"], ["1", "0", "1", "0"], ["1", "1", "0", "0"], ["1", "1", "1", "0"]],
        timing=[("latency T → Q", "9 generations", ""), ("latency R → Q", "9 generations", "R taken at (370, 34); 5 generations from the wire's last cell (374, 34)"),
                ("shortest distance between pulses, T or R", "1 generation", "Q can be 1, or 0, for a single generation"), ("loop", "5 generations round", "5 bits, all 1 on the sheet")],
        operation=[
            "The ones come from a loop, (372, 32) – (372, 31) – confluent (373, 31) – (373, 32) and back, which a signal goes round in 5 generations. On the sheet all its 5 places are filled, so the branch (374, 31), (374, 32) offers a one every generation to the confluent cell (375, 32).",
            "That cell has a second input from the north, (375, 31), which is never driven. The state is the cell (375, 33) south of it. While it is ground, (375, 32) is the AND of the loop and 0: silent. While an east-pointing transmission cell stands there, the confluent cell has inputs on the west and north and transmission cells pointing away on the east and south: a wire crossing, and the loop's ones go straight on to (376, 32).",
            "T goes through the confluent cell (371, 32) into the special transmission cells (371, 33)–(374, 33), the last of which writes the state cell. It writes only on ground; if the state cell is already there it erases it. The same pulse also goes into the loop through (372, 32) and adds a one there, which changes nothing while the loop is full.",
            "R ends in the confluent cell (375, 34) below the state cell and excites it. The state cell points at the special transmission cell (376, 33), and an ordinary transmission cell that is excited while it points at a special one turns to ground. If the state cell is not there, R does nothing."],
        behaviour="""state: g : bit = 0                   // the cell (375, 33)
       loop : 5 bits, all 1 on the sheet
       delay lines of T and R
every generation t:
    L(t) = T(t - 3) OR L(t - 5)             // the cell (372, 32); L = 1 always when the loop is full
    if g(t-1) == 0:  g(t) = T(t - 7)
    else:            g(t) = NOT (T(t - 7) OR R(t - 7))
    Q(t) = g(t - 2) AND L(t - 7)
start: g = 0, L(t) = 1 for t < 0; T and R before generation 0 are 0. No start-up transient.
With the loop full this is q(t + 1) = T(t) ? NOT q(t) : q(t) AND NOT R(t), and Q(t + 9) = q(t + 1).""",
        limits=["R does not win over T: both in the same generation invert the output, so a reset is certain only in a generation without T.",
                "The loop's ones are part of the circuit. With the loop empty the first T pulse puts in a single one, and Q is 1 in every fifth generation only."],
        sheet="Box “F-F”, the lower circuit; inputs “on” and “off”. The output has no caption.",
        findings=[Pitfall("The input captioned “on” does not switch on, it toggles: a second pulse there while the output is on switches it off. Pulses at generations 10 and 30 give an output that is on from 19 to 38 only."),
                  Pitfall("R does not override T: both in the same generation switch the output on if it was off."),
                  Pitfall("The ones at the output are stored in a loop, not made. A pattern loaded with the loop empty gives Q only once in 5 generations after the first T.")],
        experiments=[
            ex("toggle and reset", [10], [30], 60, show=True, also=["W"], note="T at generation 10, R at 30: Q is 1 at 19 to 38."),
            Experiment("the sheet's demonstration", expect={"Q": [10]}, run=40, quiesce=False, note="The two pulses drawn on the sheet, R one generation after T."),
            ex("on for one generation", [10], [11], 40),
            ex("off for one generation", [10, 31], [30], 60),
            ex("R while off", [30], [10], 60, note="R does nothing; the T pulse after it works as usual."),
            ex("T while on", [10, 30], [], 60, note="The second T pulse switches off: Q is 1 at 19 to 38."),
            ex("T with R, while off", [10], [10], 40), ex("T with R, while on", [10, 30], [30], 60),
            ex("random pulses", stream(40, .1, 5, 180), stream(41, .1, 5, 180), 200),
            ex("dense random pulses", stream(42, .5, 5, 180), stream(43, .5, 5, 180), 200),
            Experiment("empty loop", drive={"T": empty}, expect={"LOOP": list(range(13, 60, 5)), "Q": t_reset_model(empty, [], 60, full=False)}, run=60, note="The loop's ones taken out: T puts one in, and Q is 1 at 20, 25, 30 and so on."),
            Experiment("empty loop, random pulses", drive={"T": stream(44, .15, 5, 180), "R": stream(45, .15, 5, 180)},
                       expect={"Q": t_reset_model(stream(44, .15, 5, 180), stream(45, .15, 5, 180), 200, full=False)}, run=200),
        ])


# --------------------------------------------------------------------------- edge detector

def edge_detector():
    def ex(name, x, run, **k):
        return Experiment(name, drive={"X": x}, expect={"POSEDGE": [t + 17 for t in x if t - 1 not in x], "NEGEDGE": [t + 17 for t in x if t + 1 not in x]}, run=run, **k)
    return IP(
        id="edge-detector", name="Edge detector", group="Edge detector", region=(163, 61, 185, 69), core=(171, 62, 177, 68),
        summary="A pulse on POSEDGE for the first one of every run of ones on the input, a pulse on NEGEDGE for the last one.",
        ports=[Port("X", "in", (170, 65), "last cell of the input wire"), Port("POSEDGE", "out", (177, 64), "upper output"), Port("NEGEDGE", "out", (177, 66), "lower output")],
        function="POSEDGE(t + 17) = X(t) AND NOT X(t − 1);  NEGEDGE(t + 17) = X(t) AND NOT X(t + 1)",
        truth=[["X(t − 1)", "X(t)", "X(t + 1)", "POSEDGE(t + 17)", "NEGEDGE(t + 17)"]] + [[a, b, c, str(int(b == "1" and a == "0")), str(int(b == "1" and c == "0"))] for a in "01" for b in "01" for c in "01"],
        timing=[("latency X → POSEDGE", "17 generations", "from the first one of a run"),
                ("latency X → NEGEDGE", "17 generations", "from the last one of a run; 16 from the first zero after it"),
                ("bit period", "1 generation", "X is read every generation"),
                ("shortest run", "1 generation", "both outputs fire in the same generation"), ("shortest gap", "1 generation", "")],
        operation=[
            "Each half is a copy of X combined with the inverse of a copy that is one generation earlier or later. The confluent cell (171, 65) sends X into both halves.",
            "Upper half. The confluent cell (172, 64) splits X again. The straight copy goes (172, 63), (172, 62), (173, 62) to the confluent cell (174, 62). The other goes through (173, 64) into the confluent cell (174, 64), which has the undriven cell (175, 64) facing it: Hutton32b's XNOR with 0, a NOT. Its result (174, 63) reaches (174, 62) from the south one generation later than the straight copy, so (174, 62) is X(t) AND NOT X(t − 1).",
            "Lower half. The confluent cell (173, 66) splits X. One copy goes (174, 66) into the confluent cell (175, 66), a NOT with the undriven cell (176, 66), and on through (175, 67). The other goes the long way (173, 67), (172, 67), (172, 68)–(174, 68). At the confluent cell (175, 68) the long copy is one generation behind the inverse: X(t) AND NOT X(t + 1).",
            "The wires behind, (175, 62)–(177, 63) and (176, 68)–(177, 67), make both outputs leave in the same column 17 generations after the bit they mark. The second outputs of the two NOTs end in the stub (174, 65)–(175, 65)."],
        behaviour="""no state beyond delay lines
every generation t:
    POSEDGE(t) = X(t - 17) AND NOT X(t - 18)
    NEGEDGE(t) = X(t - 17) AND NOT X(t - 16)
start: X before generation 0 is 0. The outputs are 0 from rest: no start-up transient.""",
        limits=["None at the ports: every stream of bits is accepted, also from the first generation after all signals were taken out."],
        sheet="Box “EDGE TRIGGER”; outputs “POSEDGE” and “NEGEDGE”. The input has no caption.",
        findings=[Remark("The two outputs do not have the same delay from the edge: POSEDGE fires 17 generations after the first 1, NEGEDGE 16 generations after the first 0, because it marks the last 1. For a pulse of one generation both fire in the same generation.")],
        experiments=[
            ex("runs of ones", at("0111100101100011101", 10), 60, show=True, note="X = 0111100101100011101 from generation 10."),
            Experiment("the sheet's demonstration", expect={"POSEDGE": [18, 20], "NEGEDGE": [18, 23]}, run=48, quiesce=False, note="The signal drawn on the sheet, in time order 1 0 1 1 1 1: a run of one and a run of four, one generation apart."),
            ex("random stream", stream(50, .5, 5, 180), 200), ex("mostly ones", stream(51, .9, 5, 180), 200),
            ex("start at once", stream(52, .5, 1, 60), 80, note="All signals taken out at generation 0, X from generation 1 on."),
            ex("at rest", [], 60),
        ])


# --------------------------------------------------------------------------- half adder

def half_adder():
    spurious = [10, 11, 12]

    def ex(name, a, b, run, **k):
        s = sorted({t + 16 for t in set(a) ^ set(b)} | set(spurious))
        return Experiment(name, drive={"A": a, "B": b}, expect={"S": s, "C": [t + 16 for t in a if t in b]}, run=run, **k)
    A, B = "0011010111", "0101001101"
    return IP(
        id="half-adder", name="Half adder", group="Half adder", region=(268, 108, 288, 114), core=(274, 109, 282, 113),
        summary="Sum and carry of two bits, a pair a generation. The outputs lie on the same two rows as the inputs, so that half adders can be put one behind the other.",
        ports=[Port("A", "in", (273, 110), "first bit, upper input wire"), Port("B", "in", (273, 112), "second bit, lower input wire"),
               Port("S", "out", (283, 110), "sum"), Port("C", "out", (283, 112), "carry")],
        function="S(t + 16) = A(t) XOR B(t);  C(t + 16) = A(t) AND B(t)",
        truth=[["A", "B", "S", "C"], ["0", "0", "0", "0"], ["0", "1", "1", "0"], ["1", "0", "1", "0"], ["1", "1", "0", "1"]],
        timing=[("latency A, B → S, C", "16 generations", "10 cells apart; the same for both outputs"), ("bit period", "1 generation", "consecutive generations are independent pairs"), ("outputs at rest", "0", "")],
        operation=[
            "XOR. The confluent cells (274, 110) and (274, 112) copy the inputs. One copy of each points at the confluent cell (275, 111), A from the north and B from the south, with transmission cells pointing away on its west and east: XNOR. Its east output (276, 111) enters the confluent cell (277, 111), which faces the undriven cell (278, 111) and inverts. The result leaves north into (277, 110) and runs to (280, 110).",
            "The confluent cell (280, 110) is a wire crossing: the sum passes from west to east, a second copy of A, which came along row 109, from north to south.",
            "AND. That copy of A reaches the confluent cell (281, 112) from the west through (280, 111) and (280, 112). The second copy of B runs along row 113, (278, 112), (279, 112) and enters (281, 112) from the south. North of it is ground, so it is the AND of the two and no crossing.",
            "The single-input confluent cell (282, 110) delays the sum by one generation, so that sum and carry leave together. The cells (274, 111) with (273, 111), and (277, 112) with (276, 112), are stubs that swallow the second outputs of the XNOR and of the NOT."],
        behaviour="""no state beyond delay lines
every generation t:
    S(t) = A(t - 16) XOR B(t - 16)
    C(t) = A(t - 16) AND B(t - 16)
start: A and B before generation 0 are 0. If all signals were taken out at generation 0 (the inverting
cells at rest are not excited), S is in addition 1 at t = 10, 11, 12; as drawn on the sheet it is not.""",
        limits=["From rest the output S carries three spurious ones, at generations 10 to 12: the inverter (277, 111) sees zeros until the XNOR cell's first ones reach it."],
        sheet="Box “HALF-ADDER”; “S” and “C” on the input side as well as on the output side, S above C.",
        findings=[Remark("The captions on the input side are misleading: the inputs are two equal addend bits, not a sum and a carry. Exchanging them changes nothing."),
                  Pitfall("Loaded with its wires empty, the circuit sends three ones at S that no input asked for, at generations 10 to 12. A circuit behind it that counts or toggles has taken three pulses.")],
        experiments=[
            ex("truth table", at("0011", 16), at("0101", 16), 48, note="A = 0011 and B = 0101, a bit a generation. The ones at generations 10 to 12 are the start from rest."),
            Experiment("streams", drive={"A": at(A, 16), "B": at(B, 16)}, expect={"S": [32 + i for i in range(10) if A[i] != B[i]], "C": [32 + i for i in range(10) if A[i] == B[i] == "1"]},
                       window=(20, 60), run=60, show=True, note=f"A = {A}, B = {B}, a bit a generation."),
            ex("random streams", stream(60, .5, 5, 180), stream(61, .5, 5, 180), 200),
            ex("inputs exchanged", stream(61, .5, 5, 180), stream(60, .5, 5, 180), 200, note="The two random streams of the experiment before on each other's wire: the same sum and carry."),
            ex("start from rest", [], [], 60, note="Every signal taken out at generation 0, no input."),
            Experiment("the sheet's demonstration", expect={"S": [18, 19], "C": [20]}, run=48, quiesce=False, note="The two streams drawn on the sheet, 1 0 1 and 0 1 1 in time order: sum 1 1 0, carry 0 0 1, and no spurious ones."),
        ])


# --------------------------------------------------------------------------- start-bit separators

# generations after the start bit at IN: the gate cell is rebuilt (n), the blocking cell is switched
# (e and e + 1), the data pass it (b), D leaves (f), STB leaves (h)
HS = {8: dict(n=18, e=17, b=17, f=21, h=24), 16: dict(n=26, e=18, b=18, f=24, h=25)}


def separator_model(n, data, run, rest=False):
    k, data = HS[n], set(data)
    G, B = 1, 0
    det = {-7, -6, -5} if rest else set()
    head, f = [], []
    for t in range(run):
        if t > 0:
            down, up = t - 10 in det, t - k["n"] in det
            G = int(up) if not G else int(not (down or up))
            B ^= (t - k["e"] in det) or (t - k["e"] - 1 in det)
        if G and t - 7 in data:
            det.add(t - 7)
        if not B and t - k["b"] in data:
            f.append(t - k["b"] + k["f"])
        if t - k["h"] in det:
            head.append(t)
    return {"STB": head, "D": [t for t in f if t < run]}


def frames(n, payloads, t0, period):
    """Frames as generations: the start bit, two guard bits, then the data bits, d0 first."""
    out = []
    for i, p in enumerate(payloads):
        t = t0 + i * period
        out += [t] + [t + 3 + j for j in range(n) if p[j] == "1"]
    return out


def start_bit_separator(n):
    k = HS[n]
    if n == 8:
        region, core, wire = (323, 100, 368, 108), (348, 101, 354, 107), (323, 103, 347, 103)
        ports = [Port("IN", "in", (347, 103), "last cell of the serial line"), Port("STB", "out", (354, 102), "strobe: one pulse a frame, with d0"), Port("D", "out", (354, 104), "the data bits, d0 first; 0 otherwise"),
                 Port("CLOSE", "tap", (350, 103), "first cell behind the detector (351, 103)")]
        demo_t = [2, 13]
    else:
        region, core, wire = (307, 110, 368, 118), (348, 111, 355, 117), (307, 113, 347, 113)
        ports = [Port("IN", "in", (347, 113), "last cell of the serial line"), Port("STB", "out", (354, 112), "strobe: one pulse a frame, with d0"), Port("D", "out", (356, 114), "the data bits, d0 first; 0 otherwise"),
                 Port("CLOSE", "tap", (350, 113), "first cell behind the detector (351, 113)")]
        demo_t = [2, 21]
    per = n + 3
    first = k["n"] - 12         # from rest: the gate is open for good from generation first + 7 on

    def ex(name, data, run, rest=False, **kw):
        return Experiment(name, drive={"IN": data}, expect=separator_model(n, data, run, rest), run=run, quiesce=True if rest else wire, **kw)

    def framed(name, payloads, t0, period, run, **kw):
        """Expected from the frame format itself, not from the model."""
        data = frames(n, payloads, t0, period)
        head = [t0 + i * period + k["h"] for i in range(len(payloads))]
        f = [t0 + i * period + 3 + j + k["f"] for i, p in enumerate(payloads) for j in range(n) if p[j] == "1"]
        assert separator_model(n, data, run) == {"STB": head, "D": f}, name
        return Experiment(name, drive={"IN": data}, expect={"STB": head, "D": f}, run=run, quiesce=wire, **kw)

    later = frames(n, ["1" * n] * 3, 200, 60)

    def dead(name, data, **kw):
        """A stream that closes the gate for good: no strobe for the three well-formed frames of `later`."""
        run = 200 + 3 * 60 + 60
        assert not [t for t in separator_model(n, data, run)["STB"] if t >= 200], name
        return ex(name, data, run, **kw)

    rng = random.Random(70 + n)
    rnd = lambda m: ["".join(rng.choice("01") for _ in range(n)) for _ in range(m)]
    if n == 8:
        sweep = [format(v, "08b") for v in range(256)]
        sweep_note = "All 256 values of the data bits, one frame every 11 generations without a pause."
        shown = ["10110010", "01001101"]
    else:
        sweep = ["0" * 16, "1" * 16] + ["0" * i + "1" + "0" * (15 - i) for i in range(16)] + rnd(110)
        sweep_note = "Data bits all 0, all 1, every single 1, and 110 random words, one frame every 19 generations without a pause."
        shown = ["1011001000011101", "0100110111100010"]
    demo_f = [t + 3 + j + k["f"] for t in demo_t for j in range(n)]
    y = 0 if n == 8 else 10
    gate = "(352, 103)" if n == 8 else "(352, 113)"
    writer = "(352, 104)" if n == 8 else "(352, 112)"
    block = "(353, 106)" if n == 8 else "(354, 116)"
    out_and = "(354, 106)" if n == 8 else "(355, 116)"
    return IP(
        id=f"start-bit-separator-{n}", name=f"Start-bit separator, {n} data bits", group="Start-bit separator", region=region, core=core,
        summary=f"Takes the frames of a serial line apart: the {n} data bits go to D, and the start bit becomes a strobe on STB, delayed so that it marks d0. A frame is a start bit, two guard bits and {n} data bits.",
        ports=ports,
        function=f"For a frame with its start bit at t, d[i] = IN(t + 3 + i) for i = 0 .. {n - 1}: D(t + {k['f'] + 3} + i) = d[i], and STB fires at t + {k['h']}.",
        timing=[("latency start bit → STB", f"{k['h']} generations", ""),
                ("latency d[i] → D", f"{k['f']} generations", f"d0, sent 3 generations after the start bit, leaves {k['f'] + 3} generations after it" + (", with STB" if n == 8 else ": 2 after STB at the ports. The port of STB lies 2 cells before that of D, so STB and d0 are level in one column")),
                ("shortest frame period", f"{per} generations", f"1 start bit, 2 guard bits, {n} data bits: frames may follow each other without a pause"),
                ("longest pause between frames", "unlimited", "the circuit waits for the next start bit"), ("bit period", "1 generation", "")],
        operation=[
            f"Frame format, in time order: the start bit, 1; two guard bits, 0; the {n} data bits, d0 first. The confluent cell (348, {103 + y}) sends the line into two paths, a detector for the start bit above and the data path below.",
            f"Detector. The confluent cell (349, {102 + y}) inverts the line (XNOR with the undriven cell (349, {101 + y})), and the confluent cell (351, {103 + y}) inverts it again, with the undriven cell (351, {104 + y}) facing its input. The second is an XNOR cell only while a transmission cell stands east of it: the gate cell {gate}. With the gate cell gone it is the AND with 0 and stays silent.",
            f"The first 1 that comes through is the start bit. The confluent cell (351, {103 + y}) then excites (350, {103 + y}) and also the gate cell, which points at the special transmission cell {writer} and by that turns to ground. From then on nothing passes, whatever the data bits are.",
            f"The detected pulse goes through (350, {104 + y}) and (350, {105 + y}) and runs on to the output STB. " + ("On its way, in the confluent cell (352, 105), it excites (352, 104), which writes the gate cell again 18 generations after the start bit entered." if n == 8 else "On its way, in the confluent cell (353, 112), it excites (352, 112), which writes the gate cell again 26 generations after the start bit entered.") + f" The gate cell is absent for {k['n'] - 10} generations, exactly as many as there are data bits.",
            f"Data path. The line goes down (348, {105 + y}) to (348, {107 + y}) and east along row {107 + y} to the confluent cell {out_and}. West of that is the place of a blocking cell, {block}, ground at rest. The detected pulse reaches the special transmission cells of row {106 + y} by two ways, one generation apart: the first writes the blocking cell, the second erases it. It exists for one generation, the one in which the start bit itself arrives, and keeps it out of D.",
        ],
        behaviour=f"""state: g : bit = 1                   // gate cell {gate}: 1 = waiting for a start bit
       b : bit = 0                   // blocking cell {block}
       delay lines of IN (up to {k['f']}) and of det (up to {k['h']}), 0 at the start
every generation t (g(t), b(t) first, then det, then the outputs):
    close = det(t - 10);  open = det(t - {k['n']})
    g(t) = g(t-1) ? NOT (close OR open) : open                 (from t = 1 on; g(0) = 1)
    b(t) = b(t-1) XOR (det(t - {k['e']}) OR det(t - {k['e'] + 1}))              (from t = 1 on; b(0) = 0)
    det(t - 7) = IN(t - 7) AND g(t)                            // the bit of t - 7 is taken as a start bit
    STB(t)  = det(t - {k['h']})
    D(t)    = IN(t - {k['f']}) AND NOT b(t - {k['f'] - k['b']})
start: as drawn on the sheet with an empty line: g = 1, b = 0, IN and det 0 before generation 0.
From rest (all signals taken out, the inverters not excited) det(-7) = det(-6) = det(-5) = 1 instead.
This holds for every input stream. For well-formed frames (start bit at c, IN(c+1) = IN(c+2) = 0,
d[i] = IN(c + 3 + i), next start bit not before c + {per}) it reduces to: STB(c + {k['h']}) = 1,
D(c + {k['f'] + 3} + i) = d[i] for i = 0..{n - 1}, both outputs 0 otherwise.""",
        limits=["Both guard bits must be 0.",
                f"The next start bit must not come earlier than {per} generations after the last one. An earlier one is taken as a data bit: it appears on D and not on STB.",
                f"From rest, with all signals taken out, the first frame may start at generation {first}; an earlier start bit is not recognised. As drawn on the sheet, with the detector's inverters excited, a frame may start at once.",
                f"The number of data bits is fixed by the circuit: {n}."],
        sheet=f"Box “HEAD SPLITTER”, the {'upper' if n == 8 else 'lower'} circuit, without captions of its own or of its ports. The line above it has a dot over each start bit and a bar under each group of {n} data bits of the demonstration, two frames whose data bits are all 1; the frame is explained in another box, “CHANNEL PACKET SPECIFICATION”. No bit order is stated here.",
        findings=[Pitfall(f"A 1 in a guard bit stops the circuit for good: it is taken as a second start bit and gives a second strobe, the gate cell is not rebuilt, and no later frame gets a strobe. If it is the first guard bit, D is silent from then on as well; if it is the second, the start bits of later frames appear on D."),
                  Pitfall(f"A start bit {per - 1} generations after the last one, one too early, is passed on as a data bit, and the next 1 of that frame is taken as the start bit in its place. If d0 and d1 of that frame are both 1, the circuit stops for good."),
                  Remark("The strobe marks d0, not the start bit: the line's 3 generations between the two are gone at the output" + ("." if n == 8 else ", counted in one column.")),
                  Pitfall(f"Loaded with its wires empty, the circuit sends three strobes that belong to no frame, at generations {k['h'] - 7} to {k['h'] - 5}.")],
        experiments=[
            framed("two frames", shown, 10, per, 10 + 2 * per + 40, show=True, also=["CLOSE"], note=f"Data bits {shown[0]} and {shown[1]}, written d0 first, without a pause. Neither word reads the same in reverse."),
            Experiment("the sheet's demonstration", expect={"STB": [t + k["h"] for t in demo_t], "D": demo_f}, run=100, quiesce=False, note=f"Two frames whose {n} data bits are all 1."),
            framed("data words", sweep, 10, per, 10 + len(sweep) * per + 40, note=sweep_note),
            framed("frames with pauses", rnd(8), 10, per + 7, 10 + 8 * (per + 7) + 40),
            ex("next frame one generation early", frames(n, ["0" * n] * 2, 10, per - 1), 100, note=f"Data bits all 0, two start bits {per - 1} generations apart: the second appears on D, not on STB."),
            dead("a one in the first guard bit", [10, 11] + later, note=f"A start bit at 10, a 1 in the first guard bit, and from generation {later[0]} on three frames with all data bits 1: two strobes for the damaged frame and none after it. D carries the guard bit's 1 and then nothing more."),
            dead("a one in the second guard bit", [10, 12] + later, note=f"The same with the 1 in the second guard bit: no strobe after the damaged frame, and D passes the start bits of the later frames with their data."),
            dead("next frame one generation early, d0 = d1 = 1", frames(n, ["0" * n, "11" + "0" * (n - 2)], 10, per - 1) + later, note="The second frame's d0 and d1 are taken as two start bits: no strobe for any later frame."),
            ex("any stream, sparse", stream(80 + n, .08, 1, 200), 260, note="Random bits without frame format, against the exact model."),
            ex("any stream, dense", stream(81 + n, .5, 1, 200), 260, note="Random bits without frame format, against the exact model."),
            ex("start from rest", [], 80, rest=True, note="Every signal taken out at generation 0, no input."),
            ex("first frame after a start from rest", frames(n, ["1" * n], first, per), 100, rest=True, note=f"Start bit at generation {first}: accepted."),
            ex("frame too early after a start from rest", frames(n, ["1" * n], first - 1, per), 100, rest=True, note=f"Start bit at generation {first - 1}: not recognised, passed on to D as a data bit."),
        ])


def ips():
    return [demux2(), demux4(), and_tap(), t_flip_flop(), t_flip_flop_reset(), edge_detector(), half_adder(), start_bit_separator(8), start_bit_separator(16)]
