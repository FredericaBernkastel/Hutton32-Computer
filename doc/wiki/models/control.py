"""Models of the demultiplexers, the AND gate with pass-through, the T flip-flop without and
with reset, the edge detector, the half adder and the start-bit separators.

Start states. The page's model starts as the IP's main experiments do: the sheet's state with the
demonstration's signals taken out. Where these signals were taken out of the whole circuit
(edge detector, half adder) that is rest, with the inverting cells not excited; for the flip-flop with reset and
for the start-bit separators only the input wires were emptied.

Names. A `bolt` is a cell that closes a confluent cell while it is there; a `gate` is a cell that
lets it work while it is there. `write_*` is the special transmission cell that switches one."""
from rtl import Model, Spec


def toggled(m, name, init, *writes):
    """A cell that a special transmission cell writes when it is ground and erases when it is there."""
    cell = m.reg(name, init)
    flip = cell
    for w in writes:
        flip = flip ^ w
    cell.next = flip
    return cell


def demux2():
    m = Model("demux_1_2", """Demultiplexer 1:2: DATA goes to Y0 or Y1, 12 generations later; a CTL pulse switches.
A CTL pulse at t applies to DATA from t + 2 on. CTL may be 1 in every generation.
State: two bolt cells, of which one is there and closes its output.
Start: as drawn on the sheet, Y0 selected, wires empty.""")
    ctl, data = m.input("CTL"), m.input("DATA")
    write = m.delay(ctl, 10, "write")                   # (242, 34) and (242, 36)
    bolt_y0 = toggled(m, "bolt_y0", 0, write)           # (243, 34)
    bolt_y1 = toggled(m, "bolt_y1", 1, write)           # (243, 36)
    arrive = m.delay(data, 9, "arrive")                 # (244, 33) and (244, 37)
    m.output("Y0", m.delay(arrive & ~bolt_y0, 3))
    m.output("Y1", m.delay(arrive & ~bolt_y1, 3))
    return m


def demux4():
    m = Model("demux_1_4", """Demultiplexer 1:4: DATA goes to one of Y0..Y3, 34 generations later; a CTL pulse moves on.
A CTL pulse at t applies to DATA from t + 1 on. The order is Y0, Y1, Y2, Y3 and round.
For that, CTL pulses must be at least 2 generations apart. The model holds for closer ones too:
bits of DATA then leave at two outputs or at none, as in the cells.
State: eight bolt cells. The first stage sends DATA, and the CTL pulse itself, into the upper or
the lower branch; the pulse then switches the inner and the outer bolt of that branch.
Start: as drawn on the sheet, Y0 selected, wires empty.""")
    ctl, data = m.input("CTL"), m.input("DATA")
    # first stage: every pulse switches all four
    write = m.delay(ctl, 13, "write")
    data_bolt_upper = toggled(m, "data_bolt_upper", 0, write)       # (287, 28)
    data_bolt_lower = toggled(m, "data_bolt_lower", 1, write)       # (287, 36)
    ctl_bolt_upper = toggled(m, "ctl_bolt_upper", 0, write)         # (289, 30)
    ctl_bolt_lower = toggled(m, "ctl_bolt_lower", 1, write)         # (289, 34)
    ctl_arrive = m.delay(write, 1, "ctl_arrive")                    # (290, 31) and (290, 33)
    data_arrive = m.delay(data, 13, "data_arrive")                  # (286, 27) and (286, 37)

    def branch(name, ctl_bolt, data_bolt):
        """The second stage of one branch: its (inner, outer) output."""
        pulse = m.wire(f"ctl_{name}", ctl_arrive & ~ctl_bolt)
        bits = m.wire(f"data_{name}", data_arrive & ~data_bolt)
        write_inner = m.delay(pulse, 9, f"write_{name}_inner")
        write_outer = m.delay(write_inner, 1, f"write_{name}_outer")
        inner = toggled(m, f"bolt_{name}_inner", 1, write_inner)
        outer = toggled(m, f"bolt_{name}_outer", 0, write_outer)
        at_outer = m.delay(bits, 11, f"at_{name}_outer")
        at_inner = m.delay(at_outer, 1, f"at_{name}_inner")
        return m.delay(at_inner & ~inner, 9), m.delay(at_outer & ~outer, 10)

    upper_inner, upper_outer = branch("upper", ctl_bolt_upper, data_bolt_upper)
    lower_inner, lower_outer = branch("lower", ctl_bolt_lower, data_bolt_lower)
    m.output("Y0", upper_outer)
    m.output("Y1", lower_inner)
    m.output("Y2", upper_inner)
    m.output("Y3", lower_outer)
    return m


def and_tap():
    m = Model("and_tap", """AND gate with pass-through: Aout(t + 10) = A(t), and AB(t + 8) = A(t) AND B(t + 1).
B must arrive one generation after the bit of A it belongs to. No state but the wires.
Both outputs must be continued by a wire or end in a confluent cell.
Start: rest.""")
    a, b = m.input("A"), m.input("B")
    product = m.wire("product", m.delay(a, 3) & m.delay(b, 2))      # the confluent cell (326, 27)
    m.output("Aout", m.delay(a, 10))
    m.output("AB", m.delay(product, 5))
    return m


def t_flip_flop():
    m = Model("t_flip_flop", """T flip-flop: Q is the parity of the pulses on T, 8 generations later.
Q is a level: 1 in every generation while on. T may be 1 in every generation.
State: the gate cell, which makes the output cell a source of ones while it is there.
Start: rest, off.""")
    t = m.input("T")
    write = m.delay(t, 4, "write")                      # (372, 21)
    gate = toggled(m, "gate", 0, write)                 # (372, 20)
    m.output("Q", m.delay(gate, 3))                     # XNOR of two zeros in (373, 20)
    return m


def t_flip_flop_reset(loop_full=True):
    m = Model("t_flip_flop_reset", """T flip-flop with reset: T inverts Q, R clears it, 9 generations later.
T together with R inverts. Q is a level: 1 in every generation while on.
State: the gate cell, and a loop of 5 bits that supplies the ones. T also puts a one into it.
LOOP is the loop's cell where T enters; the shift register holds its last 5 generations.
Start: off, input wires empty, the loop full of ones as drawn on the sheet.""")
    toggle, reset = m.input("T", "toggle"), m.input("R", "reset")
    entry = m.reg("loop_entry", int(loop_full))         # (372, 32)
    loop = m.line("loop", entry, 5, init=31 if loop_full else 0)    # its last 5 generations
    entry.next = m.delay(toggle, 2) | loop.bit(3)       # once round, or a one from T
    write = m.delay(toggle, 6, "write")                     # (374, 33)
    erase = m.delay(reset, 6, "erase")                    # the confluent cell (375, 34)
    gate = m.reg("gate")                                # (375, 33)
    gate.next = m.mux(gate, ~(write | erase), write)
    m.output("Q", m.delay(loop.bit(4) & gate, 2))       # the confluent cell (375, 32)
    m.output("LOOP", entry, name="loop_entry")
    return m


def edge_detector():
    m = Model("edge_detector", """Edge detector: POSEDGE(t + 17) = X(t) AND NOT X(t - 1), the first one of a run of ones;
NEGEDGE(t + 17) = X(t) AND NOT X(t + 1), the last one of a run.
No state but the wires: a copy of X meets the inverse of a copy one generation apart.
Start: rest, the inverting cells not excited.""")
    x = m.input("X")
    rise_not = m.delay(~m.delay(x, 6), 3, "rise_not")               # (174, 64), to (174, 63)
    rise = m.wire("rise", m.delay(x, 8) & rise_not)                 # (174, 62)
    fall_not = m.delay(~m.delay(x, 7), 3, "fall_not")               # (175, 66), to (175, 67)
    fall = m.wire("fall", m.delay(x, 11) & fall_not)                # (175, 68)
    m.output("POSEDGE", m.delay(rise, 9))
    m.output("NEGEDGE", m.delay(fall, 6))
    return m


def half_adder(drawn=False):
    m = Model("half_adder", """Half adder: S(t + 16) = A(t) XOR B(t), C(t + 16) = A(t) AND B(t).
No state but the wires. The sum is an XNOR cell followed by an inverting cell.
Start: rest. The inverter then sends three ones, at S in generations 10 to 12, before the first
stage's output reaches it.""")
    a, b = m.input("A"), m.input("B")
    agree = m.wire("agree", ~(m.delay(a, 3) ^ m.delay(b, 3)))       # the XNOR cell (275, 111)
    at_inverter = m.line("agree_line", agree, 3, init=7 if drawn else 0).bit(2)     # (276, 111)
    differ = m.wire("differ", ~at_inverter)                         # the inverting cell (277, 111)
    carry = m.wire("carry", m.delay(a, 12) & m.delay(b, 12))        # the AND cell (281, 112)
    m.output("S", m.delay(differ, 10))
    m.output("C", m.delay(carry, 4))
    return m


def start_bit_separator(n, rest=False):
    # generations: detector to gate opening, to the bolt's first switch, to STB; IN to the bolt, on to D
    opens, bolts, strobe, reach, leave = {8: (10, 9, 17, 17, 4), 16: (18, 10, 18, 18, 6)}[n]
    late = {8: "STB(t + 24) for the start bit IN(t); D(t + 21) = IN(t) for the data bits, so STB marks d0.",
            16: "STB(t + 25) for the start bit IN(t); D(t + 24) = IN(t) for the data bits: d0 is 2 after STB."}[n]
    m = Model(f"start_bit_separator_{n}", f"""Start-bit separator: takes frames with {n} data bits apart into strobe and data.
A frame, in time order: the start bit 1, two guard bits 0, {n} data bits, d0 first.
{late}
Frames may follow each other every {n + 3} generations. The model holds for any stream of bits.
State: the gate cell, there while the circuit waits for a start bit and gone for {n}
generations after one; the bolt cell, there for the one generation that keeps it out of D.
Start: as drawn on the sheet, waiting, the line empty, the detector's inverters excited.""")
    x = m.input("IN")
    idle = m.line("idle", ~m.delay(x, 3), 4, init=0 if rest else 15).bit(3)     # first inverter
    gate = m.reg("gate", 1)
    detect = m.wire("detect", ~idle & gate)                         # second inverter, while gated
    close = m.delay(detect, 2, "close")
    reopen = m.delay(detect, opens, "reopen")
    gate.next = m.mux(gate, ~(close | reopen), reopen)
    write_bolt = m.delay(detect, bolts, "write_bolt")
    erase_bolt = m.delay(write_bolt, 1, "erase_bolt")
    bolt = toggled(m, "bolt", 0, write_bolt | erase_bolt)
    m.output("STB", m.delay(detect, strobe))
    m.output("D", m.delay(m.delay(x, reach) & ~bolt, leave))
    return m


FROM_REST = {name: {"rest": True} for name in ("start from rest", "first frame after a start from rest", "frame too early after a start from rest")}
DEMO = "the sheet's demonstration"


MODELS = {
    "demux-1-2": Spec(demux2),
    "demux-1-4": Spec(demux4, written=True),
    "and-tap": Spec(and_tap, skip={"open output": "the last cell builds new cells into the ground: construction, which changes the circuit"}),
    "t-flip-flop": Spec(t_flip_flop, given={DEMO: {"T": [1, 2]}}),
    "t-flip-flop-reset": Spec(t_flip_flop_reset, given={DEMO: {"T": [1], "R": [2]}},
                      variant={"empty loop": {"loop_full": False}, "empty loop, random pulses": {"loop_full": False}}),
    "edge-detector": Spec(edge_detector, given={DEMO: {"X": [1, 3, 4, 5, 6]}}),
    "half-adder": Spec(half_adder, given={DEMO: {"A": [2, 4], "B": [3, 4]}}, variant={DEMO: {"drawn": True}}),
    "start-bit-separator-8": Spec(lambda **k: start_bit_separator(8, **k), variant=FROM_REST,
                            given={DEMO: {"IN": [2, *range(5, 14), *range(16, 24)]}}),
    "start-bit-separator-16": Spec(lambda **k: start_bit_separator(16, **k), variant=FROM_REST,
                             given={DEMO: {"IN": [2, *range(5, 22), *range(24, 40)]}}),
}
