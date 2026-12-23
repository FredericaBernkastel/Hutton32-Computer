"""Models of the programmable delay line, the 8-bit serial adder and the binary to BCD converter."""
from rtl import Model, Spec


# ---------------------------------------------------------------- programmable delay line

def switch_cell(m, p, x, s):
    """A confluent cell of row 281 with a switching cell in its south, as in the `behaviour` of
    the IP. s = 0: a crossing, one generation; s = 1: a confluent cell, two. Returns what leaves
    it to the east, and what a confluent cell (s = 1) sends to its other sides."""
    cross = m.reg(f"cross_{p}")
    first, second = m.reg(f"first_{p}"), m.reg(f"second_{p}")
    cross.next = x & ~s & ~(first | second)
    first.next = x & s & ~cross
    second.next = first
    return m.wire(f"east_{p}", cross | second), second


def programmable_delay():
    m = Model("programmable_delay", """Programmable delay line: Q(t + 115 + N) = D(t). N: 8 bits, LSB first, the first with LOAD.
Stage k holds bit k twice: `path_k`, the cells of row 282 that choose the way of the data, and
`mem_k`, the cell the next LOAD compares with. A pulse toggles both when the new bit differs.
Bit 1 adds one generation in 1 confluent cell (k = 0) or 2 (k = 1), or a loop of 2^k (k >= 2).
Start: N = 0, nothing in the wires. LOAD pulses at least 28 generations apart latch N.""")
    data, n, load = m.input("D"), m.input("N"), m.input("LOAD")
    m.output("LOAD_OUT", m.delay(load, 115))
    path = []
    pulse, new = m.delay(load, 41, "load_0"), m.delay(n, 41, "bit_0")
    for k in range(8):
        if k:                                   # LOAD falls behind the word by a bit a stage
            pulse, new = m.delay(pulse, 7, f"load_{k}"), m.delay(new, 6, f"bit_{k}")
        mem, way = m.reg(f"mem_{k}"), m.reg(f"path_{k}")
        flip = m.reg(f"flip_{k}")               # the pulse one cell before the memory cell
        old = pulse & mem & ~flip              # a pulse that meets the cell as it is erased is lost
        toggle = m.wire(f"toggle_{k}", (pulse & new) ^ old)
        way.next = way ^ m.delay(toggle, 17 if k else 16)
        flip.next = m.delay(toggle, 26)
        mem.next = mem ^ flip
        path.append(way)
    east, _ = switch_cell(m, "0", m.delay(data, 69), path[0])
    east, _ = switch_cell(m, "1a", m.delay(east, 3), path[1])
    east, _ = switch_cell(m, "1b", m.delay(east, 1), path[1])
    x = m.delay(east, 2)
    for k in range(2, 8):
        east, north = switch_cell(m, str(k), x, path[k])
        straight = m.wire(f"straight_{k}", m.delay(east, 1) & ~path[k])
        loop = m.delay(north, 3 + (1 << k), f"loop_{k}")
        x = m.delay(m.delay(straight, 3) | loop, 1 if k < 7 else 2)
    m.output("Q", x)
    return m


# ---------------------------------------------------------------- adder

def half_adder(m, k, x, y, last, rest):
    """One stage: x xor y after 14 generations, x and y after 15, which is one bit later."""
    a, b = m.delay(x, 3, f"a_{k}"), m.delay(y, 3, f"b_{k}")
    agree = m.line(f"agree_{k}", ~(a ^ b), 3, init=0 if rest else 7)       # the XNOR cell
    total = m.delay(~agree.bit(2), 8 - last, f"sum_{k}")                   # the inverting cell
    both = m.delay(a, 9) & m.delay(b, 9)
    return total, m.delay(both, 3, f"carry_{k}")


def adder_8bit(rest=False):
    m = Model("adder_8bit", """Serial adder: S(t + 157) = bit of A + B; A, B and S are LSB first, a bit a generation.
Eight half adders in a row. The carry of a stage leaves it one generation, that is one bit,
after the sum, and is added by the next stage: a carry can travel eight bits, no further.
CO is the carry left over behind the last stage.
Start: the inverting cells excited (`agree` all ones), as on the sheet; no signal in the wires.""")
    x, y = m.input("A"), m.input("B")
    for k in range(8):
        x, y = half_adder(m, k, x, y, int(k == 7), rest)
        if k == 3:                              # rows 334 and 335, back west
            x, y = m.delay(x, 46, "return_sum"), m.delay(y, 46, "return_carry")
    m.output("S", x)
    m.output("CO", y)
    return m


# ---------------------------------------------------------------- binary to BCD

def bin_bcd(as_drawn=False):
    m = Model("bin_bcd", """BCD converter: a byte at IN from t on is three digits at OUT from t + 1929 on; shift-and-add-3.
Frames: start bit, two guard bits, data bits, LSB first; OUT: ones, tens, hundreds. The frame
of byte and digits runs round a loop, eight times. A pass adds 3 to the digits that are 5 or more and sends the
start bit back in 239 generations, the data bits in 240: that doubles their weights.
Ones in the guard bits jam the counter of the passes for good. Frame period at least 1703.
Start: loop empty, `passes` 0.""")
    entry = m.reg("entry", init=int(as_drawn))
    entry.next = m.input("IN")
    back = m.reg("back")                        # what comes round, last cell of the way back
    frame = m.output("LOOP", entry | back, "frame")

    # test: four neighbouring bits, read where a digit's bit 3 has just passed
    parted = m.reg("parted")                    # the start bit, parted from the frame
    mark = m.delay(parted, 99, "mark_ones")
    mark = m.wire("mark", mark | m.delay(mark, 4, "mark_tens"))
    bits = m.line("bits", frame, 4)
    big = m.wire("big", mark & (bits.bit(0) | (bits.bit(1) & (bits.bit(2) | bits.bit(3)))))
    fix = m.output("FIX", m.delay(big, 24), "fix")

    # the digit is cut out for four generations and goes to the adder with a 3
    swap = m.delay(fix, 22, "swap")
    cut = m.reg("cut")
    cut.next = cut ^ swap ^ m.delay(swap, 4)
    here = m.delay(frame, 51, "at_cut")
    x = m.wire("digit", here & cut)
    y = m.wire("three", m.delay(swap, 1) | m.delay(swap, 2))
    for k in range(3):                          # half adders, the carry one bit later
        x, y = m.delay(x ^ y, 14, f"sum_{k}"), m.delay(x & y, 15, f"carry_{k}")
    fixed = m.delay(x ^ y, 51, "fixed_digit")
    kept = m.delay(here & ~cut, 93, "kept")
    whole = m.delay(kept | fixed, 10, "whole")

    # the gate that lets the start bit through and then closes for 25 generations
    closed = m.reg("closed")
    first = m.wire("first", whole & ~closed)
    parted.next = first
    closed.next = (closed | m.delay(first, 2)) & ~m.delay(first, 27)
    rest = m.wire("rest", whole & closed)

    # the counter: a pass writes one cell, which takes a single one and four zeros
    hist = m.line("hist", first, 5)
    lone = m.wire("lone", hist.bit(3) & ~(hist.bit(4) | first | hist.bit(0) | hist.bit(1) | hist.bit(2)))
    jammed = m.reg("jammed")                    # ones closer together write a cell that blocks it
    jammed.next = jammed | (first & (hist.bit(0) | hist.bit(1) | hist.bit(2) | hist.bit(3)))
    lone = m.wire("counted", lone & ~jammed)
    passes = m.reg("passes", w=3)
    last = m.wire("last", lone & passes.eq(7))
    passes.next = m.mux(lone, passes + 1, passes)

    # the exit: open for 30 generations at the end of the eighth pass
    leaving = m.reg("leaving")
    leaving.next = (leaving | m.delay(last, 43)) & ~m.delay(last, 73)
    late = m.delay(rest, 49, "bits_back")       # one generation behind the start bit
    back.next = m.delay((m.delay(first, 48, "first_back") | late) & ~leaving, 36)
    m.output("OUT", m.delay(late & leaving, 45) | m.delay(last, 97))
    return m


MODELS = {
    "programmable-delay": Spec(programmable_delay, given={"the sheet's demonstration": {"D": list(range(2, 10)), "N": [2, 3], "LOAD": [2]}}, written=True),
    "adder-8bit": Spec(adder_8bit, given={"the sheet's demonstration": {"A": list(range(1, 8)), "B": [2]}},
                       variant={"start from rest": {"rest": True}},
                       skip={"first stage": "states two inner cells, (323, 330) and (323, 332), which are no ports"}, written=True),
    "bin-bcd": Spec(bin_bcd, given={"the sheet's demonstration": {"IN": list(range(2, 10))}},
                    variant={"the sheet's demonstration": {"as_drawn": True}},
                    skip={"full quiescence": "another start state: spurious signals circulate in the loop, which the model's registers do not describe"}, written=True),
}
