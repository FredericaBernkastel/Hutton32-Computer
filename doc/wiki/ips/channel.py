"""Serial frames: the frame format, SERIALISER, DESERIALISER, WORD SPLITTER, SYNCHRONISER, ROM
(boxes x 0..250 y 86..275, x 252..332 y 121..228, x 334..427 y 121..186, x 334..406 y 188..253)."""
import random

import sheet as S
from ip import IP, Port, Experiment, Pitfall, Remark, at

N = 8                                              # data bits of the serialiser and deserialiser


def frame(data, t0):
    """The generations of a frame's ones: start bit at t0, two guard bits, then the data, d0 first."""
    return at("100" + data, t0)


def union(lists):
    return sorted({t for ts in lists for t in ts})


# ------------------------------------------------------------------ frame, serialiser, deserialiser
SER8 = (63, 106, 125, 128)
DES8 = (126, 106, 187, 128)
BOTH = (63, 106, 187, 128)
GROUP = "Serial frames"
SER_LAT, DES_LAT = 20, 91
WORD = "10110001"                                  # d0 .. d7; reversed it is another word
PLACE = {0: ", the northernmost data wire: d0, the first in time", 7: ", the southernmost: d7, the last in time"}
SER_IN = [Port("STB", "in", (76, 106), "strobe, in the generation of the word; becomes the start bit")] + [
    Port(f"D{k}", "in", (76, 108 + 2 * k), "data bit d%d%s" % (k, PLACE.get(k, ""))) for k in range(N)]
DES_OUT = [Port("STB", "out", (179, 106), "strobe: D0 .. D7 hold a word in this generation")] + [
    Port(f"D{k}", "out", (179, 108 + 2 * k), "data bit d%d%s" % (k, PLACE.get(k, ""))) for k in range(N)]
BOX = "Box “MULTIPLEXER”, “DEMULTIPLEXER”, “CHANNEL PACKET SPECIFICATION”"


def word_in(w, t):
    """The serialiser's cells driven for the word w = d0 .. d7 in generation t."""
    return {(76, 106): [t], **{(76, 108 + 2 * k): [t] for k in range(N) if w[k] == "1"}}


def word_out(frames, lat=DES_LAT):
    """What the deserialiser's nine outputs must show for frames [(generation of the start bit, data)]."""
    exp = {"STB": sorted(t + lat for t, _ in frames)}
    for k in range(N):
        exp[f"D{k}"] = sorted(t + lat for t, w in frames if w[k] == "1")
    return exp


def words(period, t0=20):
    return [(t0 + period * v, f"{v:08b}") for v in range(256)]


def random_frames(seed, n, first, spacing):
    rng, t, out = random.Random(seed), first, []
    for _ in range(n):
        out.append((t, f"{rng.randrange(256):08b}"))
        t += spacing(rng)
    return out


def des_ex(name, frames, note="", **kw):
    return Experiment(name, drive={"IN": union(frame(w, t) for t, w in frames)}, expect=word_out(frames),
                      run=kw.pop("run", frames[-1][0] + 140), quiesce=False, note=note, **kw)


def guard_ex(guard, stb, what, inp="IN", out="STB"):
    """A frame with ones in its guard bits, then correct ones 60 and 90 generations later."""
    return Experiment(f"guard bits {guard}", drive={inp: at("1" + guard + "0" * 8, 20) + frame("11111111", 80) + frame(WORD, 110)},
                      expect={out: stb}, run=260, quiesce=False, load=DES8,
                      note=f"The two bits after the start bit are {guard}; correct frames follow 60 and 90 generations later. {what}")


def mirrored_serialiser():
    """The serialiser's data part (x 63..84, y 108..122) mirrored about its middle row y = 115."""
    g, flip, out = S.read_rle(), {10: 12, 12: 10}, []
    for y in range(108, 123):
        for x in range(63, 85):
            s = int(g[230 - y, x])
            s = s - 4 if 13 <= s <= 16 else s
            out.append((x, y, flip.get(s, s)))
    return out


def on_wire(y, data, start, step, g):
    """The cells of the wire on row y at one generation g: the start bit at x = start, each later bit `step` further."""
    return dict(expect={(start + step * i, y): [g] if v == "1" else [] for i, v in enumerate("100" + data)}, window=(g, g + 1), run=g + 1)


def frame_ip():
    y = AY + 3
    return IP(
        id="frame", name="Serial frame format", group=GROUP, region=BOTH,
        summary="The format of a word on one wire: a start bit 1, two guard bits 0, then N data bits, d0 first, a bit a generation.",
        ports=[Port("LINE", "tap", (86, 115), "the wire behind the serialiser"), Port("LINE'", "tap", (137, 115), "the same wire, 51 cells on, before the deserialiser")],
        function="LINE(t0) = 1; LINE(t0 + 1) = LINE(t0 + 2) = 0; LINE(t0 + 3 + k) = d[k] for k = 0 .. N - 1",
        truth=[["generation", "bit", "value"], ["t0", "start bit", "1"], ["t0 + 1, t0 + 2", "guard bits", "0, 0"],
               ["t0 + 3 + k", "data bit d[k], k = 0 .. N - 1", "data"], ["t0 + 11 or later", "start bit of the next frame (N = 8)", "1"]],
        timing=[("bit period", "1 generation", ""), ("length", "N + 3 generations", "11 for N = 8"),
                ("frame period", "11 generations or more for N = 8", "frames may follow each other without a pause"),
                ("idle line", "0", "any number of zeros between frames")],
        operation=[
            "The order of the bits is their order in time. In generation t0 a cell of the wire carries the start bit, in t0 + 3 it carries d0, in t0 + 2 + N the last data bit. This holds at every cell of the wire and does not depend on the way the wire runs.",
            "Start-bit synchronisation. The receiver takes its timing from the start bit, as in asynchronous serial links; no clock is sent. Beside a parallel word the same event is a strobe on a wire of its own, STB, a pulse in the generation in which the word is valid. The serialiser turns its strobe into the start bit, the deserialiser makes a strobe of the start bit.",
            "The guard bits give the receiver time to act on the start bit. The first 1 on an idle line passes a gate and closes it behind itself, and the gate takes two generations to close: a 1 in a guard bit would pass it as a second start bit. The data bits find the gate closed and are not taken for start bits.",
            "The data bits have no weight. Which of them is the least significant is a matter of the circuits at the two ends.",
        ],
        behaviour="""parameter N = 8
sender, for a word d[0..N-1] accepted at generation t0:
    LINE(t0) = 1; LINE(t0+1) = LINE(t0+2) = 0; LINE(t0+3+k) = d[k]
    LINE = 0 whenever no frame is being sent; next t0' >= t0 + N + 3
receiver:
    busy = 0                                  # generations left of the current frame
    every generation t:
        if busy == 0 and LINE(t):  start(t) = 1; busy = N + 2
        else:                      start(t) = 0; if busy > 0: busy = busy - 1
    a frame that started at t0 delivers d[k] = LINE(t0 + 3 + k)
    precondition: LINE(t0 + 1) = LINE(t0 + 2) = 0""",
        limits=["The guard bits must be 0.",
                "The next start bit must not come earlier than 11 generations after the last one (N = 8). An earlier one is taken for a data bit."],
        sheet=BOX + "; the lower half is the drawing “CHANNEL PACKET SPECIFICATION”: a row of eleven cells, eight of them “PAYLOAD (N BITS)”, two with a 0 “GAP (2 BITS)”, the last with a 1 “PRE-FLIGHT”.",
        findings=[
            Pitfall("The sheet's drawing “CHANNEL PACKET SPECIFICATION” is a picture of cells, not a bit order. It shows the frame as it lies on a wire that runs east, where the first bit in time, the start bit, is the rightmost cell. On a wire that runs west the same frame lies mirrored."),
            Remark("In time the start bit comes first, then the guard bits, then d0. Read from left to right as time, the drawing gives the reverse."),
            Pitfall("A single 1 in the guard bits makes the deserialiser deaf for good: every later frame is lost."),
        ],
        experiments=[
            Experiment("a frame on the wire", drive=word_in(WORD, 16), expect={"LINE": frame(WORD, 36), "LINE'": frame(WORD, 87)}, run=110, quiesce=SER8, show=True,
                       note=f"A strobe and the word d0 .. d7 = {WORD} enter the serialiser in one generation."),
            Experiment("the sheet's demonstration", expect={"LINE": frame("11111111", 33), (179, 106): [175], (179, 108): [175], (179, 122): [175]}, run=230, quiesce=False,
                       note="A strobe and eight ones, as the sheet is drawn."),
            Experiment("cells of a wire that runs east", drive=word_in(WORD, 16), load=SER8, **on_wire(115, WORD, 100, -1, 50),
                       note="Generation 50: the start bit is at x = 100, d0 at x = 97, d7 at x = 90."),
            Experiment("cells of a wire that runs west", drive={(AX + 20, y): frame(WORD, 5)}, sets=[(AX, y, 25)] + [(x, y, 11) for x in range(AX + 1, AX + 21)],
                       load=(AX, AY, AX + AW - 1, AY + AH - 1), **on_wire(y, WORD, AX + 6, 1, 19),
                       note=f"The same frame on a wire laid on empty ground, generation 19: the start bit is at x = {AX + 6}, d0 at x = {AX + 9}, d7 at x = {AX + 16}."),
            guard_ex("10", [111, 112], "Two strobes come out, the correct frames are lost.", (137, 115), (179, 106)),
            guard_ex("01", [111, 113], "Two strobes come out, the correct frames are lost.", (137, 115), (179, 106)),
        ])


def serialiser_ip():
    rng = random.Random(1)
    dense = {q.name: [t for t in range(20, 220) if rng.random() < 0.15] for q in SER_IN}
    lat = {"STB": SER_LAT, **{f"D{k}": SER_LAT + 3 + k for k in range(N)}}
    sweep = {"STB": [20 + 11 * v for v in range(256)], **{f"D{k}": [20 + 11 * v for v in range(256) if f"{v:08b}"[k] == "1"] for k in range(N)}}
    one = {"STB": [16], **{f"D{k}": [16] for k in range(N) if WORD[k] == "1"}}
    return IP(
        id="serialiser-8", name="Serialiser, 8 bits", group=GROUP, region=SER8, core=(77, 106, 85, 122),
        summary="Parallel to serial: a word of 8 bits and its strobe, given in one generation, leave as a serial frame, d0 first. Wire and delays only.",
        ports=SER_IN + [Port("OUT", "out", (86, 115), "the serial line")],
        function="OUT(t) = STB(t - 20) OR D0(t - 23) OR D1(t - 24) OR … OR D7(t - 30)",
        timing=[("latency STB → OUT", "20 generations", "the start bit"), ("latency Dk → OUT", "23 + k generations", "D0 at (76, 108) is sent first, D7 at (76, 122) last"),
                ("frame period", "11 generations or more", "the frame's length; the circuit itself has no state")],
        operation=[
            "Each input runs on a path of its own into one common wire, and the paths differ in length by one generation from each data input to the next. The word therefore leaves a bit a generation. Where paths join, a transmission cell takes the OR of them.",
            "STB runs along the row y = 106 and down the column x = 85 into (85, 115). Its path is three generations shorter than that of D0, which makes the two guard bits.",
            "The inputs D1, D3, D5 and D7 pass a confluent cell at x = 77. It has one input and one output and serves as a delay: a signal spends two generations in it, one more than in a wire cell. The confluent cell (85, 111) on the path of STB does the same.",
            "With the data part (x 63..84, y 108..122) mirrored about the row y = 115 the wire at (76, 122) takes the time slot of d0 and the wire at (76, 108) that of d7. The start bit and the guard bits stay as they are.",
        ],
        behaviour="""no state but the delay lines
every generation t:
    OUT(t) = STB(t-20) | D0(t-23) | D1(t-24) | D2(t-25) | D3(t-26) | D4(t-27) | D5(t-28) | D6(t-29) | D7(t-30)
to send words: hold STB = 1 and D0..D7 = word for one generation, all 0 otherwise,
and leave at least 11 generations from one word to the next""",
        limits=["Words closer together than 11 generations overlap on the wire (they are ORed).", "A word without a strobe has no start bit; a receiver takes its first 1 for one."],
        sheet=BOX + "; this part is “MULTIPLEXER”, its inputs “ES” and “DATA”. The box's note: “You can change bit order (Little Endian / Big Endian) by mirroring the multiplexer.”",
        findings=[
            Remark("The sheet's “MULTIPLEXER” is a serialiser. It has no select input: every word leaves whole, a bit a generation."),
            Remark("The sheet's note on “Little Endian / Big Endian” names the wrong thing. Mirroring the data part exchanges which wire goes to which time slot: as drawn (76, 108), the northernmost, is sent first; mirrored, (76, 122), the southernmost, is. The circuit gives the bits no weight, so neither arrangement is LSB first or MSB first by itself."),
        ],
        experiments=[
            Experiment("one word", drive=one, expect={"OUT": frame(WORD, 36)}, run=64, show=True, note=f"D0 .. D7 = {WORD}, D0 at (76, 108): d0 leaves first."),
            Experiment("all 256 words", drive=sweep, expect={"OUT": union(frame(f"{v:08b}", 40 + 11 * v) for v in range(256))}, run=20 + 11 * 256 + 40, note="A word every 11 generations."),
            Experiment("OR of delayed inputs", drive=dense, expect={"OUT": union([t + lat[n] for t in ts] for n, ts in dense.items())}, run=280,
                       note="Every input a random stream, a bit a generation: the output is the OR of the inputs, each with its own delay."),
            Experiment("mirrored", drive=one, sets=mirrored_serialiser(), expect={"OUT": frame(WORD[::-1], 36)}, run=64,
                       note=f"The cells x 63..84, y 108..122 mirrored about y = 115: the same wires driven, the data bits leave as {WORD[::-1]}, the wire at (76, 122) first."),
        ])


def deserialiser_ip():
    w1, w2 = WORD, "01001101"
    rnd = random_frames(7, 200, 20, lambda r: r.randrange(11, 40))
    ex = [
        des_ex("two frames", [(16, w1), (27, w2)], f"The words d0 .. d7 = {w1} and {w2}, 11 generations apart.", show=True, run=130),
        des_ex("all 256 words", words(11), "A frame every 11 generations, without a pause."),
        des_ex("any spacing", rnd, "200 random words, their start bits 11 to 39 generations apart."),
        Experiment("spacing 10", drive={"IN": frame("0000000", 20) + frame("11111111", 30)}, expect={"STB": [111, 124, 125, 126], "D7": [111]}, run=200, quiesce=False,
                   note="The second start bit, 10 generations after the first, is taken for d7 of the first frame; STB then fires at wrong times."),
        guard_ex("10", [111, 112], "Two strobes come out, the correct frames are lost."), guard_ex("01", [111, 113], "Two strobes come out, the correct frames are lost."),
        guard_ex("11", [111, 112, 113, 171, 201], "Three strobes come out; the correct frames are received."),
        Experiment("deaf after a bad guard bit", drive={"IN": at("11", 20) + list(range(80, 400))}, expect={"STB": [111, 112]}, run=520, quiesce=False,
                   note="Guard bits 10, then 320 ones in a row: not one of them passes."),
        Experiment("start from rest", drive={"IN": frame(w1, 6) + frame(w2, 66)}, expect=dict(word_out([(6, w1), (66, w2)]), STB=[84, 85, 86, 97, 157]), run=230,
                   note="Every signal taken out at generation 0, the first frame at generation 6."),
        Experiment("with the serialiser", drive=word_in("10100001", 40), load=BOTH, quiesce=SER8,
                   expect={"STB": [202], "D0": [202], "D1": [], "D2": [202], "D3": [], "D4": [], "D5": [], "D6": [], "D7": [202]}, run=260,
                   note="Serialiser, 51 cells of wire and deserialiser: 162 generations from the parallel inputs to the parallel outputs, each bit on the wire of its own number."),
    ]
    return IP(
        id="deserialiser-8", name="Deserialiser, 8 bits", group=GROUP, region=DES8, core=(138, 111, 179, 128),
        summary="Serial to parallel: receives frames of 8 data bits and gives each word with a strobe, all bits in one generation. It takes its timing from the start bit.",
        ports=[Port("IN", "in", (137, 115), "the serial line")] + DES_OUT
        + [Port("gate", "tap", (142, 115), "present: idle, absent: a frame is being received"), Port("pulse", "tap", (145, 118), "the read pulse on its way to the row y = 128")],
        function="STB(t + 91) = 1 for a start bit at t; Dk(t + 91) = d[k] = IN(t + 3 + k)",
        timing=[("latency, start bit → STB and data", "91 generations", "at x = 179; all nine outputs in the same generation"),
                ("latency, d7 → data", "81 generations", ""), ("frame period", "11 generations or more", ""),
                ("from rest", "first frame at generation 6 or later", "after all signals were taken out")],
        operation=[
            "Front end (x 138..144, y 111..117). The confluent cell (138, 115) copies the line to two branches. The confluent cells (139, 116) and (141, 115) are two inverters in a row, so that a 1 on the line excites (141, 115). Beside it lies the gate, the transmission cell (142, 115), which points at the special transmission cell (142, 116). In Hutton32b an ordinary transmission cell that points at a special one becomes ground when it is excited. The start bit therefore removes the gate, 10 generations after it was at IN. Without a transmission cell on its east side (141, 115) is no longer in the XNOR arrangement and does not pass the ones that follow.",
            "The same pulse goes up from (141, 115) through (140, 115) and (140, 114) to the confluent cell (140, 113) and by way of (141, 113) and (142, 113) to the special transmission cell (142, 114), which points at the empty place and writes the transmission cell anew, 8 generations after it was removed. The gate is a state cell, and its cycle sets the shortest frame period.",
            "The other branch carries the line up the column x = 138 and along the row y = 111 to the confluent cell (144, 112). The special transmission cells (140..142, 112), fed at both ends by the confluent cells (140, 113) and (142, 113), write a second state cell, (143, 112), in the generation in which the start bit arrives there and remove it in the next one. While it is present the confluent cell has a second input that is 0, and the start bit is stopped; the data bits pass.",
            "From the front end a single read pulse goes down the column x = 145 to the row y = 128, and the data bits go down x = 147 to the row y = 124. Both rows run east past eight equal stages, 4 cells each. In stage k the confluent cell (151 + 4k, 126) is the AND of the data stream, taken from the upper row, and of the read pulse, taken from the lower row. The two rows differ by one generation a stage, so stage k sees the pulse together with d[k].",
            "A bit found goes up the column x = 151 + 4k, crosses the upper row in a confluent cell and goes east on its own row. Columns and rows are laid out so that all bits, and the copy of the pulse that is STB, reach x = 179 in the same generation.",
        ],
        behaviour="""busy = 0
every generation t:
    if busy == 0 and IN(t):  start(t) = 1; busy = 10
    else:                    start(t) = 0; if busy > 0: busy = busy - 1
    STB(t) = start(t - 91)
    Dk(t) = start(t - 91) & IN(t - 88 + k)        for k = 0..7
precondition: start(t) = 1 implies IN(t+1) = IN(t+2) = 0
initial state: the sheet's own (idle, inverters running)""",
        limits=["Ones in the guard bits pass the gate too. Each of them toggles the gate's place once more when the gate is rebuilt: two pulses (guard bits 10 or 01) leave it empty for good, three (11) restore it.",
                "A start bit less than 11 generations after the last one is taken for a data bit.",
                "From rest a frame at generation 6 or later is received."],
        notes=["The field Behaviour describes frames with correct guard bits. The HDL model follows the gate cell itself and also gives what the experiments with ones in the guard bits show."],
        sheet=BOX + "; this part is “DEMULTIPLEXER”, its outputs “ES” and “DATA”. The box's note: “Following demultiplexer uses autosynchronous model (pre-flight ES); has 1 active element, which limits minimal input clock - 11 bits.”",
        findings=[
            Remark("The sheet's “DEMULTIPLEXER” is a deserialiser: the whole word appears on eight outputs in one generation, no output is selected."),
            Pitfall("The caption's “minimal input clock - 11 bits” is the shortest frame period, 11 generations from one start bit to the next. The circuit has no clock input. A start bit after 10 generations is taken for d7, and strobes at wrong times follow."),
            Pitfall("A single 1 in the guard bits (10 or 01) loses every later frame without a sign: the gate cell (142, 115) stays absent and nothing on the input brings it back."),
            Pitfall("From rest STB fires three times without a frame, at generations 84 to 86."),
        ],
        experiments=ex)


def extra_checks():
    """The deserialiser's two state cells, seen as cells: absent or present, generation by generation."""
    x0, y0, x1, y1 = DES8

    def cells(ones, run=160):
        lines = [f"load {S.q(S.SHEET)} {x0} {y0} {x1 - x0 + 1} {y1 - y0 + 1}"] + [f"at {t} 137 115 13" for t in ones]
        w, _ = S.probe("\n".join(lines + ["watch gate 142 115", "watch stop 143 112", f"run {run}"]) + "\n")
        return {name: [[s for t, s in changes if t <= g][-1] != 0 for g in range(run)] for name, changes in w.items()}

    c = cells(frame(WORD, 20))
    assert [t for t, p in enumerate(c["gate"]) if not p] == list(range(30, 38)), "deserialiser-8: the gate cell is not absent for generations 10 to 17 after the start bit"
    assert [t for t, p in enumerate(c["stop"]) if p] == [37], "deserialiser-8: (143, 112) is not present in one generation only"
    for guard, back in (("10", False), ("01", False), ("11", True)):
        c = cells(at("1" + guard, 20))
        assert c["gate"][-1] == back, f"deserialiser-8: guard bits {guard}: the gate cell is {'absent' if back else 'present'} at the end"


# ------------------------------------------------------------------ word splitter
SPLIT = (282, 150, 294, 222)


def splitter_model(f, h, run):
    """Q0 and Q1 for any streams: two gates, each toggled by the strobe at two times."""
    f, h, cu, cl, lo, hi = set(f), set(h), 0, 1, [], []
    for t in range(run):
        cu ^= (t - 107 in h) or (t - 140 in h)
        cl ^= (t - 75 in h) or (t - 108 in h)
        if t - 75 in f and not cu:
            lo.append(t)
        if t - 43 in f and not cl:
            hi.append(t)
    return {"Q0": lo, "Q1": hi, "STB0": [t + 75 for t in sorted(h) if t + 75 < run], "STB1": [t + 75 for t in sorted(h) if t + 75 < run]}


def split_ex(name, f, h, run, note="", **kw):
    return Experiment(name, drive={"D": sorted(f), "STB_IN": sorted(h)}, expect=splitter_model(f, h, run), run=run, note=note, **kw)


def spaced(period, n, seed, t0=20):
    """n random words of 64 bits; the expected halves, from the words and not from the model."""
    r = random.Random(seed)
    fr = [[r.random() < .5 for _ in range(64)] for _ in range(n)]
    f = [t0 + k * period + i for k in range(n) for i in range(64) if fr[k][i]]
    lo = [t0 + k * period + 75 + i for k in range(n) for i in range(32) if fr[k][i]]
    hi = [t0 + k * period + 75 + i for k in range(n) for i in range(32) if fr[k][32 + i]]
    strobes = [t0 + k * period for k in range(n)]
    return Experiment(f"words every {period}", drive={"D": f, "STB_IN": strobes}, run=t0 + n * period + 160,
                      expect={"Q0": lo, "Q1": hi, "STB0": [t + 75 for t in strobes], "STB1": [t + 75 for t in strobes]},
                      note=f"{n} random words of 64 bits, their strobes {period} generations apart.")


def word_splitter_ip():
    r = random.Random(5)
    ex = [
        Experiment("a word with marks", drive={"STB_IN": [20], "D": [20 + i for i in (0, 1, 3, 31, 32, 33, 36, 63)]}, run=140, show=True,
                   expect={"STB0": [95], "STB1": [95], "Q0": [95, 96, 98, 126], "Q1": [95, 96, 99, 126]}, note="Ones at d0, d1, d3, d31 and at d32, d33, d36, d63."),
        spaced(65, 12, 3), spaced(97, 8, 4),
        Experiment("words every 64", drive={"STB_IN": [20, 84], "D": [20, 84]}, run=260, expect={"Q0": [95], "Q1": [127], "STB0": [95, 159], "STB1": [95, 159]},
                   note="d0 of the second word, 64 generations after that of the first, is missing in Q0 and appears in Q1 as a 33rd bit."),
        Experiment("ones without end", drive={"STB_IN": [50], "D": list(range(10, 300))}, run=360,
                   expect={"Q0": list(range(85, 157)) + list(range(190, 360)), "Q1": list(range(125, 158))},
                   note="D is 1 all the time: Q1 opens for 33 generations, Q0 is closed for 33."),
        Experiment("no strobe", drive={"D": [20, 21, 60]}, expect={"Q0": [95, 96, 135], "Q1": [], "STB0": [], "STB1": []}, run=180, note="Without a strobe every bit goes to Q0."),
    ]
    for dens in (.01, .2, .5):
        f = [t for t in range(10, 600) if r.random() < .6]
        h = [t for t in range(10, 600) if r.random() < dens]
        ex.append(split_ex(f"arbitrary streams, strobe density {dens}", f, h, 700, "Random bits on both inputs, against the model in the field Behaviour."))
    return IP(
        id="word-splitter-64", name="Word splitter, 64 bits into two of 32", group="Word splitter", region=SPLIT, core=(288, 150, 292, 222),
        summary="Cuts a serial word of 64 bits into the 32 bits that come first and the 32 that come last, and gives both halves at the same time, each with a strobe.",
        ports=[Port("D", "in", (287, 187), "the word d0 .. d63, d0 first, a bit a generation, without start bit"), Port("STB_IN", "in", (287, 191), "strobe, in the generation of d0"),
               Port("Q0", "out", (293, 154), "d0 .. d31, d0 first"), Port("STB0", "out", (293, 158), "strobe, in the generation of d0 on Q0"),
               Port("Q1", "out", (293, 218), "d32 .. d63, d32 first"), Port("STB1", "out", (293, 222), "strobe, in the generation of d32 on Q1"),
               Port("upper gate", "tap", (291, 174), "present: closed"), Port("lower gate", "tap", (291, 205), "present: closed")],
        function="for a strobe at t: Q0(t + 75 + i) = D(t + i), Q1(t + 75 + i) = D(t + 32 + i), i = 0 .. 31",
        timing=[("latency STB_IN → STB0, STB1", "75 generations", ""), ("latency D → Q0", "75 generations", ""), ("latency D → Q1", "43 generations", "32 less: the halves leave side by side"),
                ("bit period", "1 generation", ""), ("word period", "65 generations or more", "64 bits and one spare generation")],
        operation=[
            "The confluent cell (292, 187) copies D to a branch going up the column x = 292 and one going down it. Each branch passes one gate, a confluent cell: (292, 174) above and (292, 205) below. West of each lies a place, (291, 174) and (291, 205), that is either empty or holds an ordinary transmission cell pointing at the confluent cell. Such a cell is a second input that is always 0: while it is present the gate is closed.",
            "The strobe writes and removes these cells. It is copied at (288, 191) to both sides and meanders (y 176..186 and 192..203), to arrive when d32 is at the gate. At (288, 174) and (288, 205) it enters a chain of special transmission cells that ends at the empty place. A special transmission cell writes an ordinary transmission cell into an empty place it points at, and turns one that is there into ground: every pulse toggles the gate.",
            "Each pulse arrives twice. One copy takes the direct way, (289..290, 174) and (289..290, 205); the other first runs along the circuit's edge and through the meander of special transmission cells (x 289..291, y 166..173 and 206..213), 33 generations longer. The gate above is open at first, closes for the 33 generations from d32 on and opens again; the gate below is closed at first and open for the same 33.",
            "Behind the upper gate the first half passes a meander (y 150..157) that makes up for the 32 generations by which the second half is late.",
        ],
        behaviour="""state: cu = 0 (upper gate closed), cl = 1 (lower gate closed)
every generation t, in this order:
    if STB_IN(t-107) | STB_IN(t-140):  cu = !cu
    if STB_IN(t-75)  | STB_IN(t-108):  cl = !cl
    Q0(t) = D(t-75) & !cu
    Q1(t) = D(t-43) & !cl
    STB0(t) = STB1(t) = STB_IN(t-75)
exact for any two input streams""",
        limits=["Words must be 65 generations or more apart: the lower gate is open for 33 generations, and a 1 that comes 64 generations after the strobe goes to Q1 instead of Q0.",
                "Between words D should be 0. Its bits go to Q0, except the one directly after the word.",
                "Two strobes exactly 33 generations apart reach a gate in the same generation and toggle it once instead of twice; the gate stays inverted from then on."],
        notes=["The gates hold state in the presence of cells. The model's times are those at the output ports, not at the gates."],
        sheet="Box “SPLITTER (64 bits version)”; inputs “F[0:N]” and “HEAD”, outputs “F[0:N/2]” with “HEAD” and “F[N/2:N]” with “HEAD”.",
        findings=[
            Pitfall("Words of 64 bits cannot follow each other without a pause. The word period is 65 generations: at 64 the first bit of the next word is missing on Q0 and appears on Q1 as a 33rd bit."),
            Remark("The caption's “F[0:N/2]” and “F[N/2:N]” are the halves in time, not the low and the high half: Q0 at (293, 154) carries the 32 bits that arrive first. The circuit gives them no weight."),
            Pitfall("Two strobes exactly 33 generations apart leave both gates inverted: from then on Q0 is silent and Q1 carries every bit."),
            Remark("Bits that come without a strobe are not held back: they all leave on Q0."),
        ],
        experiments=ex + [split_ex("strobes 33 apart", range(1, 400), [50, 83], 700, "D is 1 up to generation 399: afterwards Q0 stays closed and Q1 open.")])


# ------------------------------------------------------------------ synchroniser
RV = (362, 142, 404, 164)
RV_IN = (362, 151, 369, 151)
T0, SLOT = 165, 256                                # the first slot in the sheet's own state, the clock's period


def rv_model(pks, slots):
    """The generations of OUT's ones for frames [(generation, data as a number whose binary digits are d0 .. d3)]."""
    out, m, p, i, pks = [], 0, 0, 0, sorted(pks)
    for k in range(slots):
        t = T0 + SLOT * k
        while i < len(pks) and pks[i][0] <= t - 91:
            m, p, i = m ^ pks[i][1], p ^ 1, i + 1
        if p:
            out += frame(f"{m:04b}", t)
            m = p = 0
    return out


def rv_ex(name, pks, slots, note="", **kw):
    run = T0 + SLOT * (slots - 1) + 60
    return Experiment(name, drive={"IN": union(frame(f"{v:04b}", t) for t, v in pks)}, expect={"OUT": rv_model(pks, slots)}, run=run, quiesce=RV_IN, note=note, **kw)


def synchroniser_ip():
    r = random.Random(4)
    val = lambda: r.randrange(16)
    ex = [
        rv_ex("one frame", [(40, 0b1011)], 1, "The data bits d0 .. d3 = 1011 arrive with a start bit at 40 and leave, d0 first, with a start bit at 165.", show=True),
        Experiment("the internal clock", expect={"CLK": [85, 341, 597, 853], "OUT": []}, run=1100, quiesce=RV_IN, note="Without a frame the clock runs and the output is silent."),
        Experiment("the sheet's demonstration", expect={"OUT": [171 - 6, 168, 169, 170, 171]}, run=700, quiesce=False, note="A frame with the data bits 1111, as the sheet is drawn."),
        rv_ex("all 16 words", [(10 + 256 * v, v) for v in range(16)], 18, "One in every slot."),
        rv_ex("latest arrival", [(74, 0b1010)], 3, "91 generations before the slot: still in it."),
        rv_ex("one generation later", [(75, 0b1010)], 3, "90 generations before the slot: leaves in the next one."),
        rv_ex("every phase", [(5 + 287 * i, val()) for i in range(256)], 290, "256 frames 287 generations apart: every phase of arrival against the clock."),
        rv_ex("spacing 286 and more", (lambda ts: [(t, val()) for t in ts])([10 + 286 * i + 17 * (i * i % 11) * (i % 2 == 0) for i in range(0, 120, 2)]), 140, "Irregular arrivals at least 286 generations apart."),
        rv_ex("in step with the clock", [(105 + 256 * i, val()) for i in range(16)], 18, "A frame every 256 generations, each 60 generations before a slot that carries the frame before it."),
        Experiment("arrival during the read", drive={"IN": frame("1111", 10) + frame("1010", 94)}, expect={"OUT": frame("1111", 165) + [421, 426]}, run=500, quiesce=RV_IN,
                   note="The second frame comes 71 generations before the slot in which the first leaves: it loses its first bit."),
        rv_ex("two frames for one slot", [(110, 0b1001), (140, 0b0101), (1034, 0b0110)], 6, "Neither leaves. Their XOR stays in the memory and spoils the frame at 1034: 0110 leaves as 1010."),
        rv_ex("three frames for one slot", [(110, 0b1001), (140, 0b0101), (200, 0b1111)], 3, "One frame leaves, its data bits the XOR of the three."),
        Experiment("bits after the data", drive={"IN": frame("1010", 110) + [117, 118, 119, 120]}, expect={"OUT": frame("1010", 421)}, run=700, quiesce=RV_IN, note="Ones 7 to 10 generations after the start bit are ignored."),
        Experiment("from rest", drive={"IN": frame("1011", 40)}, expect={"OUT": [], "CLK": []}, run=1200, note="Every signal taken out at generation 0: the clock has lost its pulse, nothing ever leaves."),
    ]
    return IP(
        id="synchroniser", name="Synchroniser (retiming buffer)", group="Synchroniser", region=RV, core=(370, 142, 396, 164),
        summary="Takes a frame of 4 data bits at any time, keeps it, and sends it on in step with an internal clock of 256 generations.",
        ports=[Port("IN", "in", (369, 151), "the serial line, frames at any time"), Port("OUT", "out", (397, 151), "the serial line, frames in step with CLK"),
               Port("CLK", "tap", (388, 158), "the internal clock's pulse, 80 generations before the slot")],
        function="a frame that arrives at t leaves at T, the first slot T = 165 + 256 k with T ≥ t + 91",
        timing=[("clock period", "256 generations", "free running, not influenced by the input"), ("slots", "T = 165 + 256 k", "the start bit at OUT, in the sheet's own state"),
                ("latency IN → OUT", "91 to 346 generations", "by the phase of arrival"), ("spacing of frames", "286 generations or more", "for arrivals of any phase"),
                ("spacing in step with the clock", "256 generations", "for arrivals 60 generations before a slot up to 91 before the next")],
        operation=[
            "Front end (x 370..376, y 147..153). The same circuit as in the deserialiser: it separates the start bit from the data bits and makes a write pulse of it. Its gate is the cell (374, 151), the stop for the start bit the cell (375, 148).",
            "Input stages (y 152..156). The data bits run along the row y = 152 and the write pulse along y = 156. Four stages, 4 cells each, find the four bits as in the deserialiser.",
            "Memory. A bit is kept as the presence of a transmission cell: (381, 150), (385, 150), (389, 150) and (393, 150). West of the place is a confluent cell, (380, 150) for the first bit, with two inputs that are never driven. With the cell present it is in the XNOR arrangement and sends a one every generation; without it, it is silent. A one found by its stage goes into the special transmission cell below the place, (381, 151), which writes the cell, or removes it when it is there. That a frame waits is kept in the same way in the cell (375, 158). A pulse toggles, so a second frame before the read is combined with the first by XOR.",
            "Read. The clock's pulse goes west along the row y = 158. It gets on only through (375, 158), that is when a frame waits, and removes that cell by way of (376, 157) and (375, 157). It then goes up the columns x = 374 and x = 377 and east along the row y = 144. For each bit a branch goes down from this row, (381, 145) for the first. West of it the confluent cell (379, 146) is the AND of the pulse and of the stored bit; its output goes up to the row y = 142. Below it the confluent cell (381, 148) is the same AND, and its output goes down (382, 148..151) and removes the memory cell: only the cells of ones are toggled, so the memory is empty afterwards. The pulse itself goes on to the end of the row and up to (396, 142) as the start bit, ahead of the data bits.",
            "Internal clock (x 377..390, y 158..164). One pulse circulates in a loop of 64 generations through the confluent cells of the meander x 377..383. At its east end the loop feeds an arm at (386..388, 160). Each of three passes extends the arm by one cell into empty ground; on the fourth the arm reaches (389, 160), the pulse goes out as the clock's pulse, and the special transmission cells (386, 161), (387, 159) and (388, 161) remove the arm's three cells. The loop's period is thus divided by four.",
        ],
        behaviour="""state: busy = 0, M[0..3] = 0, P = 0; phase: slots at T = 165 + 256 k (sheet's state at generation 0)
every generation t:
    if busy == 0 and IN(t):  start(t) = 1; busy = 10
    else:                    start(t) = 0; if busy > 0: busy = busy - 1
    if t is a slot T:                            # the frame read leaves from t on
        for every start s not yet used with s <= T - 91:
            P = P ^ 1;  M[k] = M[k] ^ IN(s+3+k)  for k = 0..3
        if P:  OUT(T) = 1; OUT(T+1) = OUT(T+2) = 0; OUT(T+3+k) = M[k];  M = 0; P = 0
        else:  OUT stays 0, M is kept
    OUT = 0 at all other generations
preconditions: start(t) implies IN(t+1) = IN(t+2) = 0;
               if a frame leaves at T there is no start in T-90 .. T-61""",
        limits=["One frame a slot. Two frames for the same slot cancel each other: nothing leaves, and their XOR stays in the memory.",
                "While a frame is being read out (its slot T) no frame may arrive from T - 90 to T - 61: it would be written into cells that are being cleared.",
                "The clock's pulse is part of the drawn state. With all signals taken out the circuit does not start.",
                "The next start bit must come 11 generations or more after the last, as in the deserialiser."],
        sheet="Box “RENDEZ VOUS”; input “ASYNC IN”, output “SYNC OUT”, the part x 377..390, y 158..164 “INTERNAL CLOCK”.",
        findings=[
            Remark("Nothing meets here, as the name “RENDEZ VOUS” suggests. The circuit has one input and waits for its own clock: a frame leaves 91 to 346 generations after it came, by its phase against a clock of 256 generations."),
            Pitfall("Two frames for one clock period are both lost without a sign, and their XOR stays in the memory and corrupts the next frame."),
            Pitfall("A frame that arrives while the one before it is read out is corrupted: with a frame leaving at T no start bit may arrive from T - 90 to T - 61."),
            Pitfall("With its signals taken out the circuit is dead: the clock's pulse is part of the drawn state, and a frame at the input does not start it."),
        ],
        notes=["The caption gives no number for the clock's period; 256 is measured."],
        experiments=ex)


# ------------------------------------------------------------------ ROM
PAR, SER = (366, 221, 375, 227), (366, 244, 375, 250)
PAR_ENDS = [(369, 221, 25), (373, 221, 25), (369, 227, 10), (373, 227, 10)]
SER_ENDS = [(373, 245, 25), (373, 247, 25), (373, 249, 25)]
AX, AY, AW, AH = 383, 26, 40, 14                   # empty ground on the sheet, for larger arrays


def par_array(rows):
    """Words `rows` (bit strings, column 0 rightmost as on the sheet's drive side) as cells in empty
    ground: (cells, word ports, bit ports)."""
    n = len(rows[0])
    x1 = AX + 4 * n                                # the word ports' x; tile j covers x1-3-4j .. x1-4j
    cells, top = [], AY + 2
    for r, w in enumerate(rows):
        y = top + 1 + 2 * r                        # the word line; the taps are at y - 1
        for j, b in enumerate(w):
            x = x1 - 3 - 4 * j
            cells += [(x, y, 25 if b == "1" else 11), (x + 1, y, 11), (x + 2, y, 25), (x + 3, y, 11), (x + 2, y - 1, 10)]
            if b == "1":
                cells += [(x, y - 1, 9), (x + 1, y - 1, 9)]
    outs = []
    for j in range(n):
        x = x1 - 1 - 4 * j
        cells += [(x, top - 1, 10), (x, top - 2, 25), (x, top + 2 * len(rows), 10)]
        outs.append((x, top - 1))
    return cells, [(x1, top + 1 + 2 * r) for r in range(len(rows))], outs


def par_ex(rows, gap=40):
    cells, wp, outs = par_array(rows)
    drive, exp = {}, {o: [] for o in outs}
    for r, w in enumerate(rows):
        t = 5 + gap * r
        drive[wp[r]] = [t]
        for j, o in enumerate(outs):
            if w[j] == "1":
                first = t + 8 + 4 * j + w[:j].count("1") + 2 * r
                exp[o] += [first] + ([first + 2] if r + 1 < len(rows) and rows[r + 1][j] == "1" else [])
    return Experiment(f"array of {len(rows)} words of {len(rows[0])} bits", drive=drive, expect={o: sorted(t) for o, t in exp.items()}, sets=cells,
                      run=5 + gap * len(rows) + 60, load=(AX, AY, AX + AW - 1, AY + AH - 1),
                      note="The cell repeated on empty ground, words " + ", ".join(rows) + " (column nearest the word lines' feed first), read one after another.")


def ser_ex(up, dn):
    n, x0, y0 = len(up), AX + 1, AY + 3            # x0: the word ports; y0: the upper word line
    cells = []
    for y, w, yt, arrow in ((y0, up, y0 + 1, 12), (y0 + 4, dn, y0 + 3, 10)):
        cells += [(x0, y, 9), (x0 + 2 * n + 1, y, 25)]
        for k, b in enumerate(w):
            cells += [(x0 + 1 + 2 * k, y, 25), (x0 + 2 + 2 * k, y, 9)]
            if b == "1":
                cells.append((x0 + 1 + 2 * k, yt, arrow))
    cells += [(x, y0 + 2, 9) for x in range(x0 + 1, x0 + 2 * n + 1)] + [(x0 + 2 * n + 1, y0 + 2, 25)]
    out, lat = (x0 + 2 * n, y0 + 2), 2 * n + 3
    return Experiment(f"two words of {n} bits", drive={(x0, y0): [5], (x0, y0 + 4): [5 + n]}, expect={out: at(up + dn, 5 + lat)}, sets=cells, run=5 + lat + 2 * n + 20,
                      load=(AX, AY, AX + AW - 1, AY + AH - 1), note=f"The cell repeated on empty ground: d0 .. d{n - 1} = {up} on the upper word line and {dn} on the lower one, read {n} generations apart: one stream without a break.")


def rom_ips():
    rng = random.Random(9)
    rows = ["".join(rng.choice("01") for _ in range(8)) for _ in range(5)]
    par = IP(
        id="rom-parallel", name="ROM, parallel", group="ROM", region=PAR, core=(367, 222, 374, 226),
        summary="Read-only memory read a word at a time, all bits on wires of their own: 8 cells a bit. The sheet shows two words of two bits, all ones.",
        ports=[Port("W0", "in", (374, 224), "word line 0, runs west"), Port("W1", "in", (374, 226), "word line 1"),
               Port("D0", "out", (373, 222), "bit line 0, runs north: d0, the first to answer"), Port("D1", "out", (369, 222), "bit line 1, runs north: d1")],
        function="a pulse on word line r excites the bit lines of the ones of word r",
        truth=[["bit", "tap row", "word line"], ["1", "> > ^ .", "o < o <"], ["0", ". . ^ .", "< < o <"]],
        timing=[("W0 → D0", "8 generations", ""), ("W0 → D1", "13 generations", "4 cells and the confluent cell of a 1 in d0"),
                ("word r, d[j]", "8 + 4 j + (ones in the columns before j) + 2 r", "j from the feeding end, r from the top"),
                ("density", "1/8 bit a cell", "a tile of 4 × 2 cells holds one bit")],
        operation=[
            "A bit is a tile of 4 × 2 cells. The lower row is the word line, running west; the upper row has the tap; the third column carries the bit line, running north.",
            "Where the bit line meets the word line there is a confluent cell, for word 0 (373, 224) and (369, 224). With inputs from the east and the south and outputs to the west and the north it is a crossing: each signal goes straight on.",
            "A one is a second confluent cell in the word line, (371, 224) and (367, 224). It passes the pulse on and also excites the two cells above it, which lead it into the bit line. A zero has a plain wire cell there and no tap.",
            "The bit d[j] of a word is the tile of column j on its word line. Column 0, x 371..374, is next to the word lines' feed and holds d0; column 1, x 367..370, holds d1.",
        ],
        behaviour="""parameters: words R, columns C, contents b[r][j]; column j = 0 is next to the word lines' feed, word r = 0 is the top one
L(r, j) = 8 + 4 j + sum(b[r][i] for i < j) + 2 r
every generation t:
    D[j](t) = OR over r of  b[r][j] & ( W[r](t - L(r,j)) | (r+1 < R & b[r+1][j]) & W[r](t - L(r,j) - 2) )
no state""",
        limits=["The confluent cell of a one also excites the tap of the word below when that word has a one in the same column. The bit line then carries the bit a second time, 2 generations later. A reader must take the first of the two.",
                "The bits of a word do not arrive together: a column is 4 generations later than the one before, 5 behind a one.",
                "Each bit line needs a transmission cell pointing north below the last word line. Without it the confluent cell there is no crossing and passes the word line's pulse into the bit line.",
                "An output cell must lead into a wire or a confluent cell: an excited transmission cell that points at empty ground starts construction."],
        sheet="Box “ROM”, captioned “PARALLEL [1/8 bpp]”. The ports have no captions.",
        findings=[
            Pitfall("The bits of a word do not arrive in one generation, as the caption “PARALLEL” suggests. D1 follows D0's time slot by 5 generations when d0 is 1 and by 4 when it is 0: the time depends on the stored word."),
            Pitfall("A 1 is read twice, 2 generations apart, when the word below has a 1 in the same column. The second pulse is not data."),
        ],
        notes=["The sheet draws only ones. The tile of a zero is taken from the ROM in `misc/squares.rle`, where word lines are 3 rows apart instead of 2; the experiments show it at the sheet's distance.",
               "The experiments add confluent cells at (369, 221) and (373, 221) as terminators and the cells (369, 227) and (373, 227) below the bit lines."],
        experiments=[
            Experiment("word 0", drive={"W0": [10]}, expect={"D0": [18, 20], "D1": [23, 25]}, sets=PAR_ENDS, run=40, show=True, note="Each bit is followed by its echo through the tap of word 1."),
            Experiment("word 1", drive={"W1": [10]}, expect={"D0": [20], "D1": [25]}, sets=PAR_ENDS, run=40, note="The lowest word has no echo."),
            Experiment("bit line crosses word lines", drive={(369, 227): [10]}, expect={"D1": [15], "D0": []}, sets=PAR_ENDS, run=40, note="A signal from below passes both word lines at the speed of a wire."),
            Experiment("a zero", drive={"W0": [10]}, expect={"D0": [], "D1": [22, 24]}, sets=PAR_ENDS + [(371, 223, 0), (372, 223, 0), (371, 224, 11)], run=40, note="d0 of word 0 made a zero, word 1 unchanged: d1 answers one generation earlier."),
            Experiment("tap removed only", drive={"W0": [10]}, expect={"D0": [20], "D1": [23, 25]}, sets=PAR_ENDS + [(371, 223, 0), (372, 223, 0)], run=40, note="With the confluent cell left in place the pulse still leaks into the tap below: not a zero."),
            Experiment("no cell below the bit lines", drive={"W1": [10]}, expect={"D0": [16, 21], "D1": [22, 27]}, sets=PAR_ENDS[:2], run=40, note="Without (369, 227) and (373, 227) every column fires, 5 generations too early."),
            par_ex(rows),
        ])
    ser = IP(
        id="rom-serial", name="ROM, serial", group="ROM", region=SER, core=(368, 245, 372, 249),
        summary="Read-only memory that gives a word as a serial stream, a bit a generation: 5 cells a bit. The sheet shows two words of two bits, all ones, on one data line.",
        ports=[Port("W0", "in", (368, 245), "upper word line, runs east"), Port("W1", "in", (368, 249), "lower word line, runs east"), Port("Q", "out", (372, 247), "the data line")],
        function="a pulse on a word line at t gives Q(t + 2 N + 3 + k) = d[k], k = 0 .. N - 1",
        truth=[["bit", "cell between word line and data line"], ["1", "transmission cell pointing at the data line"], ["0", "empty"]],
        timing=[("latency, word line → first bit", "2 N + 3 generations", "7 for the two bits drawn"), ("bit period", "1 generation", "d0 first: the tap next to the word line's feed"),
                ("reads", "N generations apart or more", "then words follow without a pause"), ("density", "1/5 bit a cell", "2 × 5 cells hold a bit of each of two words")],
        operation=[
            "The word line has a confluent cell in every second place, the data line is plain wire beside it. A pulse in the word line takes 3 generations for two cells, a signal in the data line 2. The pulse therefore falls behind the data line by one generation a bit.",
            "At each confluent cell a transmission cell pointing at the data line takes a copy of the pulse when the bit is one. The copies join the data line one generation apart, the one nearest the feed first: the word appears as a stream. The bit d0 is the cell (369, 246) for W0 and (369, 248) for W1; d1 is (371, 246) and (371, 248).",
            "A second word line on the other side uses the same data line. The unit of two columns has 2 × 5 cells for two bits, one bit in 5 cells.",
        ],
        behaviour="""parameters: word length N, contents u[k] (on W0), l[k] (on W1), k = 0 next to the feed, first in time
every generation t:
    Q(t) = OR over k of  u[k] & W0(t - 2N - 3 - k)  |  l[k] & W1(t - 2N - 3 - k)
no state""",
        limits=["Reads closer than N generations, on either word line, overlap in the data line (OR).", "A zero must keep its confluent cell in the word line: it is the delay that spaces the bits.",
                "The word lines and the data line must end in a wire or a confluent cell."],
        sheet="Box “ROM”, captioned “SERIAL [1/5 bpp]”. The ports have no captions.",
        findings=[
            Pitfall("A zero is only the missing cell between the word line and the data line. If its confluent cell in the word line is replaced by plain wire as well, as in the parallel ROM, the bits after it come one generation early: the word d0 d1 = 01 is read as 10."),
        ],
        notes=["The sheet draws only ones. That a zero is the missing transmission cell follows from the timing and is what the experiments use.",
               "The experiments add confluent cells at (373, 245), (373, 247) and (373, 249) as terminators."],
        experiments=[
            Experiment("both words", drive={"W0": [10], "W1": [12]}, expect={"Q": [17, 18, 19, 20]}, sets=SER_ENDS, run=40, show=True, note="Read two generations apart: four bits in a row."),
            Experiment("upper word", drive={"W0": [10]}, expect={"Q": [17, 18]}, sets=SER_ENDS, run=40),
            Experiment("lower word", drive={"W1": [10]}, expect={"Q": [17, 18]}, sets=SER_ENDS, run=40),
            Experiment("word 01", drive={"W0": [10]}, expect={"Q": [18]}, sets=SER_ENDS + [(369, 246, 0)], run=40, note="d0 = 0, d1 = 1: (369, 246) is empty, the first bit in time is the zero."),
            Experiment("word 10", drive={"W0": [10]}, expect={"Q": [17]}, sets=SER_ENDS + [(371, 246, 0)], run=40, note="d0 = 1, d1 = 0: (371, 246) is empty, the second bit in time is the zero."),
            Experiment("lower word 01", drive={"W1": [10]}, expect={"Q": [18]}, sets=SER_ENDS + [(369, 248, 0)], run=40, note="d0 = 0, d1 = 1 on the lower word line: (369, 248) is empty."),
            Experiment("a zero with plain wire", drive={"W0": [10]}, expect={"Q": [17]}, sets=SER_ENDS + [(369, 246, 0), (369, 245, 9)], run=40, note="The word 01 with a wire cell in place of the confluent cell (369, 245): d1 comes in the time slot of d0."),
            ser_ex("1011001110001011", "0110100111010010"),
        ])
    return [par, ser]


def ips():
    return [frame_ip(), serialiser_ip(), deserialiser_ip(), word_splitter_ip(), synchroniser_ip()] + rom_ips()
