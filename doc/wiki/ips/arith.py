"""Programmable delay line, 8-bit serial adder and binary-to-BCD converter: DYNAMIC DELAY (box x 267..402, y 255..305), 8-BIT ADDER (box x 267..396, y 307..407) and
BIN > BCD (box x 0..173, y 396..569).

The functions `delay_model`, `adder_model` and `dabble` are the pseudo-code of the `behaviour`
fields, written down; the experiments compare GHL with them generation by generation.
`extra_checks()` holds the statements about cells that are no excitation (cells that are erased
and written)."""
import random

import sheet as S
from ip import IP, Port, Experiment, Pitfall, Remark, at


def lsb_first(v, n=8):
    """The bit string of `v` as it is sent: LSB first."""
    return "".join(str(v >> i & 1) for i in range(n))


def word(v, t0, n=8):
    return at(lsb_first(v, n), t0)


# ---------------------------------------------------------------- programmable delay line

def delay_switch(k):
    """Generations from LOAD (T) until bit k of the setting is in force at stage k."""
    return 58 if k == 0 else 59 + 7 * k


def delay_model(data, n, load, run):
    """Q of the programmable delay line by the clocked model of the `behaviour` field."""
    n, data = set(n), set(data)
    due = {}                                    # generation: stages whose switching cells toggle
    for k in range(8):
        mem, flips = 0, set()                   # the memory cell, and when it toggles
        read = {t + 41 + 7 * k: int(t + k in n) for t in load}
        for g in range(run + 1):
            if g in flips:
                mem ^= 1
            if g in read and read[g] ^ (mem and g + 1 not in flips):
                flips.add(g + 28)
                due.setdefault(g + 17 + (k > 0), []).append(k)
    s = [0] * 8
    wire = {}                                   # (name, generation) of excited cells

    def put(name, g):
        wire[(name, g)] = 1

    cells = ["0", "1a", "1b"] + [f"e{k}" for k in range(2, 8)]
    stage = {"0": 0, "1a": 1, "1b": 1, **{f"e{k}": k for k in range(2, 8)}}
    follow = {"0": ("1a", 2), "1a": ("1b", 0), "1b": ("e2", 1)}
    reg = {c: [0, 0, 0] for c in cells}         # on, a1, a2
    out = []
    for g in range(run):
        for k in due.get(g, ()):
            s[k] ^= 1
        if g - 69 in data:
            put("0", g)
        for c in cells:
            on, a1, a2 = reg[c]
            k = stage[c]
            if on or a2:                        # what the cell sends on, one generation later
                if c in follow:
                    nxt, wait = follow[c]
                    put(nxt, g + 1 + wait)
                else:
                    put(f"x{k}", g + 1)
                    if a2:
                        put(f"o{k}", g + 1 + 2 + (1 << k))      # the loop
            i = (c, g) in wire
            if s[k]:
                reg[c] = [0, int(i and not on), a1]
            elif a1 or a2:
                reg[c] = [0, 0, a1]
            else:
                reg[c] = [int(i), 0, 0]
        for k in range(2, 8):
            if (f"x{k}", g) in wire and not s[k]:
                put(f"o{k}", g + 3)
            if (f"o{k}", g) in wire:
                if k < 7:
                    put(f"e{k + 1}", g + 1)
                else:
                    out.append(g + 2)
    return [t for t in out if t < run]


DELAY_IN = (312, 281, 321, 285)       # the input wires: quiescing them leaves the sheet's setting


def delay_ip():
    n = 256
    order = list(range(n))
    random.Random(7).shuffle(order)
    P = 400
    t0 = 40
    ex = [Experiment("the sheet's demonstration", quiesce=False, run=200,
                     expect={"Q": list(range(120, 128)), "LOAD_OUT": [117]},
                     note="The signals drawn in the wires: eight ones on D, N = 3, LOAD with its bit 0. They pass the input ports from generation 2 on.")]
    ex.append(Experiment("one word", drive={"D": word(0b10110101, t0), "N": word(5, t0), "LOAD": [t0]},
                         expect={"Q": word(0b10110101, t0 + 115 + 5), "LOAD_OUT": [t0 + 115]}, run=200, show=True,
                         note="N = 5, LSB first (1, 0, 1, then five zeros), LOAD in the generation of its first bit; eight data bits 1, 0, 1, 0, 1, 1, 0, 1 from the same generation on. Read MSB first the word would be 160."))
    ex.append(Experiment("every control value", drive={"D": [t0 + i * P for i in range(n)], "N": [t for i, v in enumerate(order) for t in word(v, t0 + i * P)], "LOAD": [t0 + i * P for i in range(n)]},
                         expect={"Q": [t0 + i * P + 115 + v for i, v in enumerate(order)], "LOAD_OUT": [t0 + i * P + 115 for i in range(n)]}, run=t0 + n * P + 100,
                         note="All 256 values in a shuffled order, one every 400 generations, with one bit of data at the generation of LOAD."))
    ex.append(Experiment("no LOAD: from rest N is 0", drive={"D": word(0b11001011, 60), "N": word(255, 40)}, expect={"Q": word(0b11001011, 175), "LOAD_OUT": []}, run=600,
                         note="Every signal taken out at generation 0. N without LOAD changes nothing."))
    ex.append(Experiment("LOAD without a word sets 0", drive={"D": [500], "N": word(255, 40), "LOAD": [40, 440]}, expect={"Q": [615], "LOAD_OUT": [155, 555]}, run=1000))
    ex.append(Experiment("the setting is held", drive={"D": [40, 5000, 20000], "N": word(170, 40), "LOAD": [40]}, expect={"Q": [325, 5285, 20285]}, run=20400,
                         note="N = 170 once; data 0, 4960 and 19960 generations later."))
    ones = list(range(60, 700))
    for a, b in ((0, 128), (128, 0)):
        c = word(a, 40) + word(b, 300)
        ex.append(Experiment(f"change of the setting under a stream, {a} to {b}", drive={"D": ones, "N": c, "LOAD": [40, 300]}, expect={"Q": delay_model(ones, c, [40, 300], 1000)}, run=1000,
                             note="A one every generation. " + ("Bits that have passed the entry of stage 7 but not its exit are lost, then the loop fills." if b else "The loop runs empty while new bits take the short way: both arrive together, OR-ed.")))
    for a, b, seen, name in ((0, 128, [], "a bit is lost"), (128, 0, [1, 128], "a bit comes out twice")):
        ex.append(Experiment(f"N from {a} to {b}: {name}", drive={"D": [598], "N": word(a, 40) + word(b, 600), "LOAD": [40, 600]}, expect={"Q": [598 + 115 + x for x in seen]}, run=1000,
                             note="One data bit, two generations before the second LOAD."))
    for gap, last in ((51, [194]), (50, [])):
        ex.append(Experiment(f"40 bits, the next LOAD {gap} generations later", drive={"D": list(range(40, 80)), "N": [40 + gap], "LOAD": [40, 40 + gap]}, expect={"Q": list(range(155, 194)) + last}, run=400,
                             note="N = 0, then N = 1. " + ("N + n + 11 = 51: every bit keeps the delay 0." if last else "One generation earlier the last bit reaches the first switching cell as it changes, directly behind another one, and is lost.")))
    for P2, run in ((1, 1500), (9, 1500), (27, 1500), (28, 3000), (75, 3000), (300, 3000)):
        r = random.Random(P2)
        clk = list(range(40, run, P2))
        c = [t for t in range(40, run) if r.random() < .5]
        d = [t for t in range(30, run) if r.random() < .5]
        ex.append(Experiment(f"random streams, LOAD every {P2}", drive={"D": d, "N": c, "LOAD": clk}, expect={"Q": delay_model(d, c, clk, run), "LOAD_OUT": [t + 115 for t in clk if t + 115 < run]}, run=run,
                             note="Random bits on D and on N at every generation, compared with the clocked model at every generation." + ("" if P2 >= 28 else " Below 28 the setting is no longer the last word, but the model still gives it.")))
    for P2, seen in ((28, 0), (27, 255)):
        c = word(255, 40 + P2)
        ex.append(Experiment(f"LOAD {P2} apart: " + ("the last value holds" if seen == 0 else "too fast"), drive={"D": [400], "N": c, "LOAD": [40, 40 + P2, 40 + 2 * P2]}, expect={"Q": [515 + seen]}, run=900,
                             note="N = 0, 255, 0." + ("" if seen == 0 else " The third value is not taken: the delay stays 255.")))
    return IP(
        id="programmable-delay", name="Programmable delay line", group="Programmable delay line", region=(312, 270, 374, 303), core=(322, 271, 365, 303),
        summary="Delays a stream by N generations, N = 0..255, on top of a fixed 115. N is a serial 8-bit word, LSB first, that LOAD latches; it is held until the next LOAD.",
        ports=[Port("D", "in", (321, 281), "data: the cell of the data wire that is in step with the other two inputs"),
               Port("N", "in", (321, 283), "the delay N, 8 bits, LSB first: the bit of weight 1 in the generation of LOAD, the bit of weight 128 seven generations later"),
               Port("LOAD", "in", (321, 285), "a pulse in the generation of the first bit of N"),
               Port("Q", "out", (366, 281), "delayed data"),
               Port("LOAD_OUT", "out", (366, 283), "LOAD, 115 generations later whatever N is")],
        function="Q(t + 115 + N) = D(t), LOAD_OUT(t + 115) = LOAD(t), N = sum over k = 0..7 of N(T + k) · 2^k for the last LOAD at T",
        truth=[["stage k", "added when bit k = 1", "switching cells"], ["0", "1", "(327, 282)"], ["1", "2", "(331, 282), (333, 282)"]]
              + [[str(k), str(1 << k), f"({326 + 5 * k}, 282), ({328 + 5 * k}, 282)"] for k in range(2, 8)],
        timing=[("latency D → Q", "115 + N generations", "N = 0..255: 115 to 370"),
                ("latency LOAD → LOAD_OUT", "115 generations", "independent of N"),
                ("bit period", "1 generation", "on D and on N"),
                ("word N", "8 generations, LSB first", "its first bit in the generation of LOAD"),
                ("new setting in force", "for data from the generation of LOAD on", "earlier data: see limits"),
                ("shortest interval between LOAD pulses", "28 generations", "27 loses a change"),
                ("setting held", "without limit", "measured over 20 000 generations")],
        operation=[
            "Data path. The data run a fixed way of confluent and wire cells folded into x 323..334, y 276..280, then east along row 281 through eight stages in series, stage 0 first. Stage k adds 0 or 2^k generations. The fixed way gives the control part the time it needs.",
            "A stage switches by the presence of a cell. South of a confluent cell of row 281 stands an ordinary transmission cell that points north, or ground. With the cell present, and a transmission cell north of it that does not point at it, the confluent cell is a crossing: a signal from the west goes on to the east alone, in one generation. With ground there, it is a plain confluent cell with one input: two generations, and a copy to every free side.",
            "Stages 0 and 1 use that one generation of difference: one confluent cell, (327, 281), for the weight 1 and two, (331, 281) and (333, 281), for the weight 2.",
            "Stage k = 2..7 has an entry (326 + 5k, 281) and an exit (328 + 5k, 281), whose switching cells are always opposite. Bit 0: the entry is a crossing, the exit has no cell in the south, the signal goes straight. Bit 1: the entry is a plain confluent cell that also excites the cell north of it, the start of a loop folded into the field above (y 271..280) that comes back into row 281 one cell behind the exit; the cell south of the exit, never excited, makes the exit an AND with a zero and closes the straight way.",
            "Memory. The stored bit is the presence of the ordinary cell (326 + 5k, 292): a LOAD pulse passes it only when it is there. The confluent cell (327 + 5k, 289), in the XNOR arrangement, compares the pulse that came through with the new bit; the cell (327 + 5k, 286), whose east neighbour (328 + 5k, 286) is never driven, inverts the result, which reaches it through (327, 288), (326, 288), (326, 287) and (326, 286) in stage 0 and the like cells of the others. So a pulse leaves (327 + 5k, 285) exactly when the new bit differs from the old one.",
            "That pulse enters special transmission cells through the confluent cell (327 + 5k, 284). An excited special cell that points at an ordinary cell erases it, and one that points at ground writes an ordinary cell of its own direction: each pulse toggles. It toggles the cells of row 282 and, by the special wire x = 325 + 5k, the memory cell (326 + 5k, 292).",
            "Serial to parallel. N and LOAD run south in the columns x = 323 and x = 322 and then east along the rows 297..303, LOAD one generation a stage slower, so that it meets bit k of the word at stage k. The setting changes 7 generations later from stage to stage; a signal in row 281 needs 6 from entry to entry. The setting changes just ahead of the data that came with LOAD."],
        behaviour="""One step a generation g. All registers 0 from rest (N = 0).

Setting:  s[0..7], one bit a stage: the switching cells;  mem[0..7]: the memory cells.
  When LOAD(T) = 1, for every k, with r = T + 41 + 7k:
    old = mem[k](r) and not (mem[k] toggles from generation r to r + 1)
    if N(T + k) differs from old:
      s[k]   toggles, in force from generation r + 17 (k = 0) or r + 18 (k = 1..7) on
      mem[k] toggles, in force from generation r + 28 on
  With LOAD pulses at least 28 generations apart this is s[k] := N(T + k), in force from generation
  T + 58 (k = 0) or T + 59 + 7k (k = 1..7) on.
LOAD_OUT(g) = LOAD(g - 115).

Switch cell  SW(s, x) -> y, registers on, a1, a2.  At generation g, with s and x at g:
  y(g + 1) = on or a2
  if s = 1:              (on, a1, a2) := (0, x and not on, a1)      -- confluent: 2 generations
  else if a1 or a2:      (on, a1, a2) := (0, 0, a1)                 -- x is lost
  else:                  (on, a1, a2) := (x, 0, 0)                  -- crossing: 1 generation
  (the register values used on the right are those before the update)
  Hence y(g + 2) = x(g) for s = 0 and y(g + 3) = x(g) for s = 1, when s does not change.

Stage 0:       x0(g) = D(g - 69);        y0 = SW(s[0], x0)
Stage 1:       xa(g) = y0(g - 2);           ya = SW(s[1], xa);     yb = SW(s[1], ya)
Stage k=2..7:  e_2(g) = yb(g - 1);          e_k(g) = o_(k-1)(g - 1) for k > 2
               y_k = SW(s[k], e_k)
               loop_k(g) = a2 of that SW at generation g
               o_k(g) = (y_k(g - 3) and not s[k](g - 3)) or loop_k(g - 3 - 2^k)
Q(g) = o_7(g - 2).

With a setting that does not change: Q(g) = D(g - 115 - N), N = sum of s[k] 2^k.""",
        limits=["Two LOAD pulses less than 28 generations apart: the second comparison reads the memory cell before the first has toggled it. At 27 generations the sequence 0, 255, 0 ends at 255.",
                "Bit k of N counts only in the generation T + k. A word without LOAD is ignored; LOAD without a word sets N = 0.",
                "When the setting changes, bits still inside the stages are not kept together: a bit takes at each stage the way that is set when it arrives there. A change of bit k = 2..7 from 0 to 1 loses the bits between entry and exit; a change from 1 to 0 sends some of them twice and OR-s the loop's content with new data. A one that reaches a switching cell at the change, directly behind another one, can be lost at any stage. Data sent with LOAD or later see the new setting alone, unless older bits leaving a loop meet them.",
                "The next LOAD acts on data that have not yet passed the stages. A word of n bits that starts with a LOAD pulse keeps its delay N in all of its bits if the next one comes N + n + 11 generations or more later (and at least 28).",
                "On the sheet the inverting cells are excited already. From full quiescence each stage's memory toggles six times in generations 7 to 23 and ends at 0; the experiments send the first LOAD at generation 40."],
        sheet="Captioned “DYNAMIC DELAY”; inputs “DATA” (here D), “CTL: u8 BE” (N) and “CLK” (LOAD), outputs “DATA” (Q) and “CLK” (LOAD_OUT).",
        findings=[Pitfall("N is sent LSB first: the bit of weight 1 comes in the generation of LOAD. The caption's “BE” is wrong for the order in time; a word sent MSB first sets another delay (5 becomes 160)."),
                  Remark("LOAD, captioned “CLK”, is no clock: one pulse latches N, which then holds without further pulses."),
                  Pitfall("LOAD pulses less than 28 generations apart can leave a wrong delay without a sign: at 27, the words 0, 255, 0 leave N = 255."),
                  Pitfall("A new N acts at once on data still inside the line: in a stream some bits are lost when a stage's loop is switched in, and some come out twice when it is switched out.")],
        experiments=ex)


# ---------------------------------------------------------------- adder

def adder_model(a, b):
    """The infinite streams a, b (sets of generations): eight half adders in a row."""
    s, c = set(a), set(b)
    for _ in range(8):
        s, c = s ^ c, {t + 1 for t in s & c}
    return s, c


def adder_sum(a, b):
    """The nine bits the adder gives for two bytes in a frame with room for the carry."""
    r = a + b
    return 0 if r == 256 and a & 1 else r


def adder_ip():
    L = 157
    t0 = 200                     # past the start-up pulses
    rnd = random.Random(3)
    start = [t for base in (7, 21, 35, 49, 109, 123, 137, 151) for t in range(base, base + 3)]
    ex = [Experiment("the sheet's demonstration", quiesce=False, run=200, expect={"S": [158, 165]},
                     note="A = 127, B = 2 as drawn in the wires; the LSB passes the input ports at generation 1. S = 129."),
          Experiment("one sum with a start bit", drive={"A": [t0] + word(0b01011011, t0 + 3), "B": word(0b00110110, t0 + 3)},
                     expect={"S": [t0 + L] + word(0b01011011 + 0b00110110, t0 + L + 3)}, window=(t0, t0 + 200), run=t0 + 200, show=True,
                     note="91 + 54 = 145, LSB first: A = 1, 1, 0, 1, 1, 0, 1, 0, B = 0, 1, 1, 0, 1, 1, 0, 0, S = 1, 0, 0, 0, 1, 0, 0, 1. Sent MSB first the same words would give another sum. A carries a start bit three generations ahead of the word; it leaves S three generations ahead of the sum."),
          Experiment("start bits on both inputs", drive={"A": [t0] + word(91, t0 + 3), "B": [t0] + word(54, t0 + 3)}, expect={"S": [t0 + L + 1] + word(145, t0 + L + 3)}, window=(t0, t0 + 200), run=t0 + 200,
                     note="The two start bits are added: S has no start bit, but a one in the first guard bit.")]
    # every carry length, the overflows, the odd pairs whose sum is 256, and random pairs
    pairs = [((1 << n) - 1, 1) for n in range(1, 9)] + [(1, (1 << n) - 1) for n in range(1, 9)]
    pairs += [(((1 << n) - 1) << p & 255, 1 << p) for p in range(8) for n in range(1, 9 - p)]
    pairs += [(255, 255), (0, 0), (255, 0), (0, 255), (128, 128), (254, 2), (170, 85), (170, 86), (85, 171)]
    pairs += [(a, 256 - a) for a in range(1, 256)]
    pairs += [(rnd.randrange(256), rnd.randrange(256)) for _ in range(3000)]
    F = 12
    ex.append(Experiment("sums", drive={"A": [t for i, (a, _) in enumerate(pairs) for t in [t0 + i * F] + word(a, t0 + i * F + 3)], "B": [t for i, (_, b) in enumerate(pairs) for t in word(b, t0 + i * F + 3)]},
                         expect={"S": [t for i, (a, b) in enumerate(pairs) for t in [t0 + L + i * F] + word(adder_sum(a, b), t0 + L + i * F + 3, 9)]},
                         window=(t0, t0 + L + len(pairs) * F), run=t0 + L + len(pairs) * F,
                         note=f"{len(pairs)} pairs, one every 12 generations, each with a start bit on A: carry chains of every length from every bit, every pair with the sum 256, and 3000 random pairs. Nine bits of each sum are compared."))
    for p, q in ((.5, .5), (.9, .9), (.9, .1), (1, 1)):
        a = [t for t in range(10, 2000) if rnd.random() < p]
        b = [t for t in range(10, 2000) if rnd.random() < q]
        s, c = adder_model(a, b)
        ex.append(Experiment(f"unframed streams, densities {p} and {q}", drive={"A": a, "B": b}, expect={"S": sorted(t + L for t in s if 170 <= t + L < 2000), "CO": sorted(t + L + 1 for t in c if 170 <= t + L + 1 < 2000)}, window=(170, 2000), run=2000,
                             note="Random bits at every generation, compared with eight half adders in a row."))
    a, b = [t0] + word(255, t0 + 3) + [t0 + 11], word(255, t0 + 3)
    s, _ = adder_model(a, b)
    ex.append(Experiment("frames of 11 bits with a carry out", drive={"A": a, "B": b}, expect={"S": sorted(t + L for t in s)}, window=(t0, t0 + 200), run=t0 + 200,
                         note="255 + 255, the next start bit directly behind the word. The carry out meets it: the start bit is lost and a one appears in the guard bit behind it."))
    ex.append(Experiment("first stage", drive={"A": at("0011", t0), "B": at("0101", t0)}, expect={(323, 330): at("0110", t0 + 14), (323, 332): at("0001", t0 + 15)}, window=(t0, t0 + 40), run=t0 + 40,
                         note="The four pairs of bits: A xor B after 14 generations at (323, 330), A and B after 15 at (323, 332)."))
    ex.append(Experiment("start from rest", expect={"S": start}, run=300, note="Every signal taken out at generation 0, no input."))
    return IP(
        id="adder-8bit", name="8-bit serial adder", group="8-bit adder", region=(306, 328, 359, 341), core=(313, 329, 349, 340),
        summary="Adds two serial 8-bit words, LSB first, a bit a generation. Eight half adders in a row, each passing its carry on one bit later.",
        ports=[Port("A", "in", (314, 330), "first summand, LSB first: last cell of the upper input wire; may carry a start bit"),
               Port("B", "in", (314, 332), "second summand, LSB first, in step with A: last cell of the lower input wire"),
               Port("S", "out", (350, 337), "the sum, LSB first, the carry out as ninth bit: first cell of the output wire"),
               Port("CO", "tap", (351, 339), "carry of the last stage, into a terminator: not an output of the sheet's circuit")],
        function="S(t + 157 + i) = bit i (weight 2^i) of A + B, i = 0..8, for words with bit i at A(t + i), B(t + i), i = 0..7: LSB first, and zeros in the bits before and at i = 8. Exception: A + B = 256 with A and B odd gives 0 instead of 256.",
        truth=[["A", "B", "S (9 bits)"], ["127", "2", "129"], ["255", "255", "510"], ["128", "128", "256"], ["255", "1", "0 (carry out lost)"]],
        timing=[("latency A, B → S", "157 generations", "bit i in to bit i out"),
                ("latency of a stage", "14 generations", "its carry 15: one bit later than its sum"),
                ("bit period", "1 generation", ""),
                ("shortest interval between words", "8 generations", "9 if a carry out can occur, 12 with a start bit and a carry out"),
                ("output at rest", "0", "")],
        operation=[
            "Four equal stages stand side by side in rows 329..333 and four more in rows 336..340, 9 cells apart; the two result wires of the fourth run back west along rows 334 and 335 into the fifth. A stage takes two streams X and Y and gives X xor Y and X and Y.",
            "First stage: the confluent cells (315, 330) and (315, 332) copy the inputs. One copy of each goes to the confluent cell (316, 331) from the north and from the south, the XNOR arrangement. The confluent cell (318, 331) has the undriven cell (319, 331) facing its input and inverts the result: X xor Y, on row 330.",
            "The confluent cell (321, 330) is a crossing: the xor goes through it to the east, and the second copy of A, which came along row 329, goes through it to the south. That copy meets the second copy of B, from row 333, in the confluent cell (322, 332): X and Y.",
            "The xor leaves the stage at (323, 330) after 14 generations, the and at (323, 332) after 15. A generation is a bit, so the carry is moved to the next higher bit: that is the whole of the carry logic. Each stage keeps the sum of its two streams' values, and a carry chain gets one bit further with each stage.",
            "After eight stages the second stream holds a one only where a carry was generated in one bit and propagated through the seven bits above it. It ends in the terminator (353, 339)."],
        behaviour="""One step a generation. Streams X[k], Y[k], k = 0..8, indexed by the bit i = the generation at
which that bit is at A and B; everything before the first input is 0.

X[0](i) = A(i),  Y[0](i) = B(i)
stage k = 0..7:
  X[k+1](i) = X[k](i) xor Y[k](i)
  Y[k+1](i) = X[k](i - 1) and Y[k](i - 1)
S(g)  = X[8](g - 157)
CO(g) = Y[8](g - 158)          -- terminated on the sheet

As a clocked model: a stage is one xor, one and, and one register c; each generation
  x' = x xor y,  y' = c,  c := x and y     (y' of a generation is the c before the update)
eight of them combinationally in a row, then a shift register of 157 for S (158 for CO).

X[k](i), Y[k](i) belong to the bit that was at A, B in generation i; the only state is the
one-bit delay of each carry and the pipeline of 157 generations. There is no word boundary in the
circuit: a carry runs on into the following bit, whatever it is. The streams may be of any length.
From rest S also fires at 7-9, 21-23, 35-37, 49-51, 109-111, 123-125, 137-139 and 151-153.""",
        limits=["A carry can travel eight bits at most. For two bytes that matters in one case only: a carry generated in bit 0 and propagated by all of the bits 1..7, that is A + B = 256 with A and B odd. Then bit 8 of S is 0. The low eight bits are always right.",
                "Bit 8 of the sum follows directly on bit 7. A bit of the next frame at that place is added to the carry. With frames (start bit, two guard bits, eight data bits) the next start bit must be at least 12 generations after the last one if the sum can exceed 255.",
                "The start bit goes with A alone: on both inputs it is a sum of two ones and becomes a one in the first guard bit.",
                "From full quiescence the output carries eight groups of three spurious ones, the last at generation 153. On the sheet the inverting cells are already excited and there are none."],
        sheet="Captioned “8-BIT ADDER”; inputs “A” and “B”, output “S”. “NOTE: Input data should be passed in Big Endian bit order.” “NOTE: It's possible to pass pre-flight ES (if needed) with signal A.”",
        findings=[Pitfall("Both inputs and the sum are LSB first: the bit of weight 1 is the first in time. The caption's “Big Endian bit order” is wrong for the order in time."),
                  Pitfall("The carry out of A + B = 256 is lost when A and B are odd: 255 + 1 gives 0, without a ninth bit, while 128 + 128 gives 256."),
                  Remark("A start bit may be sent on A: it leaves S 157 generations later, ahead of the sum."),
                  Pitfall("A start bit on both inputs is added like data: it vanishes, and a one stands in the first guard bit."),
                  Pitfall("From rest, with every signal taken out, S sends eight groups of three ones between generations 7 and 153 with no input at all.")],
        experiments=ex)


# ---------------------------------------------------------------- binary to BCD

BCD_WIRE = (38, 440, 56, 440)         # the input wire: the rest of the sheet's state is kept
BCD_L, BCD_P, BCD_MIN = 1929, 239, 1703


def dabble(v):
    """Shift-and-add-3: the 20-bit vector and the digits at the start of each of the 8 passes, and
    the BCD result."""
    x, passes = v, []
    for _ in range(8):
        digits = [x >> 8 + 4 * k & 15 for k in range(3)]
        passes.append((x, digits))
        for k in range(3):
            if digits[k] >= 5:
                x += 3 << 8 + 4 * k
        x <<= 1
    return passes, x >> 8


def bcd(v):
    return v // 100 << 8 | v // 10 % 10 << 4 | v % 10


def bcd_in(v, t):
    return [t] + word(v, t + 3)


def bcd_out(v, t):
    return [t + BCD_L] + word(bcd(v), t + BCD_L + 3, 12)


def bcd_ip():
    t0 = 10
    every = list(range(256))
    random.Random(11).shuffle(every)
    loop, fix, five = [], [], []
    for i, v in enumerate(every):
        t = t0 + i * BCD_MIN
        passes, result = dabble(v)
        assert result == bcd(v)
        for p, (x, digits) in enumerate(passes):
            q = t + 1 + BCD_P * p
            loop += [q] + word(x, q + 3, 20)
            assert digits[2] < 5
            fix += [q + 39 + 4 * k for k in (0, 1) if digits[k] >= 5]
            five += [q + 143 + 4 * k for k in (0, 1) if digits[k] == 5]
    drive = {"IN": [t for i, v in enumerate(every) for t in bcd_in(v, t0 + i * BCD_MIN)]}
    run = t0 + 256 * BCD_MIN + 2100
    ex = [Experiment("the sheet's demonstration", quiesce=False, run=2100, expect={"OUT": [1928, 1931, 1933, 1935, 1937, 1940]},
                     note="255 as drawn in the wire; its start bit is one cell past the input port. Ones 5, tens 5, hundreds 2."),
          Experiment("one conversion", drive={"IN": bcd_in(178, t0)}, expect={"OUT": bcd_out(178, t0)}, quiesce=BCD_WIRE, run=1960, show=True,
                     note="178, LSB first 0, 1, 0, 0, 1, 1, 0, 1. In time: the ones 8 = 0, 0, 0, 1, the tens 7 = 1, 1, 1, 0, the hundreds 1 = 1, 0, 0, 0."),
          Experiment("order of the bits", drive={"IN": [t0, t0 + 3 + 7]}, expect={"OUT": [t0 + 1929, t0 + 1935, t0 + 1937, t0 + 1940]}, quiesce=BCD_WIRE, run=1960,
                     note="A single data bit, seven generations after the first: weight 128. The output is 128: 8 in the ones (3 generations after its first bit), 2 in the tens (4 + 1), 1 in the hundreds (8 + 0)."),
          Experiment("every input", drive=drive, quiesce=BCD_WIRE, run=run,
                     expect={"OUT": [t for i, v in enumerate(every) for t in bcd_out(v, t0 + i * BCD_MIN)], "LOOP": sorted(loop), "FIX": sorted(fix), (109, 424): sorted(five)},
                     note="All 256 bytes in a shuffled order, one every 1703 generations. Besides the output: the internal vector at the start of each of the eight passes, the pulse for every digit that is 5 or more, and the last carry of the adder, which occurs for the digit 5 alone."),
          Experiment("words 1702 apart: too fast", drive={"IN": bcd_in(255, t0) + bcd_in(0, t0 + 1702)}, expect={"OUT": bcd_out(255, t0)}, quiesce=BCD_WIRE, window=(0, 3642), run=3700,
                     note="The second word is not converted: its start bit should appear at generation 3641."),
          Experiment("no start bit: the first one is taken for it", drive={"IN": word(178, t0 + 3)}, expect={"OUT": bcd_out(11, t0 + 4)}, quiesce=BCD_WIRE, run=6000,
                     note="178 without a start bit: 0, 1, 0, 0, 1, 1, 0, 1. The first one, followed by two zeros, opens the frame; the data bits are what follows, 1, 1, 0, 1 = 11."),
          Experiment("no start bit: the converter is blocked", drive={"IN": word(255, t0 + 3) + bcd_in(178, 3000) + bcd_in(99, 20000)}, expect={"OUT": []}, quiesce=BCD_WIRE, run=24000,
                     note="255 without a start bit: ones stand where the guard bits belong. It gives no output, and two correct frames after it, 3000 and 20000 generations into the run, give none either."),
          Experiment("a one in the second guard bit", drive={"IN": [t0, t0 + 2] + bcd_in(178, 3000)}, expect={"OUT": []}, quiesce=BCD_WIRE, run=6000,
                     note="Start bit, 0, 1: no output, and none for the correct frame that follows."),
          Experiment("full quiescence", drive={"IN": bcd_in(99, 200)}, expect={"OUT": []}, run=6000, note="With every signal of the circuit taken out, the permanent ones included, it gives no output.")]
    return IP(
        id="bin-bcd", name="Binary-to-BCD converter", group="Binary to BCD", region=(38, 416, 118, 440), core=(54, 416, 118, 440),
        summary="Converts a frame of 8 data bits into a frame of three BCD digits, both LSB first, by shift-and-add-3 (double dabble): one loop of 239 generations, passed eight times.",
        ports=[Port("IN", "in", (55, 440), "last cell of the input wire: start bit, two guard bits, eight data bits, LSB first"),
               Port("OUT", "out", (53, 438), "first cell of the output wire: start bit, two guard bits, twelve data bits: ones, tens, hundreds, each digit LSB first"),
               Port("LOOP", "tap", (56, 440), "first cell of the loop: the internal vector, once a pass"),
               Port("FIX", "tap", (69, 433), "one pulse for every digit that is 5 or more")],
        function="OUT = the decimal digits of IN, 0 to 255. Start bit at IN(T): bit i (weight 2^i) of the byte at IN(T + 3 + i); start bit at OUT(T + 1929), bit i of the ones at OUT(T + 1932 + i), of the tens at OUT(T + 1936 + i), of the hundreds at OUT(T + 1940 + i), i = 0..3",
        truth=[["IN", "OUT data bits, in time", "ones", "tens", "hundreds"]] + [[str(v), " ".join(lsb_first(bcd(v) >> 4 * k & 15, 4) for k in range(3)), str(v % 10), str(v // 10 % 10), str(v // 100)] for v in (0, 9, 10, 99, 128, 178, 255)],
        timing=[("latency IN → OUT", "1929 generations", "start bit to start bit; independent of the value"),
                ("round of the loop", "239 generations", "eight rounds"),
                ("shortest frame period", "1703 generations", "1702 loses the second word"),
                ("bit period", "1 generation", "input and output"),
                ("output frame", "15 generations", "start bit, 2 guard bits, ones, tens, hundreds")],
        operation=[
            "The internal vector is a frame of 23 generations: start bit, two guard bits, and 20 data bits, LSB first: the byte, then the digits d1 (ones), d2 (tens) and d3 (hundreds), four bits each. It enters the loop at (56, 440) with the digits 0. A pass corrects the digits, 3 being added to each that is 5 or more, and shifts the vector by one bit towards the high end. After eight passes the byte has moved into the digits: the shift-and-add-3 algorithm.",
            "Marks. From the start bit the cells around (57..63, 426..430) make a train of ones four bits apart, which times the digit positions of the correction.",
            "Test. In x 58..76, y 432..440 the vector is laid beside delayed copies of itself, so that the four bits of a digit stand side by side at one generation; the marks sample the result. A digit that is 5 or more gives one pulse at (69, 433). This is done for d1 and d2; d3 is never more than 2.",
            "Correction. The pulse makes a pair of ones four bits apart (inverting cell (72, 435) and the cells behind it, x 71..75, y 434..436) that erases the ordinary cell (83, 439), writes (83, 437), and restores both four generations later, through the special cells at (82, 437) and (82, 439). For four bits the vector takes the upper way: the digit is cut out of the vector and sent, together with the constant 3 (two ones on row 435), into the adder. The rest of the vector runs along rows 439 and 440 to the east edge and back.",
            "Adder. Three half-adder stages as in the 8-bit adder (x 88..114, y 433..438), and behind them the exclusive or at (105, 423) that takes in the last carry; that carry exists only for the digit 5 (5 + 3 needs a carry through three bits). The corrected digit is OR-ed back into its gap at (99, 422).",
            "Shift. In x 82..96, y 418..424 the start bit is separated from the vector and put back one generation earlier: it comes round in 239 generations, the data bits in 240. Counted from the start bit every data bit is then one place later, at twice its weight.",
            "Counting. Each pass writes one ordinary cell into row 423, from (82, 423) in the first pass to (76, 423) in the seventh: a wire that grows west by a cell a pass. In the eighth pass the pulse runs through the finished wire to its end. The special cells of row 424 then erase it, the cells (62, 420) and (62, 422) are exchanged, and the vector leaves by (59, 416) and column x = 54 to OUT instead of returning by (58, 424); the start bit is put before the digits, eight bits later than in the loop, so the empty byte is dropped. The cells (62, 420), (62, 422) and (56, 426) are restored within 30 generations of the exchange. The cell (58, 424) stays erased; the first pass of the next word writes it again. So the circuit has two resting states, the one drawn, with this cell, and the one after a conversion, without it; both convert alike."],
        behaviour="""One step a generation; all words LSB first, a bit a generation.

Accept: IN(T) = 1 (start bit) with IN(T + 1) = IN(T + 2) = 0 (guard bits) starts a conversion;
        b[i] = IN(T + 3 + i), weight 2^i, i = 0..7.  IN must be 0 otherwise.
        The next start T' must satisfy T' >= T + 1703. (Conversions may overlap by that much: the
        result of the first leaves after the second has entered.)
Block:  the first 1 after rest is always taken for a start bit. A 1 in one of the two generations
        after it blocks the converter: OUT stays 0 from then on, for correct frames too.

State:  x[19:0] = 0 & b      (x[7:0] byte, x[11:8] d1, x[15:12] d2, x[19:16] d3)
Pass p = 0..7, beginning at generation P = T + 1 + 239 p:
        LOOP(P) = 1, LOOP(P + 1) = LOOP(P + 2) = 0, LOOP(P + 3 + i) = x[i], i = 0..19
        FIX(P + 39) = (d1 >= 5),  FIX(P + 43) = (d2 >= 5)
        if d1 >= 5 then d1 := d1 + 3;   if d2 >= 5 then d2 := d2 + 3     (d3 never needs it)
        x := x << 1
Output: OUT(T + 1929) = 1, OUT(T + 1930) = OUT(T + 1931) = 0,
        OUT(T + 1932 + i) = x[8 + i], i = 0..11, after pass 7; OUT = 0 otherwise.

At the ports: x[11:8] = ones, x[15:12] = tens, x[19:16] = hundreds of b, sent in this order.""",
        limits=["A word less than 1703 generations after the last one meets the last pass of the conversion before it. At 1702 generations it is lost.",
                "The first one that arrives is taken for the start bit. A word sent without one is misread; if ones stand in the two generations after its first one, nothing comes out and the converter stays blocked.",
                "The excited cells of the inverting gates at rest are part of the state. Taking every signal out disables the converter: signals then circulate in the loop and a word gives no output. It must be started from the state drawn on the sheet; the input wire alone may be emptied."],
        notes=["Open: the gate at (114, 426) combines the four marks of the train that runs along rows 432 and 433 with the first bit of the corrected digits, and the inverted result gates the adder's last carry at (108, 424). For the digits that occur in a conversion of a byte no case was found in which it changes the result; its purpose is not settled.",
               "Frames with more than eight data bits are not covered by an experiment."],
        sheet="Captioned “BIN > BCD”, with three drawings of bit rows: “INPUT (8 bit)” with “msb”, “lsb”, “binary” and “PF”; “OUTPUT (12 bit)” with “d3”, “d2”, “d1”, “msb”, “lsb” and “PF”; “INTERNAL DATA VECTOR (23 bit)” with “d3”, “d2”, “d1”, “binary” and “PF”. “PF” is the start bit, the two boxes beside it are the guard bits.",
        findings=[Pitfall("The drawings show the bits in the reverse of their order in time. Sent first are the start bit (“PF”) and the guard bits, then the LSB; at the output the ones (“d1”) come first, the hundreds (“d3”) last, each digit LSB first."),
                  Pitfall("A word without a start bit is not ignored: its first one is taken for the start bit, and the wrong number comes out (178 gives 11)."),
                  Pitfall("Ones in the two guard bits block the converter for good: after 255 sent without a start bit, correct frames give no output either."),
                  Pitfall("The shortest frame period is 1703 generations. A frame that comes 1702 after the last one is lost without a sign.")],
        experiments=ex)


def ips():
    return [delay_ip(), adder_ip(), bcd_ip()]


# ---------------------------------------------------------------- cells that are written and erased

def _changes(region, quiet_rect, drive, cells, run):
    """{cell: [(generation, 'present' or 'ground')]} of cells that alternate between ground and
    ordinary transmission, the sensitised states between left out."""
    g = S.read_rle()
    x0, y0, x1, y1 = region
    lines = [f"load {S.q(S.SHEET)} {x0} {y0} {x1 - x0 + 1} {y1 - y0 + 1}"]
    a0, b0, a1, b1 = quiet_rect
    for y in range(b0, b1 + 1):
        for x in range(a0, a1 + 1):
            if S.excited(int(g[y, x])):
                lines.append(f"set {x} {y} {int(g[y, x]) - 4}")
    for (x, y), times in drive.items():
        s = int(g[y, x])
        s = s - 4 if S.excited(s) else s
        lines += [f"at {t} {x} {y} {s + 4}" for t in times]
    lines += [f"watch c{i} {x} {y}" for i, (x, y) in enumerate(cells)] + [f"run {run}"]
    watches, _ = S.probe("\n".join(lines) + "\n")
    out = {}
    for i, c in enumerate(cells):
        seen = []
        for t, s in watches[f"c{i}"]:
            if 1 <= s <= 8:
                continue
            kind = "ground" if s == 0 else "present"
            if not seen or seen[-1][1] != kind:
                seen.append((t, kind))
        out[c] = seen
    return out


def extra_checks():
    # the programmable delay line: the switching and memory cells toggle once when 255 replaces 0, at
    # LOAD + 58 and LOAD + 59 + 7k (row 282), LOAD + 69 + 7k (row 292)
    want = {(327, 282): [(0, "present"), (58, "ground")], (331, 282): [(0, "present"), (66, "ground")], (333, 282): [(0, "present"), (66, "ground")]}
    for k in range(2, 8):
        want[(326 + 5 * k, 282)] = [(0, "present"), (delay_switch(k), "ground")]
        want[(328 + 5 * k, 282)] = [(0, "ground"), (delay_switch(k), "present")]
    for k in range(8):
        want[(326 + 5 * k, 292)] = [(0, "ground"), (69 + 7 * k, "present")]
    got = _changes((312, 270, 374, 303), DELAY_IN, {(321, 283): word(255, 0), (321, 285): [0]}, list(want), 400)
    for c in want:
        assert got[c] == want[c], f"programmable-delay: cell {c} {got[c]}, expected {want[c]}"
    # the converter: the pass counter grows a cell a pass and is erased in the eighth
    cells = [(82 - p, 423) for p in range(7)]
    got = _changes((38, 416, 118, 440), BCD_WIRE, {(55, 440): bcd_in(255, 0)}, cells, 2300)
    for p, c in enumerate(cells):
        kinds = [k for _, k in got[c]]
        assert kinds == ["ground", "present", "ground"], f"bin-bcd: cell {c} {got[c]}"
        written, erased = got[c][1][0], got[c][2][0]
        assert BCD_P * p < written < BCD_P * (p + 1) and 7 * BCD_P < erased < BCD_L, f"bin-bcd: cell {c} {got[c]}"
    # the way back: erased at the end of a conversion, written in the first pass of the next
    T2 = 2500
    got = _changes((38, 416, 118, 440), BCD_WIRE, {(55, 440): bcd_in(255, 0) + bcd_in(99, T2)}, [(58, 424), (56, 426), (62, 420), (62, 422)], T2 + 2300)
    kinds = {c: [k for _, k in v] for c, v in got.items()}
    assert kinds[(58, 424)] == ["present", "ground", "present", "ground"], got[(58, 424)]
    assert T2 < got[(58, 424)][2][0] < T2 + BCD_P, got[(58, 424)]
    for c, first in (((56, 426), "present"), ((62, 420), "ground"), ((62, 422), "present")):
        other = {"present": "ground", "ground": "present"}[first]
        assert kinds[c] == [first, other, first, other, first], (c, got[c])
        assert got[c][2][0] - got[c][1][0] < 30, (c, got[c])
