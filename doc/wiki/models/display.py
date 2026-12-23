"""Models of the seven-segment digits: the two latches, and the digits as seven latches behind
their path delays. The start state is the experiments' own: every segment dark (all gates ground),
no pulse in the wires, the source rings full."""
from ips.display import RST_A, SEG, SET_A
from rtl import Model, Spec


def source(m, full=True):
    """The ring whose confluent cell offers a one in every generation, unless it was emptied."""
    ring = m.reg("ring", init=int(full))
    ring.next = ring
    return ring


def toggle(m, ring, t, rst, s, r, p=""):
    """The latch of the first digit. `s`, `r`: generations from `t` and `rst` to the gate's
    change. Returns the gate's presence and the first cell of the segment's feed."""
    gate = m.reg(p + "gate")
    fed = m.delay(gate & ring, 1, p + "fed")                   # the ring excites a gate that stands
    light = m.wire(p + "light", gate & fed)                    # unless it is removed just then
    read = m.delay(light, 7, p + "read")                       # the light, back at the reset's AND
    clear = m.wire(p + "clear", m.delay(rst, r - 8, p + "rst_at") & read if r > 8 else rst & read)
    write = m.wire(p + "write", m.delay(t, s - 1, p + "t_at") | m.delay(clear, 7, p + "clear_at"))
    gate.next = gate ^ write                                   # the special cell builds or removes
    return gate, m.delay(light, 1)


def clearing(m, t_at, rst_at, p="", full=True):
    """The latch of the second and third digit. `t_at`, `rst_at`: the special cell and the
    confluent cell beside the gate, in the generation before the gate changes."""
    gate = m.reg(p + "gate")
    gate.next = m.mux(t_at, ~gate, gate & ~rst_at)
    source = m.reg(p + "source", init=int(full))               # the ring's confluent cell
    ring = m.line(p + "ring", source, 4, init=0b1111 if full else 0)
    source.next = ring.bit(3) | m.delay(t_at, 1, p + "refill")  # a pulse on T enters the ring too
    valve = m.delay(gate & source, 1, p + "valve")             # the confluent cell, crossing
    return gate, m.delay(valve, 1)


def latch_toggle(full=True):
    m = Model("seg_latch_toggle", """Segment latch: T toggles it, RST turns it off by toggling it if it was lit.
State: `gate`, the cell that joins the source ring to the segment (1: it stands, 0: ground).
RST meets the segment's own light, 7 generations old, in an AND; the result toggles the gate.
OUT is the first cell of the segment's feed; GATE is 1 while the gate stands.
Start: dark, no signal in the wires, the ring full.""")
    t, rst = m.input("T"), m.input("RST")
    gate, feed = toggle(m, source(m, full), t, rst, 5, 8)
    m.output("OUT", feed)
    m.output("GATE", gate)
    return m


def latch_clear(full=True):
    m = Model("seg_latch_clear", """Segment latch: T toggles it, RST clears it; T wins when both reach the gate together.
State: `gate`, the cell beside the valve (1: it stands, 0: ground), and the source ring, five
signals that go round in 5 generations (`source`, `ring`); a pulse on T refills a lost one.
`valve` is the confluent cell that lets the source ring's ones cross while the gate stands.
OUT is the first cell of the segment's feed; GATE is 1 while the gate stands.
Start: dark, no signal in the wires, the ring full.""")
    t, rst = m.input("T"), m.input("RST")
    gate, feed = clearing(m, m.delay(t, 6, "t_at"), m.delay(rst, 6, "rst_at"), full=full)
    m.output("OUT", feed)
    m.output("GATE", gate)
    return m


def digit_a():
    m = Model("seven_segment_a", """Seven-segment digit, unequal paths: a pulse on X toggles segment X, RST darkens all that are lit.
Each segment is a toggle latch with read-back reset behind its own input and reset path.
State: one gate a segment (`a_gate` .. `g_gate`); `ring` stands for the seven source rings.
YX is the first cell of the feed of segment X: the segment is lit while it is 1.
Start: all segments dark, no signal in the wires, the rings full.""")
    ins = {k: m.input(k) for k in SEG}
    rst, ring = m.input("RST"), source(m)
    for i, k in enumerate(SEG):
        m.output("Y" + k, toggle(m, ring, ins[k], rst, SET_A[i], RST_A[i], k + "_")[1])
    return m


def compact(name, first):
    def build(full=True):
        m = Model(name, first + """
RST and a word on A..G in one generation load the word; without RST a pulse on X toggles X.
Every input takes 189 generations to its gate and RST takes 188, so the clear comes first.
State a segment: `x_gate`, and the source ring (`x_source`, `x_ring`), 5 signals that go round.
YX is the first cell of the feed of segment X: the segment is lit while it is 1.
Start: all segments dark, no signal in the wires, the rings full.""")
        ins = {k: m.input(k) for k in SEG}
        rst = m.input("RST")
        rst_at = m.delay(rst, 187, "rst_at")
        for k in SEG:
            m.output("Y" + k, clearing(m, m.delay(ins[k], 188, k + "_t_at"), rst_at, k + "_", full)[1])
        return m
    return build


def drawn(*groups):
    """The pulses the sheet draws in the first cells of the input wires."""
    keys = [k for g in groups for k in ([g] if g == "RST" else g)]
    return {"the sheet's own state": {k: [0] for k in keys}}


EMPTY = {"full": False}

MODELS = {
    "seg-latch-toggle": Spec(latch_toggle, variant={"source ring emptied": EMPTY}),
    "seg-latch-clear": Spec(latch_clear, variant={
        "source ring emptied, T once": EMPTY, "source ring emptied, T five times": EMPTY,
        "source ring emptied, random pulses": EMPTY}),
    "seven-segment-a": Spec(digit_a, given=drawn("GFEDCA"), written=True),
    "seven-segment-b": Spec(compact("seven_segment_b", "Seven-segment digit, compact, with equal paths."), given=drawn("GFEDCBA", "RST"),
                            variant={"source rings emptied, five pulses": EMPTY}, written=True),
    "seven-segment-c": Spec(compact("seven_segment_c", "Seven-segment digit, compact and filled: the same circuit as seven_segment_b."),
                            given=drawn("GFEDCBA", "RST"),
                            variant={"source rings emptied, five pulses": EMPTY}, written=True),
}
