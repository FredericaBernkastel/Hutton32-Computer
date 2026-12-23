"""Models of the channel's circuits: serialiser, deserialiser, word splitter, synchroniser, the ROMs.

The comments give for each value the cell it stands for and its generation, counted from the
generation t of the start bit (or strobe, or read pulse) at the input port."""
from rtl import Model, Sig, Spec

N = 8


def constant(m, name, value, w):
    """A named constant: a word stored in cells."""
    return Sig(m, "id", (m.const(value, w),), w, name=m._name(name))


# ------------------------------------------------------------------ serialiser
def serialiser_8():
    m = Model("serialiser_8", """Serialiser, 8 bits: OUT(t + 20) = STB(t), OUT(t + 23 + k) = Dk(t), k = 0..7.
Paths of different length into one wire, joined in pairs, then in halves. D0 leaves first.
No state but the paths.
Start state: rest.""")
    stb = m.input("STB")
    d = [m.input(f"D{k}") for k in range(N)]
    pair = [m.wire(f"pair_{k}", d[2 * k] | m.delay(d[2 * k + 1], 1)) for k in range(4)]
    half = [m.wire(f"half_{k}", pair[2 * k] | m.delay(pair[2 * k + 1], 2)) for k in range(2)]
    word = m.wire("word", half[0] | m.delay(half[1], 4))
    m.output("OUT", m.delay(stb | m.delay(word, 3), 20))
    return m


# ------------------------------------------------------------------ the receivers' common front end
def front_end(m, line_in, rest):
    """(the data bits at the point where the start bit is stopped, t + 18;  the pulse `seen`, t + 8).
    Cells of the deserialiser; those of the synchroniser lie 232 further east and 36 further south."""
    copy = m.delay(line_in, 3, "copy")                                      # (139, 115), t + 3
    inverted = m.line("inverted", ~copy, 4, init=0 if rest else 15).bit(3)  # (141, 116), t + 7
    gate = m.reg("gate", 1)                                                 # (142, 115) is there
    seen = m.delay(~inverted & gate, 1, "seen")                             # (141, 115) starts, t + 8
    burn = m.delay(seen, 1, "burn")                                         # (141, 115) fires, t + 9
    rebuild = m.delay(seen, 9, "rebuild")                                   # (142, 114), t + 17
    gate.next = m.mux(rebuild, ~gate, gate & ~burn)
    stop = m.reg("stop", 0)                                                 # (143, 112) is there
    stop.next = stop ^ (m.delay(seen, 8, "stop_write") | rebuild)           # (142, 112), t + 16 and t + 17
    return m.delay(m.delay(copy, 14) & ~stop, 1, "data"), seen


# ------------------------------------------------------------------ deserialiser
def deserialiser_8(rest=False):
    m = Model("deserialiser_8", """Deserialiser, 8 bits: a frame 1 0 0 d0 .. d7 on IN from t gives STB and D0 .. D7 at t + 91.
State: gate, the cell that lets a start bit through; the bit burns it, and the same bit
toggles it 8 generations later, which writes it anew. stop, the cell that keeps the start
bit out of the data, there for one generation. The pulse seen then runs along the data,
one generation a stage slower, and finds bit k at stage k.
Start state: the sheet's own, idle, the inverters running (inverted full of ones).""")
    data, seen = front_end(m, m.input("IN"), rest)
    bits = m.delay(data, 22, "bits_0")                                   # (150, 126), t + 40
    pulse = m.delay(seen, 35, "pulse_0")                                    # (151, 127), t + 43
    m.output("STB", m.delay(seen, 83))                                       # (179, 106), t + 91
    for k in range(N):
        found = m.wire(f"found_{k}", bits & pulse)                          # the AND (151 + 4k, 126), t + 43 + 6k
        m.output(f"D{k}", m.delay(found, 48 - 6 * k))
        if k < N - 1:
            bits, pulse = m.delay(bits, 5, f"bits_{k + 1}"), m.delay(pulse, 6, f"pulse_{k + 1}")
    return m


# ------------------------------------------------------------------ word splitter
def word_splitter_64():
    m = Model("word_splitter_64", """Word splitter: the word d0 .. d63 on D from t, with a strobe at t, leaves as two halves:
Q0(t + 75 + i) = D(t + i), Q1(t + 75 + i) = D(t + 32 + i), i = 0..31.
State: bolt_0 and bolt_1, the cells that close the two gates. Every strobe toggles
them; it reaches each twice, 33 generations apart.
Start state: rest, the upper gate open, the lower one closed.""")
    d, strobe = m.input("D"), m.input("STB_IN")
    bolt_0 = m.reg("bolt_0", 0)                                           # (291, 174) is there
    bolt_1 = m.reg("bolt_1", 1)                                           # (291, 205) is there
    first_0 = m.delay(strobe, 49, "first_0")                                # (290, 174)
    first_1 = m.delay(strobe, 54, "first_1")                                # (290, 205)
    bolt_0.next = bolt_0 ^ (first_0 | m.delay(first_0, 33, "second_0"))
    bolt_1.next = bolt_1 ^ (first_1 | m.delay(first_1, 33, "second_1"))
    m.output("Q0", m.delay(m.delay(d, 18, "d_0") & ~bolt_0, 57))          # through (292, 174), then the meander
    m.output("STB0", m.delay(strobe, 75))
    m.output("Q1", m.delay(m.delay(d, 23, "d_1") & ~bolt_1, 20))          # through (292, 205)
    m.output("STB1", m.delay(strobe, 75))
    return m


# ------------------------------------------------------------------ synchroniser
def synchroniser(rest=False):
    m = Model("synchroniser", """Synchroniser: a frame 1 0 0 d0 .. d3 that arrives on IN at any time is kept and leaves on OUT
in step with the internal clock, its first bit 80 generations after CLK.
State: gate and stop as in the deserialiser; waiting, a frame is kept; bit_0 .. bit_3, its
data d0 .. d3. Each is a cell that a pulse toggles: a second frame before the read is combined with
the first by XOR.
Clock: one pulse in ring, 64 generations around; arm grows by a cell a lap, and the fourth lap
runs out over it and clears it: a CLK every 256 generations.
Start state: the sheet's own (CLK at 85 + 256 k), no frame kept.""")
    data, seen = front_end(m, m.input("IN"), rest)
    lap = m.reg("lap", 0)                                                   # (384, 160), fires at 12 + 64 k
    lap.next = m.line("ring", lap, 63, init=0 if rest else 1 << 51).bit(62)
    arm = m.reg("arm", 2, w=2)                                              # how many of (386..388, 160) are there
    arm.next = m.mux(lap, arm + 1, arm)
    clk = m.delay(lap & arm.eq(3), 9, "clk")                                # (388, 158), at c
    waiting = m.reg("waiting", 0)                                           # (375, 158) is there
    crossed = m.delay(m.delay(clk, 16) & waiting, 1, "crossed")             # (376, 158) crossed westward, c + 17
    read = m.wire("read", m.delay(crossed & waiting, 1) & waiting)          # in (375, 158), c + 18
    taken = m.wire("taken", m.delay(read, 3) & waiting)                     # (376, 158) crossed northward, c + 21
    waiting.next = waiting ^ (m.delay(seen, 18) | m.delay(taken, 3))        # (375, 157), t + 26 and c + 24
    bits = m.delay(data, 12, "bits_0")                                   # (380, 154), t + 30
    pulse = m.delay(seen, 25, "pulse_0")                                    # (381, 155), t + 33
    scan = m.delay(read, 32, "scan_0")                                      # (380, 146) and (381, 147), c + 50
    out = m.delay(read, 62, "start_bit")                                    # c + 80
    for k in range(4):
        cell = m.reg(f"bit_{k}", 0)                                         # (381 + 4k, 150) is there
        ones = m.line(f"ones_{k}", cell, 6)                                 # what its inverter sends
        write = m.delay(bits & pulse, 5, f"write_{k}")                      # (381, 151), t + 38 + 6k
        clear = m.delay(scan & ones.trunc(4).eq(15), 7, f"clear_{k}")       # (381, 151) by way of (382, 148)
        cell.next = cell ^ (write | clear)
        out = out | m.delay(scan & ones.bit(5), 33 - 4 * k, f"sent_{k}")    # (379, 146), then the row y = 142
        if k < 3:
            bits, pulse = m.delay(bits, 5, f"bits_{k + 1}"), m.delay(pulse, 6, f"pulse_{k + 1}")
            scan = m.delay(scan, 5, f"scan_{k + 1}")
    m.output("OUT", out)
    m.output("CLK", clk)
    return m


# ------------------------------------------------------------------ ROMs
def rom_parallel(words=("11", "11")):
    """`words`: the top word first; the first character is the column nearest the feed."""
    n = len(words[0])
    m = Model("rom_parallel", f"""Parallel ROM: a pulse on word line r reads word r, each bit on a bit line of its own.
Stored: {', '.join(f'word_{r} = {w[::-1]}' for r, w in enumerate(words))} (binary, bit j is column j, column 0 next to the feed).
A one delays the word line by a generation more than a zero: the delays below hold for these words.
A one also leaks into the tap of the word below when that holds a one: an echo 2 generations on.
No state but the wires. Start state: rest.""")
    line = [m.input(f"W{r}") for r in range(len(words))]
    word = [constant(m, f"word_{r}", int(w[::-1], 2), n) for r, w in enumerate(words)]
    outs = []
    for j in range(n):
        hit = [m.wire(f"hit_{r}_{j}", m.delay(line[r], 7) & word[r].bit(j)) for r in range(len(words))]
        column = None                                                       # the bit line, from the lowest word up
        for r in reversed(range(len(words))):
            joined = hit[r] if r == 0 else hit[r] | (hit[r - 1] & word[r].bit(j))
            column = m.wire(f"column_{r}_{j}", joined if column is None else joined | m.delay(column, 2))
        outs.append(column)
        if j < n - 1:
            line = [m.delay(x, 4 + int(w[j]), f"line_{r}_{j + 1}") for r, (x, w) in enumerate(zip(line, words))]
    for j, c in enumerate(outs):
        m.output(f"D{j}", m.delay(c, 1))
    return m


def rom_serial(upper="11", lower="11"):
    """The first character of a word is the bit next to the feed, which comes first."""
    n = len(upper)
    m = Model("rom_serial", f"""Serial ROM: a pulse on W0 or W1 at t gives bit k of its word at Q(t + {2 * n + 3} + k), k = 0..{n - 1}.
Stored: word_0 = {upper[::-1]}, word_1 = {lower[::-1]} (binary, bit 0 is next to the feed and comes first).
The word line takes 3 generations a bit, the data line 2: the bits join it one generation apart.
No state but the wires. Start state: rest.""")
    line = [m.input("W0"), m.input("W1")]
    word = [constant(m, f"word_{r}", int(w[::-1], 2), n) for r, w in enumerate((upper, lower))]
    data = None
    for k in range(n):
        taps = (m.delay(line[0], 4) & word[0].bit(k)) | (m.delay(line[1], 4) & word[1].bit(k))
        data = m.wire(f"data_{k}", taps if data is None else m.delay(data, 2) | taps)
        if k < n - 1:
            line = [m.delay(x, 3, f"line_{r}_{k + 1}") for r, x in enumerate(line)]
    m.output("Q", m.delay(data, 1))
    return m


OTHER = "cells altered by `sets`: a different circuit"
NO_PORT = "larger array built on empty ground, driven and read at cells that are no ports of the IP"
MODELS = {
    "serialiser-8": Spec(serialiser_8, skip={"mirrored": OTHER}),
    "deserialiser-8": Spec(deserialiser_8, variant={"start from rest": {"rest": True}},
                  skip={"with the serialiser": "driven at the serialiser's inputs, which are no ports of the deserialiser"}, written=True),
    "word-splitter-64": Spec(word_splitter_64),
    "synchroniser": Spec(synchroniser, given={"the sheet's demonstration": {"IN": [1, 4, 5, 6, 7]}}, variant={"from rest": {"rest": True}}, written=True),
    "rom-parallel": Spec(rom_parallel, variant={"a zero": {"words": ("01", "11")}},
                         skip={"bit line crosses word lines": "driven at the lower end of a bit line, which is no port",
                               "tap removed only": OTHER + ", with a cell that is neither a one nor a zero",
                               "no cell below the bit lines": OTHER + ", without the crossings of the lowest word",
                               "array of 5 words of 8 bits": NO_PORT}, written=True),
    "rom-serial": Spec(rom_serial, variant={"word 01": {"upper": "01"}, "word 10": {"upper": "10"}, "lower word 01": {"lower": "01"}},
                       skip={"a zero with plain wire": OTHER, "two words of 16 bits": NO_PORT}, written=True),
}
