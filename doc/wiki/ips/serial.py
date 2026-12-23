"""Serial circuits: the serial address decoder (box x 0..178, y 277..394), the serial equality
comparator (x 180..265, y 277..384), the sequence detectors (x 180..248, y 386..502) and the
time-interval counter (x 250..406, y 409..457). Names and terms: TERMS.md.

The functions `*_model` are the `behaviour` texts as Python: they take the generations at which the
inputs are excited and give those at which the outputs are. The experiments that compare a random
input with its model hold the behaviour text; the others compare with the plain function."""
import random

from ip import IP, Port, Experiment, Pitfall, Remark, at


def ones(bitstring, t0=0):
    return at(bitstring, t0)


def rand_bits(rng, n, p=0.5):
    return "".join("1" if rng.random() < p else "0" for _ in range(n))


def de_bruijn(n):
    """A bit string in which every n-bit word occurs exactly once (2^n + n - 1 bits)."""
    a, seq = [0] * (2 * n), []

    def db(t, p):
        if t > n:
            if n % p == 0:
                seq.extend(a[1:p + 1])
            return
        a[t] = a[t - p]
        db(t + 1, p)
        for j in range(a[t - p] + 1, 2):
            a[t] = j
            db(t + 1, t)
    db(1, 1)
    s = "".join(map(str, seq))
    return s + s[:n - 1]


# ------------------------------------------------------------------------ serial address decoder

DEC_OUT = ("STB0", "Q0", "STB1", "Q1")


def decoder_drive(words):
    """words: [(generation of STB, bits d[0:N])] -> the drive of the two inputs."""
    return {"STB": [t for t, _ in words], "D": sorted({t + i for t, b in words for i, c in enumerate(b) if c == "1"})}


def decoder_ideal(words):
    """The plain function: STB and d[1:N] leave 37 generations after STB on the pair that d0 names."""
    out = {k: [] for k in DEC_OUT}
    for t, b in words:
        out["STB" + b[0]].append(t + 37)
        out["Q" + b[0]] += [t + 37 + i for i, c in enumerate(b[1:]) if c == "1"]
    return out


def decoder_model(stb, d, run):
    H, D = set(stb), set(d)
    P = H & D
    out = {k: [] for k in DEC_OUT}
    S, s = {}, 0
    for t in range(run):
        s ^= (t - 28 in P) or (t - 45 in P)
        S[t] = s
        if t - 37 in P:
            out["STB1"].append(t)
        if t - 37 in H and t - 37 not in P and t - 35 not in P:
            out["STB0"].append(t)
        if t - 36 in D:
            if not S.get(t - 7, 0):
                out["Q0"].append(t)
            if S.get(t - 9, 0):
                out["Q1"].append(t)
    return out


def decoder():
    def ideal(name, words, **kw):
        end = max(t + len(b) for t, b in words) + 60
        return Experiment(name, drive=decoder_drive(words), expect=decoder_ideal(words), run=end, **kw)

    def modelled(name, stb, d, **kw):
        run = max(list(stb) + list(d)) + 80
        return Experiment(name, drive={"STB": stb, "D": d}, expect=decoder_model(stb, d, run), run=run, **kw)

    def words_model(name, words, **kw):
        d = decoder_drive(words)
        return modelled(name, d["STB"], d["D"], **kw)

    rng = random.Random(1)
    every = lambda n: [f"{v:0{n}b}"[::-1] for v in range(1 << n)]      # d0 = the bit of weight 1: LSB first
    train = lambda bs, period: [(i * period, b) for i, b in enumerate(bs)]
    ex = [
        Experiment("the sheet's own signal", quiesce=False, run=90, show=True, also=["STB", "D"],
                   expect={"STB": [2, 20], "D": list(range(2, 18)) + [21, 22], "STB1": [39], "Q1": list(range(39, 54)), "STB0": [57], "Q0": [57, 58]},
                   note="Two words 18 generations apart: D = 1111111111111111 (d0 = 1, sixteen bits) and 011 (d0 = 0), written in order of arrival."),
        ideal("one word each way", [(4, "1011"), (40, "0110")], show=True, note="The words 1011 and 0110, written in order of arrival, d0 first: the first leaves on STB1 and Q1 as 011, the second on STB0 and Q0 as 110."),
    ]
    for n in (1, 2, 3, 4, 8):
        ex.append(ideal(f"every address of {n} bit{'s' if n > 1 else ''}", train(every(n), 18), note=f"All {1 << n} words in counting order, sent LSB first, a word every 18 generations, the first at generation 0 from rest."))
    order = every(8)
    rng.shuffle(order)
    ex.append(ideal("every address of 8 bits, shuffled", train(order, 18), note="All 256 words in a random order, a word every 18 generations."))
    ex.append(ideal("words of 16 bits", train([rand_bits(rng, 16) for _ in range(150)] + ["1" * 16, "0" * 16, "1" * 16, "0" + "1" * 15, "1" + "0" * 15], 18), note="155 words of 16 bits, one every 18 generations."))
    ex.append(ideal("d0 = 0: a word of any length", [(0, "0" + "1" * 99)], note="100 bits: the default path is open without end."))
    ex.append(ideal("d0 = 0: words without a pause", train(["0" + w for w in every(3)], 4), note="4-bit words every 4 generations: no memory is used while every d0 is 0."))
    ex.append(Experiment("17 bits with d0 = 1", drive=decoder_drive([(0, "1" * 17)]), run=80,
                         expect={"STB0": [], "STB1": [37], "Q1": list(range(37, 53)), "Q0": [52]},
                         note="The bit d[16] leaves on both Q outputs."))
    ex.append(Experiment("20 bits with d0 = 1", drive=decoder_drive([(0, "1" * 20)]), run=80,
                         expect={"STB0": [], "STB1": [37], "Q1": list(range(37, 54)), "Q0": list(range(52, 56))},
                         note="d[16] and d[17] leave on both Q outputs, later bits on Q0 alone."))
    ex.append(Experiment("D without STB", drive={"D": list(range(0, 40))}, expect={"STB0": [], "STB1": [], "Q1": [], "Q0": list(range(36, 76))}, run=90,
                         note="Bits outside a word pass to Q0."))
    ex.append(Experiment("words 17 apart, both d0 = 1", drive={"STB": [0, 17, 200], "D": [0, 17] + list(range(100, 110)) + [200]}, run=260,
                         expect=decoder_model([0, 17, 200], [0, 17] + list(range(100, 110)) + [200], 260), window=(0, 260),
                         note="The reset of the first word and the set of the second fall together and count as one: the switch stays reversed, and the ten bits sent much later without a strobe leave on Q1 instead of Q0."))
    ex.append(Experiment("the reversed switch", drive={"STB": [0, 17], "D": [0, 17] + list(range(100, 110))}, expect={"Q0": [], "Q1": list(range(136, 146))}, window=(100, 200), run=200,
                         note="The same, in plain numbers."))
    ex.append(words_model("a long word before d0 = 1", [(0, "0" + "1" * 19), (20, "1"), (60, "0" + "1" * 19), (81, "1")],
                           note="20-bit words with d0 = 0. A strobe with d0 = 1 in the next generation (20) costs the last bit; one generation later (21) nothing is lost."))
    ex.append(Experiment("the last bit lost", drive=decoder_drive([(0, "0" + "1" * 19), (20, "1")]), expect={"Q0": list(range(37, 55))}, run=100, note="The bits sent at 1..19 should leave at 37..55; the last one is missing."))
    for i in range(3):
        stb, t = [], 0
        while t < 1500:
            stb.append(t)
            t += 7 + rng.randrange(0, (4, 12, 30)[i])
        ex.append(modelled(f"random streams {i + 1}", stb, ones(rand_bits(rng, 1550)), note="Strobes at random spacings of 7 generations and more, D a random bit every generation; compared with the model of the behaviour text."))
    ex.append(Experiment("strobes 3 apart damage the circuit", drive=decoder_drive([(0, "1"), (3, "1"), (200, "0")]), expect={"STB0": []}, run=280,
                         note="Two strobes with d0 = 1, 3 generations apart, build a wrong cell at (90, 314): the strobe of the word with d0 = 0 sent at 200 never leaves."))
    return IP(
        id="address-decoder", name="Serial address decoder, one stage", group="Serial address decoder",
        region=(60, 311, 113, 319), core=(87, 312, 108, 318),
        summary="Takes the first bit in time, d0, off a serial word and sends the rest of the word, with its strobe, to one of two output pairs that this bit selects. Stages connect in a tree, a stage an address bit.",
        ports=[Port("STB", "in", (86, 315), "strobe: a pulse in the generation of d0"),
               Port("D", "in", (86, 317), "the word's bits, d0 first, one a generation"),
               Port("STB0", "out", (109, 312), "strobe of the shortened word, when d0 = 0"),
               Port("Q0", "out", (109, 314), "d1, d2, .., when d0 = 0"),
               Port("STB1", "out", (109, 316), "strobe of the shortened word, when d0 = 1"),
               Port("Q1", "out", (109, 318), "d1, d2, .., when d0 = 1"),
               Port("KILL", "tap", (90, 314), "wire cell of STB0, destroyed and rebuilt when d0 = 1"),
               Port("SW0", "tap", (104, 315), "cell that exists while Q0 is blocked"),
               Port("SW1", "tap", (104, 317), "cell that exists while Q1 is blocked")],
        function="With STB(t) = 1 and b = D(t) = d0: STBb(t + 37) = 1 and Qb(t + 36 + i) = d[i] for 1 ≤ i < N, d[i] being the bit i generations after d0; the other pair stays 0. N ≤ 16 when b = 1.",
        truth=[["STB", "d0", "STB0", "Q0", "STB1", "Q1"], ["1", "0", "1", "d1, d2, ..", "0", "0"], ["1", "1", "0", "0", "1", "d1, d2, .."], ["0", "–", "0", "D", "0", "0"]],
        timing=[("latency STB → STB0, STB1", "37 generations", ""),
                ("latency D → Q0, Q1", "36 generations", "one less than STB: at the outputs the strobe is in the generation of d1, the first bit of the shortened word, as the next stage needs it"),
                ("bit period", "1 generation", ""),
                ("word length", "at most 16 bits, d0 included, when d0 = 1", "no limit when d0 = 0"),
                ("word period", "at least 18 generations after a word with d0 = 1", "after a word of N bits with d0 = 0: N generations, or N + 1 when the next d0 is 1")],
        operation=[
            "STB and D enter the confluent cells (87, 315) and (87, 317), which copy them. The confluent cell (88, 316) between them is the AND of the two: P = STB × d0. P is copied by (90, 316).",
            "STB0. STB goes around by (87, 314)..(89, 312) and reaches (89, 314) 11 generations after the input. If P = 1, the special transmission cell (90, 315) has destroyed the wire cell (90, 314) one generation before (at 10). The strobe then runs into the ground: it is the 1 of the construction code 10000 (first bit first) that builds an ordinary cell pointing forward, so the pulse is used up and the cell stands again at 16. If P = 0 the pulse passes and goes along row 312. The four zeros after the strobe are part of that code: no second strobe may come in them.",
            "STB1. P goes along row 313 and leaves through the crossing (107, 314).",
            "Switch pulses. A second copy of P crosses (94, 315) from west to east, returns west along row 314 and crosses it again from north to south. So P reaches the wire cell (100, 316) twice, 17 generations apart, by the way of (100, 315) and by the delay line (94, 316)..(99, 316). It crosses the line of D in (101, 316) and excites the special cells (103, 315) and (103, 317).",
            "Switch. An excited special cell builds an ordinary cell on ground and destroys an ordinary cell: each pulse toggles the two cells (104, 315) and (104, 317), of which exactly one exists. Each points at a confluent cell, (105, 315) in the path of Q0 and (105, 317) in the path of Q1. While the cell exists it is a second input that is never excited, and the confluent cell, an AND, blocks its path; while it is absent the path is open. At rest Q0 is open. The first pulse of P opens Q1 for 17 generations, the second puts the switch back.",
            "Stripping d0. The two paths of D reach the switch 29 (Q0) and 27 (Q1) generations after the input; the switch turns at 28. d0 = 1 therefore finds Q0 already blocked and Q1 not yet open, and is lost on both.",
        ],
        behaviour="""state: S = 0 (the switch), and shift registers of the inputs; all zero at rest
every generation t:
    P(t)     = STB(t) AND D(t)
    S(t)     = S(t-1) XOR (P(t-28) OR P(t-45))
    STB1(t)  = P(t-37)
    STB0(t)  = STB(t-37) AND NOT P(t-37) AND NOT P(t-35)
    Q0(t)    = D(t-36) AND NOT S(t-7)
    Q1(t)    = D(t-36) AND S(t-9)
precondition: two strobes are at least 7 generations apart (the text is exact for any D then).
The circuit is used as intended when in addition the strobe after one with D = 1 comes 18 generations
later at the earliest, and its word has at most 15 more bits.""",
        limits=["A word with d0 = 1 may have 16 bits. Bits d[16] and d[17] leave on both Q outputs, later ones on Q0.",
                "Words whose d0 is 1 exactly 17 generations apart leave the switch reversed for good. 18 generations are the smallest period that is safe for every word.",
                "Strobes less than 7 generations apart are not described by the behaviour text; two with d0 = 1 only 3 apart leave a wrong cell in the circuit and STB0 is dead from then on.",
                "D must be 0 outside a word: bits without a strobe pass to Q0."],
        notes=["An address of N bits takes N − 1 of these stages in a row and the final stage. The output of a stage is a valid input of the next: the strobe is in the generation of the first bit. An address of 3 bits, d0 d1 d2 in order of arrival, reaches the leaf of the tree that is found by going to branch d0 at the first stage, d1 at the second and d2 at the last, 90 generations after the strobe (37 + 37 + 16).",
               "The stage gives its bit no weight; the sender does. Sent LSB first, the first stage separates the even addresses from the odd ones, and the leaves, counted branch 0 before branch 1, are in bit-reversed order: 0, 4, 2, 6, 1, 5, 3, 7 for 3 bits. Sent MSB first, the first stage separates the lower half from the upper half, and the leaves are in the order 0, 1, 2, .., 7.",
               "The quiescent cells (84, 313) and (82, 319)..(84, 319) on the sheet touch no signal; they are not part of the circuit. What they mark is not known."],
        sheet="Box “THE SERIAL DECODER REV.3”; inputs “HEAD” and “F[0:N]”, outputs from north to south “HEAD×F[0]” and “F[1:N]×F[0]”, both with a bar over the last “F[0]” (NOT), then “HEAD×F[0]” and “F[1:N]×F[0]” without it; “NOTE: Input address should be passed in Little Endian bit order.”",
        findings=[Remark("The caption's “Little Endian bit order” is no property of the circuit. The first bit in time selects the branch, whatever its weight: a tree of stages works LSB first and MSB first alike, only the order of its outputs differs. MSB first puts them in counting order."),
                  Pitfall("Two strobes 3 generations apart, both with d0 = 1, damage the circuit for good: a wrong cell is built and STB0 never fires again."),
                  Pitfall("Two words with d0 = 1 exactly 17 generations apart leave the switch reversed for good, without a sign. Keep 18 or more."),
                  Pitfall("A word with d0 = 1 may have 16 bits at most, d0 included. Bits beyond that come out on the wrong output, Q0.")],
        experiments=ex)


def final_model(stb, d, run):
    H, D = set(stb), set(d)
    q0, qf, s = [], [], 0
    for t in range(run):
        u = (t - 16 in D) or (t - 17 in D)
        if t - 16 in H and not (u and not s):
            q0.append(t)
        if t - 16 in D:
            qf.append(t)
        s ^= u
    return {"STB0": q0, "Q1": qf}


def final_stage():
    rng = random.Random(2)
    pairs = [(h, f) for h in (0, 1) for f in (0, 1)]
    seq = [rng.choice(pairs) for _ in range(300)]
    stb = [2 * i for i, (h, _) in enumerate(seq) if h]
    d = [2 * i for i, (_, v) in enumerate(seq) if v]
    ex = [
        Experiment("truth table", drive={"STB": [20, 30], "D": [10, 30]}, expect={"STB0": [36], "Q1": [26, 46]}, run=64, show=True,
                   note="D alone at 10, STB alone at 20, both at 30."),
        Experiment("every other generation", drive={"STB": stb, "D": d}, run=660,
                   expect={"STB0": [t + 16 for t in stb if t not in set(d)], "Q1": [t + 16 for t in d]},
                   note="300 random pairs (STB, D), one every 2 generations: the plain function."),
        Experiment("the sheet's own signal", quiesce=False, expect={"STB0": [], "Q1": [17]}, run=50, note="STB and D both 1."),
        Experiment("two ones of D in a row", drive={"STB": [10, 30, 51], "D": [10, 11, 30, 50]}, expect={"STB0": [46], "Q1": [26, 27, 46, 66]}, run=90,
                   note="D = 1 at 10 and 11 leaves the switch cell standing. The next D then no longer blocks the strobe of its own generation (30, leaves at 46) but the one a generation later (D at 50, STB at 51)."),
    ]
    for i, p in enumerate((0.1, 0.5)):
        h, g = ones(rand_bits(rng, 1500)), ones(rand_bits(rng, 1500, p))
        ex.append(Experiment(f"random streams {i + 1}", drive={"STB": h, "D": g}, expect=final_model(h, g, 1540), run=1540, note="A random bit every generation on both inputs, compared with the model of the behaviour text."))
    return IP(
        id="address-decoder-final", name="Serial address decoder, final stage", group="Serial address decoder",
        region=(82, 359, 99, 363), core=(85, 360, 94, 362),
        summary="Decodes the last address bit: the strobe gated by NOT D is one select output, D itself, delayed, the other.",
        ports=[Port("STB", "in", (84, 360), "strobe, in the generation of the address bit"), Port("D", "in", (84, 362), "the last address bit"),
               Port("STB0", "out", (95, 360), "select output for the bit 0"), Port("Q1", "out", (95, 362), "select output for the bit 1: D itself"),
               Port("BLOCK", "tap", (91, 361), "cell that exists for one generation after each D")],
        function="STB0(t + 16) = STB(t) AND NOT D(t); Q1(t + 16) = D(t)",
        truth=[["STB", "D", "STB0", "Q1"], ["0", "0", "0", "0"], ["1", "0", "1", "0"], ["1", "1", "0", "1"], ["0", "1", "0", "1"]],
        timing=[("latency STB, D → STB0, Q1", "16 generations", ""), ("spacing of the ones of D", "at least 2 generations", "STB may be 1 in any generation")],
        operation=[
            "D goes along row 362 to Q1; its confluent cells there only add delay. The first one, (85, 362), sends a copy along row 361, and the second one, (87, 362), feeds the same row again one generation later: row 361 carries D(t) OR D(t − 1), two pulses for a single 1.",
            "The two pulses excite the special transmission cell (90, 361). The first builds an ordinary cell at (91, 361), the second destroys it in the next generation. During its one generation this cell is a second, unexcited input of the confluent cell (92, 361). STB arrives there at the same time by (92, 360), finds an AND with one input at 0, and is lost.",
            "Without D the confluent cell has STB as its only input and passes it to (93, 361) and row 360.",
        ],
        behaviour="""state: S = 0 (the cell (91, 361) stands), previous D
every generation t:
    U(t)       = D(t) OR D(t-1)
    STB0(t+16) = STB(t) AND NOT (U(t) AND NOT S)
    Q1(t+16)   = D(t)
    S          = S XOR U(t)          (after the line above)
With the ones of D at least 2 generations apart S is 0 whenever D is 1, and
STB0(t+16) = STB(t) AND NOT D(t). The text is exact for every input stream.""",
        limits=["A run of ones in D of even length leaves the cell (91, 361) standing; from then on a 1 in D blocks the strobe one generation after it instead of its own. In a decoder this cannot occur: the last stage gets one bit a word."],
        sheet="In the box “THE SERIAL DECODER REV.3”, captioned “FINAL STAGE”; inputs “HEAD” and “F”, outputs “HEAD×F” with a bar over the “F” (NOT) and “F”.",
        findings=[Pitfall("Q1 is not gated by the strobe: every 1 on D comes out on Q1, with or without a strobe."),
                  Pitfall("Two ones of D in consecutive generations leave the circuit in a wrong state: from then on STB0 is no longer blocked by the D of its own generation.")],
        experiments=ex)


# ------------------------------------------------------------------ serial equality comparator

def comparator_model(stb, a, b):
    differ = set(a) ^ set(b)
    return {"STB_OUT": [t + 38 for t in stb], "EQ": [t + 38 for t in stb if not any(t + i in differ for i in range(8))]}


def comparator():
    rng = random.Random(3)

    def words(name, pairs, period=8, **kw):
        stb = [i * period for i in range(len(pairs))]
        a = [t + i for t, (x, _) in zip(stb, pairs) for i in range(8) if x[i] == "1"]
        b = [t + i for t, (_, y) in zip(stb, pairs) for i in range(8) if y[i] == "1"]
        return Experiment(name, drive={"STB_IN": stb, "A": a, "B": b}, run=stb[-1] + 60,
                          expect={"STB_OUT": [t + 38 for t in stb], "EQ": [t + 38 for t, (x, y) in zip(stb, pairs) if x == y]}, **kw)

    flip = lambda w, i: w[:i] + ("0" if w[i] == "1" else "1") + w[i + 1:]
    every = [f"{v:08b}" for v in range(256)]
    ex = [
        Experiment("the sheet's own signal", quiesce=False, run=64, show=True, also=["STB_IN", "A", "B"], expect={"STB_OUT": [38, 46], "EQ": [46]},
                   note="Two words back to back: the first pair differs in its last bit, the second is equal."),
        words("one pair equal, one not", [("10110100", "10110100"), ("10110100", "10010100")], show=True, note="The second pair differs in its third bit."),
        words("one word in both orders", [("10110100", "00101101"), ("00101101", "00101101")], note="A word against its own reversal, then against itself: only the second pair is equal. Both inputs must use the same bit order."),
        Experiment("the strobe in the wrong generation", drive={"STB_IN": [9, 10, 11, 17], "A": [10, 12, 13, 15, 18], "B": [9, 10, 12, 13, 15]}, run=80, expect={"STB_OUT": [47, 48, 49, 55], "EQ": [48]},
                   note="Two equal words 10110100 (in order of arrival) at 10..17; A and B differ in the generations before and after, 9 and 18. The strobe at 10, with d0, gives a match; strobes one early, one late and with the last bit do not."),
        words("every word against itself", [(w, w) for w in every], note="256 words, one every 8 generations, the first at generation 0 from rest."),
    ]
    for i in range(8):
        ex.append(words(f"every word, bit {i} wrong", [p for w in every for p in ((w, flip(w, i)), (w, w))][:512], note=f"Each of the 256 words against itself with the bit sent {i} generations after STB_IN inverted, in turn with an equal pair."))
    a = rand_bits(rng, 2000)
    b = "".join(flip(c, 0) if rng.random() < 0.08 else c for c in a)
    m = comparator_model(list(range(1990)), ones(a), ones(b))
    ex.append(Experiment("STB_IN at 1 throughout", drive={"STB_IN": list(range(1990)), "A": ones(a), "B": ones(b)}, expect=m, run=2040,
                         note="A sliding comparison: every generation begins a word of its own."))
    c = ones(rand_bits(rng, 1990, 0.3))
    ex.append(Experiment("random streams", drive={"STB_IN": c, "A": ones(a), "B": ones(b)}, expect=comparator_model(c, ones(a), ones(b)), run=2040, note="STB_IN at random generations."))
    return IP(
        id="serial-comparator", name="Serial equality comparator", group="Serial equality comparator",
        region=(200, 299, 242, 305), core=(217, 300, 235, 304),
        summary="Tells whether two serial words of 8 bits are equal; a strobe in the generation of their first bits, d0, asks for the answer.",
        ports=[Port("STB_IN", "in", (216, 300), "strobe: a pulse in the generation of d0 of both words"), Port("A", "in", (216, 302), "word A, d0 first, a bit a generation"), Port("B", "in", (216, 304), "word B, d0 first, a bit a generation"),
               Port("STB_OUT", "out", (236, 301), "the strobe, delayed: says when EQ is valid"), Port("EQ", "out", (236, 303), "1 when the words are equal")],
        function="STB_OUT(t + 38) = STB_IN(t); EQ(t + 38) = STB_IN(t) AND (A(t + i) = B(t + i) for all i in 0..7)",
        timing=[("latency STB_IN → STB_OUT, EQ", "38 generations", "31 after the last bits of the words"), ("word length", "8 bits", ""), ("word period", "8 generations back to back", "STB_IN may be 1 in any generation, also in consecutive ones: words may overlap")],
        operation=[
            "A and B meet in the confluent cell (220, 303) from the north and the south, with cells that point away on its two other sides: Hutton32b's XNOR. Its output F is 1 in each generation in which the two bits agree; the west side ends in the stub (219, 303), (218, 303).",
            "Three stages follow, each a confluent cell that copies the stream onto two ways of different length and a confluent cell that is the AND of both. (222, 303) → (224, 303): lengths differ by 1 generation, G1 = F(t) × F(t − 1). (224, 303) → (228, 303) with (226, 303) as the fork: by 2, G2 = G1(t) × G1(t − 2). (228, 303) → (232, 303) with (230, 303) as the fork: by 4, G3 = G2(t) × G2(t − 4). G3 is 1 when the last 8 pairs of bits agree. Doubling needs log2 of the word's length in stages.",
            "STB_IN runs through a folded delay line in rows 300 and 301 so that it reaches the confluent cell (234, 303) together with the G3 of its word, and gates it. A copy leaves as STB_OUT.",
        ],
        behaviour="""state: none but shift registers of the inputs (a pipeline); all zero at rest
every generation t:
    E(t)          = NOT (A(t) XOR B(t))
    STB_OUT(t+38) = STB_IN(t)
    EQ(t+38)      = STB_IN(t) AND E(t) AND E(t+1) AND ... AND E(t+7)
or, causal:  EQ(t) = STB_IN(t-38) AND E(t-38) AND ... AND E(t-31)
The text is exact for every input stream, from generation 0 after rest on.""",
        limits=["The word length is fixed by the three delays. Bits after the eighth are not looked at."],
        notes=["The circuit gives the bits no weight: LSB first and MSB first work alike, as long as both words use the same order."],
        sheet="Box “SERIAL COMPARATOR”; inputs “CLK”, “A”, “B”, outputs “CLK” and “A=B”; the formulas “A = A(t)”, “B = B(t)”, “F(t) = A⊙B”, “G1 = F(t)×F(t-1)”, “G2 = G1(t)×G1(t-2)”, “G3 = G2(t)×G2(t-4)”, “G3 → A(t-n) = B(t-n), n∈[0, 8)”.",
        findings=[Pitfall("The input captioned “CLK” is a strobe, not a clock: one pulse a word, in the generation of the first bits. A generation early or late, a bit of the neighbouring words is compared in place of one of the words' own, and equal words can count as different."),
                  Remark("The circuit tests equality only. It does not say which word is larger.")],
        experiments=ex)


# --------------------------------------------------------------------------- sequence detectors

SEQUENCE = "10110111"       # in order of arrival


def matches(s, sequence=SEQUENCE):
    return [i for i in range(len(s) - len(sequence) + 1) if s[i:i + len(sequence)] == sequence]


def detector_experiments(lat, rng, demo):
    def stream(name, s, **kw):
        return Experiment(name, drive={"D": ones(s)}, expect={"Y": [i + lat for i in matches(s)]}, run=len(s) + lat + 20, **kw)
    near = [SEQUENCE] + [SEQUENCE[:i] + ("0" if SEQUENCE[i] == "1" else "1") + SEQUENCE[i + 1:] for i in range(8)]
    return [
        demo,
        stream("the sequence and its neighbours", "".join(w + "0" * 8 for w in near), show=True, note="The sequence, then the eight words that differ from it in one bit, 8 zeros after each."),
        stream("every word of 8 bits", de_bruijn(8), note="A sequence of 263 bits in which each of the 256 words occurs once."),
        stream("the reversed sequence", "0" * 8 + SEQUENCE[::-1] + "0" * 8 + SEQUENCE + "0" * 8, note="11101101 in order of arrival from generation 8 on, then 10110111 from 24 on: only the second is detected."),
        stream("the sequence back to back", SEQUENCE * 12, note="A match every 8 generations."),
        stream("random stream", rand_bits(rng, 3000), note="3000 random bits, overlapping words included."),
        Experiment("ones throughout", drive={"D": list(range(200))}, expect={"Y": []}, run=260),
        Experiment("at rest", expect={"Y": []}, run=200, note="No input: the spurious ones of the filling inverters cause no match."),
    ]


DETECTOR_BEHAVIOUR = """state: none but a shift register of the input (a pipeline); all zero at rest
sequence p[0..7] = 1 0 1 1 0 1 1 1, p[0] is the bit that arrives first
every generation t:
    Y(t) = AND over i = 0..7 of (D(t-{lat}+i) == p[i])
The text is exact for every input stream, from generation 0 after rest on."""


def linear_detector():
    lat = 55
    ex = detector_experiments(lat, random.Random(4), Experiment(
        "the sheet's own signal", quiesce=False, expect={"D": [2, 4, 5, 7, 8, 9], "Y": [2 + lat]}, run=90, note="The word drawn in the input wire."))
    other = "11110111"
    s = de_bruijn(8)
    ex.append(Experiment("another sequence", drive={"D": ones(s)}, sets=[(205, 429, 0), (205, 427, 12)], expect={"Y": [i + lat for i in matches(s, other)]}, run=len(s) + lat + 20,
                         note="The tap of bit 1 moved from the lower rail, (205, 429), to the upper one, (205, 427): the circuit detects 11110111."))
    return IP(
        id="sequence-detector-linear", name="Sequence detector, linear, 8 bits", group="Sequence detector",
        region=(186, 425, 237, 431), core=(197, 426, 229, 430),
        summary="Fires when 8 consecutive bits of a stream are 1 0 1 1 0 1 1 1 in order of arrival. A chain of ANDs along two rails, one with the stream and one with its inverse; the sequence is where the taps are.",
        ports=[Port("D", "in", (197, 428), "the stream, a bit a generation"), Port("Y", "out", (230, 428), "1 when the word matched")],
        function="Y(t + 55) = 1 exactly when D(t) .. D(t + 7) = 1 0 1 1 0 1 1 1 (the bit at t arrives first)",
        timing=[("latency, first bit of the word → Y", f"{lat} generations", "48 after the last bit"), ("bit period", "1 generation", "words may overlap; every generation is examined")],
        operation=[
            "The confluent cell (198, 428) copies D onto the upper rail, row 426, and into the NOT made of the confluent cell (199, 429), whose output (200, 429) feeds the lower rail, row 430. Both rails have a confluent cell every 4 cells, at x = 201, 205, .., 229: 5 generations from tap to tap.",
            "The middle row 428 has a confluent cell every 2 cells: 6 generations from tap to tap. At each tap one of the rails points at the confluent cell of the middle row, which is the AND of what came along the row and the rail. The middle row is one generation slower a tap, so the next tap meets the next bit of the stream.",
            "The taps, from west to east, are the sequence in order of arrival: from the upper rail (a 1) at x = 201, 209, 213, 221, 225, 229, from the lower rail (a 0) at x = 205 and 217.",
        ],
        behaviour=DETECTOR_BEHAVIOUR.format(lat=lat),
        limits=["The sequence is fixed by the cells: a tap in row 427 stands for a 1, one in row 429 for a 0. Moving a tap to the other rail changes the bit.", "Length and latency grow in proportion to the sequence: 4 cells and 6 generations a bit."],
        sheet="In the box “SERIAL PATTERN DETECTOR”, captioned “LINEAR”; no port captions.",
        findings=[Remark("Read from west to east, the word drawn in the input wire is 1 1 1 0 1 1 0 1. That is the reverse of the sequence detected: on a wire that runs east the easternmost cell arrives first, and the sequence is 1 0 1 1 0 1 1 1 in order of arrival.")],
        experiments=ex)


def tree_detector():
    lat = 42
    ex = detector_experiments(lat, random.Random(5), Experiment(
        "the sheet's own signal", quiesce=False, expect={"D": [1, 3, 4, 6, 7, 8], "Y": [1 + lat]}, run=90, note="The word drawn in the input wire."))
    return IP(
        id="sequence-detector-tree", name="Sequence detector, tree, 8 bits", group="Sequence detector",
        region=(197, 488, 226, 501), core=(207, 489, 221, 500),
        summary="Fires when 8 consecutive bits of a stream are 1 0 1 1 0 1 1 1 in order of arrival. Three detectors of two bits are each used at two places of the word, and their results are ANDed in a tree.",
        ports=[Port("D", "in", (206, 495), "the stream, a bit a generation"), Port("Y", "out", (222, 495), "1 when the word matched")],
        function="Y(t + 42) = 1 exactly when D(t) .. D(t + 7) = 1 0 1 1 0 1 1 1 (the bit at t arrives first)",
        timing=[("latency, first bit of the word → Y", f"{lat} generations", "35 after the last bit"), ("bit period", "1 generation", "words may overlap; every generation is examined")],
        operation=[
            "The confluent cell (207, 495) copies D onto three detectors of two consecutive bits: 01 in rows 489..492, 10 in rows 493..496, 11 in rows 498..500. The same circuits stand alone at x = 185..198, y = 463..479.",
            "Each detector's result is copied onto two ways of different length that meet in an AND, so it is asked for at two places of the word. The 01 result forks in (215, 490) and meets in (217, 490), 3 generations apart: bits 1, 2 and 4, 5. The 10 result forks in (215, 495) and meets in (217, 495), 3 apart: bits 0, 1 and 3, 4. The 11 result forks in (215, 499) and meets in (217, 499), 4 apart: bits 2, 3 and 6, 7. Together the six pairs cover all 8 bits, some twice.",
            "The confluent cell (219, 491) is the AND of the 01 and the 10 branch, (221, 495) that of this and the 11 branch.",
        ],
        behaviour=DETECTOR_BEHAVIOUR.format(lat=lat),
        limits=["The sequence is fixed by the cells: by the choice of the detectors of two bits and of the delays."],
        notes=["The same function as the linear detector, 13 generations faster and 15 cells long instead of 33."],
        sheet="In the box “SERIAL PATTERN DETECTOR”, captioned “CONVOLUTION TREE”; no port captions. A drawing beside it shows the word in the input wire, brackets that join its bits 0 and 3, 1 and 4, 2 and 6, where the pairs begin, and four “×” for the ANDs.",
        findings=[Remark("The caption “CONVOLUTION TREE” is wrong: nothing is summed or weighted. The circuit is a tree of ANDs over detectors of two bits, with the same function as the linear detector."),
                  Remark("Read from west to east, the word drawn in the input wire is 1 1 1 0 1 1 0 1. That is the reverse of the sequence detected: on a wire that runs east the easternmost cell arrives first, and the sequence is 1 0 1 1 0 1 1 1 in order of arrival.")],
        experiments=ex)


def pair_detectors():
    rows = [("00", 464, 15), ("01", 469, 14), ("10", 474, 15), ("11", 478, 12)]
    rng = random.Random(6)
    s = rand_bits(rng, 1000)

    def expect(s, run):
        w = {}
        for p, _, lat in rows:
            # (the stream is 0 before its first bit and after its end; Y00 begins with the pair 0, 1)
            x = "0" + s + "0" * run
            w["Y" + p] = [t for t in range(run) if t - lat >= (0 if p == "00" else -1) and x[t - lat + 1:t - lat + 3] == p]
        return w
    drive = lambda s: {"D" + p: ones(s) for p, _, _ in rows}
    demo = "0011010"
    return IP(
        id="sequence-detector-pairs", name="Sequence detectors, 2 bits", group="Sequence detector",
        region=(184, 462, 198, 480),
        summary="Four small circuits, the elements of the sequence detector's tree: each fires when two consecutive bits of a stream are 00, 01, 10 or 11, the bit that arrives first written first.",
        ports=[q for p, y, _ in rows for q in (Port("D" + p, "in", (187, y), f"stream of the detector of {p}"), Port("Y" + p, "out", (194, y), f"1 when {p[0]}, then {p[1]} arrived"))],
        function="; ".join(f"Y{p}(t + {lat}) = {'' if p[0] == '1' else 'NOT '}D(t) AND {'' if p[1] == '1' else 'NOT '}D(t + 1)" for p, _, lat in rows),
        timing=[(f"latency, first bit → Y{p}", f"{lat} generations", f"{lat - 1} after the second bit") for p, _, lat in rows] + [("bit period", "1 generation", "every generation is examined")],
        operation=[
            "All four are an AND of the stream with itself, one way one generation longer than the other, with inverters where a 0 is asked for.",
            "00 (rows 463..465): the confluent cell (188, 464) is a NOT, its second input (189, 464) undriven. (191, 464) copies the inverse onto the way over (192, 463), a confluent cell and so one generation longer, and the way of plain wire in row 465; (193, 464) is the AND.",
            "01 (rows 467..470): (189, 469) copies the stream into the NOT (190, 468) and onto the plain way in row 470. The way through the NOT is one generation longer; (193, 468) is the AND.",
            "10 (rows 472..475): as 01, with two more confluent cells, (191, 475) and (193, 475), in the plain way, which make it the longer one by a generation; (193, 473) is the AND.",
            "11 (rows 477..479): (191, 478) copies the stream onto the way over the confluent cell (192, 477) and the plain way in row 479; (193, 478) is the AND.",
        ],
        behaviour="""state: none but shift registers of the inputs (pipelines); all zero at rest
every generation t (four independent circuits):
    Y00(t) = NOT D00(t-15) AND NOT D00(t-14)      for t >= 15, else 0
    Y01(t) = NOT D01(t-14) AND     D01(t-13)
    Y10(t) =     D10(t-15) AND NOT D10(t-14)
    Y11(t) =     D11(t-12) AND     D11(t-11)
t counts from rest, inputs before generation 0 count as 0. Only Y00 needs the start-up condition:
its inverter gives no ones for the time before generation 0.""",
        limits=["Y00 is 1 every generation while the input is 0; from rest it begins at generation 15."],
        sheet="In the box “SERIAL PATTERN DETECTOR”, left part of “CONVOLUTION TREE”; the four circuits are captioned “0 0”, “0 1”, “1 0”, “1 1” from north to south.",
        findings=[Remark("The detector of 00 fires on an idle line: with no input Y00 is 1 in every generation, from 15 generations after rest on.")],
        experiments=[
            Experiment("every pair", drive={k: [t + 16 for t in v] for k, v in drive(demo).items()}, expect=expect("0" * 16 + demo, 48), run=48, show=True, note="0011010 in order of arrival, from generation 16 on, on all four inputs."),
            Experiment("random stream", drive=drive(s), expect=expect(s, 1020), run=1020, note="1000 random bits from generation 0 on."),
            Experiment("a one at generation 0", drive=drive("1"), expect=expect("1", 32), run=32, note="From rest: the 1 follows a 0 for the detector of 01, which fires at 13."),
        ],
        core=(188, 463, 193, 479))


# ----------------------------------------------------------------------- time-interval counter

def counter_model(start, stop, run):
    C1, C2 = set(start), set(stop)
    g, c = 0, [0] * 5
    gh, bh, ch = {}, [{} for _ in range(5)], [{} for _ in range(5)]
    for t in range(run):
        gh[t] = g
        g ^= (t - 3 in C1) or (t - 4 in C2)
        for k in range(5):
            ch[k][t] = c[k]
            if k == 0:
                bh[k][t] = gh.get(t - 12, 0)
            else:
                bh[k][t] = bh[k - 1].get(t - 12, 0) and not ch[k - 1].get(t - 12, 0)
        for k in range(5):
            c[k] ^= bool(bh[k][t] or (t - 28 - 12 * k in C2 and ch[k].get(t - 9, 0)))
    q = [t for t in range(run) if any(t - 78 - k in C2 and not ch[k].get(t - 61 + 11 * k, 0) for k in range(5))]
    return {"STB": [t + 78 for t in sorted(C2) if t + 78 < run], "Q": q}


def counter_drive(intervals, gap, t0=0):
    """START and STOP of measurements in a row, the next START `gap` generations after a STOP."""
    c1, c2, t = [], [], t0
    for d in intervals:
        c1.append(t)
        c2.append(t + d)
        t += d + gap
    return c1, c2


def counter_ideal(c1, c2):
    return {"STB": [t + 78 for t in c2], "Q": sorted(b + 78 + i for a, b in zip(c1, c2) for i in range(5) if (b - a) >> i & 1)}


def interval_counter():
    rng = random.Random(7)

    def valid(name, intervals, gap, t0=0, **kw):
        c1, c2 = counter_drive(intervals, gap, t0)
        return Experiment(name, drive={"START": c1, "STOP": c2}, expect=counter_ideal(c1, c2), run=c2[-1] + 100, **kw)

    def modelled(name, c1, c2, **kw):
        run = max(c1 + c2) + 100
        return Experiment(name, drive={"START": c1, "STOP": c2}, expect=counter_model(c1, c2, run), run=run, **kw)

    shuffled = list(range(32)) * 3
    rng.shuffle(shuffled)
    ex = [
        Experiment("the sheet's own signal", quiesce=False, expect={"START": [1], "STOP": [32], "STB": [110], "Q": [110, 111, 112, 113, 114]}, run=140, note="An interval of 31 generations: 11111."),
        valid("an interval of 13", [13], 13, 4, show=True, note="13 = 8 + 4 + 1 leaves as 1 0 1 1 0 in order of time, LSB first: ones at 0, 2 and 3 generations after the strobe. MSB first it would be 0 1 1 0 1."),
        valid("every interval 0..31", range(32), 13, note="Measurements in a row, the next START 13 generations after the last STOP."),
        valid("intervals in random order", shuffled, 13, note="Each interval 0..31 three times, 13 generations between measurements."),
        valid("the pause after a measurement", [21] * 30, 13, note="30 measurements of 21."),
        Experiment("intervals from 32 on", drive=dict(zip(("START", "STOP"), counter_drive(range(32, 100), 13))),
                   expect=counter_ideal(*[c for c in counter_drive(range(32, 100), 13)]), run=counter_drive(range(32, 100), 13)[1][-1] + 100,
                   note="The result is the interval modulo 32, and the counter is ready again as after a short one."),
        Experiment("a pause of 12", drive={"START": [0, 13], "STOP": [1, 35]}, expect={"STB": [79, 113], "Q": [79, 115, 117]}, run=160,
                   note="Intervals 1 and 22, the second START 12 generations after the first STOP: the second result is 20 instead of 22."),
    ]
    for g in (1, 2, 6, 12):
        ex.append(Experiment(f"STOP before START by {g}", drive={"STOP": [0], "START": [g]}, expect={"STB": [78], "Q": [78, 79, 80, 81, 82]}, run=200, note="The result is 31."))
    c1, c2 = [20, 200], [0, 213]
    ex.append(Experiment("after STOP before START", drive={"START": c1, "STOP": c2}, expect={"STB": [78, 291], "Q": [78, 79, 80, 81, 82, 292, 294]}, run=330,
                         note="STOP comes 20 generations before START; the interval of 13 measured 180 generations later still gives a wrong result, 10."))
    ex.append(Experiment("STOP without START", drive={"START": [160], "STOP": [0, 173]}, expect={"STB": [78, 251], "Q": [78, 79, 80, 81, 82, 254]}, run=300,
                         note="A STOP alone gives 31. The interval of 13 measured 160 generations later gives 8."))
    for i in range(4):
        a, b, t = [], [], 0
        while t < 1500:
            if i < 2:
                d = rng.randrange(0, 40)
                a.append(t)
                b.append(t + d)
                t += d + rng.randrange(1, 20)
            else:
                (a if rng.random() < 0.5 else b).append(t)
                t += rng.randrange(1, 40)
        ex.append(modelled(f"random pulses {i + 1}", a, b, note=("Intervals 0..39 with pauses of 1..19 generations" if i < 2 else "START and STOP in random order") + ", outside the valid range too; compared with the model of the behaviour text."))
    return IP(
        id="interval-counter", name="Time-interval counter, 5 bits", group="Time-interval counter",
        region=(274, 426, 357, 437), core=(308, 427, 342, 436),
        summary="Measures the time from a pulse on START to a pulse on STOP in generations and sends it as a serial number of 5 bits, LSB first, with a strobe in the generation of its first bit.",
        ports=[Port("START", "in", (307, 428), "start"), Port("STOP", "in", (307, 430), "stop, and start of the read-out"),
               Port("STB", "out", (343, 428), "strobe: a pulse in the generation of the first bit of Q"), Port("Q", "out", (343, 430), "the interval, unsigned, 5 bits, LSB first"),
               Port("GATE", "tap", (310, 429), "cell that exists while the interval runs")],
        function="With START at a and STOP at b ≥ a: STB(b + 78) = 1 and Q(b + 78 + i) = bit i (weight 2^i) of (b − a) mod 32, i = 0..4: LSB first",
        timing=[("latency STOP → STB and bit 0", "78 generations", ""), ("interval", "0 .. 31 generations", "longer ones are given modulo 32"), ("pause, STOP → next START", "at least 13 generations", "the interval itself does not count: the pause starts at STOP"), ("bit period of Q", "1 generation", "")],
        operation=[
            "Gate. START passes the crossing (308, 428) and excites the special cells (309, 428), (309, 429); STOP reaches (309, 429) by (309, 430), one generation later than START would. Each pulse of (309, 429) toggles the ordinary cell (310, 429): built on ground, destroyed when it stands. It stands for b − a + 1 generations.",
            "Burst. The confluent cell (311, 429) has the undriven cell (312, 429) on its east. While (310, 429) stands opposite, the cell is in the XNOR arrangement with two inputs at 0 and is excited every generation. The interval d becomes a burst of d + 1 consecutive ones. They leave by (311, 428) and (311, 430).",
            "Counter. Five equal stages, 6 cells apart, each halve the number of pulses. In the first, every pulse excites the special cells (316, 428), (316, 430), (317, 430), which toggle the cells (317, 428), (315, 430) and (317, 431). A pulse passes the confluent cell (318, 428) to the next stage only when (317, 428) is absent, that is every second one, beginning with the first: from n pulses, n / 2 rounded up go on. With n = d + 1 the next stage gets (d div 2) + 1, the same coding of the halved number. The toggle stands afterwards when n is odd, when bit 0 of d is 0.",
            "Read-out and clear. STOP also starts a pulse along rows 432..436 that visits the stages 12 generations apart, behind the count. At a stage it passes the confluent cell (317, 432) when (317, 431) is absent: the bit is 1 and joins the output line in row 436. When the toggle stands, (315, 430) is absent and a copy of the pulse passes (314, 430) and toggles the stage once more: it is clear again. The output line takes 11 generations a stage (6 cells and a detour over a confluent cell, as (320, 434)), so a bit found 12 generations later leaves one generation later: the bits come out in consecutive generations.",
        ],
        behaviour="""state: G = 0 (the gate), C[0..4] = 0 (the toggles), and shift registers; all zero at rest
every generation t (X(t) is the value in generation t, an assignment to X(t+1) the next one):
    G(t+1)    = G(t) XOR (START(t-3) OR STOP(t-4))
    B[0](t)   = G(t-12)
    B[k](t)   = B[k-1](t-12) AND NOT C[k-1](t-12)                    k = 1..4
    R[k](t)   = STOP(t-28-12k) AND C[k](t-9)                         k = 0..4
    C[k](t+1) = C[k](t) XOR (B[k](t) OR R[k](t))                     k = 0..4
    STB(t)    = STOP(t-78)
    Q(t)      = OR over k = 0..4 of (STOP(t-78-k) AND NOT C[k](t-61+11k))
In the valid range (START at a, STOP at b, b - a >= 0, next START at b + 13 or later):
    STB(b+78) = 1,  Q(b+78+i) = bit i of ((b - a) mod 32),  i = 0..4,  both 0 otherwise.
The first text also gives the results outside the valid range.""",
        limits=["START must not come 1..12 generations after STOP: the stages are not clear yet. The result of the next measurement can be wrong.",
                "Each START needs its STOP and the other way round, START first or both together. A STOP without a START gives 31 and starts a burst; the circuit has no reset, and later results can be wrong."],
        notes=["The cell (309, 427) is toggled by every STOP, through the crossing (308, 428). Nothing depends on it."],
        sheet="Box “TIME COUNTER”; inputs “CLK1”, “CLK2”, outputs “CLK” and “TIME: u5 BE” (unsigned, 5 bits, big endian); “Valid for CLK2-CLK1 < 32f, CLK1-CLK2 > 12f”, where “f” is a generation.",
        findings=[Pitfall("The caption's “u5 BE” promises the most significant bit first. That is wrong: the number leaves LSB first. An interval of 13 comes out as 1 0 1 1 0 in order of time."),
                  Pitfall("A STOP without a START, or before it, gives 31 and can leave the counter in a wrong state: later intervals are then measured wrong, and there is no reset."),
                  Pitfall("A START 1 to 12 generations after a STOP can falsify the next result without a sign. Keep 13 or more."),
                  Pitfall("An interval of 32 or more is given modulo 32, without an overflow signal.")],
        experiments=ex)


def extra_checks():
    """A tree of two decoder stages and the final stage, for addresses of 3 bits: every circuit is
    stepped by GHL, the outputs of one drive the inputs of the next. The bits in order of arrival
    name the leaf, 90 generations after the strobe."""
    import ip as I
    stage, last = decoder(), final_stage()
    words = [f"{v:03b}" for v in range(8)]                 # in order of arrival
    d = decoder_drive([(i * 18, w) for i, w in enumerate(words)])
    n = 8 * 18 + 120

    def step(circuit, d):
        return I.run(circuit, Experiment("tree", drive=d, expect={p.name: [] for p in circuit.ports if p.kind == "out"}, run=n))
    leaves = {}
    first = step(stage, d)
    for a in "01":
        second = step(stage, {"STB": first["STB" + a], "D": first["Q" + a]})
        for b in "01":
            third = step(last, {"STB": second["STB" + b], "D": second["Q" + b]})
            leaves[a + b + "0"], leaves[a + b + "1"] = third["STB0"], third["Q1"]
    for i, w in enumerate(words):
        assert leaves[w] == [i * 18 + 90], f"address decoder tree: leaf {w} fired at {leaves[w]}, expected {[i * 18 + 90]}"


def ips():
    return [decoder(), final_stage(), comparator(), linear_detector(), tree_detector(), pair_detectors(), interval_counter()]
