"""Models of the delays, clock generators, single-pulse gates, line converter and join (`ips/timing.py`).

Start states: the delays, the single-pulse gate and the join start at rest, which is the sheet's own
state without the demonstration's signals. The clocks start as drawn, running. The gate with
re-arm and the line converter start as drawn with an empty input wire: their inverting cells are excited."""
from ips.timing import CLOCKS
from rtl import Model, Spec


def wire_delay(name, latency, doc):
    def build():
        m = Model(name, f"OUT(t + {latency}) = IN(t), for any stream.\n{doc}\nStarts empty.")
        m.output("OUT", m.delay(m.input("IN"), latency, "line_end"))
        return m
    return build


def delay_13289():
    m = Model("delay_13289", "OUT(t + 13324) = IN(t), for single pulses at least 13316 generations apart.\n"
              "A pulse circles in a ring of 110 generations. Two counters of 11 in series count its turns;\n"
              "each fills a break of ten cells, a cell a pulse, and lets the 11th pulse through.\n"
              "The output opens the ring; the pulse left in it closes the ring again and is used up.\n"
              "`built_1`, `built_2`: cells built in the two breaks. `open`: the ring's cell (77, 54) is gone.\n"
              "Not modelled: a pulse 13305 to 13315 generations after the last can break the ring for good.\n"
              "Starts at rest: ring empty, breaks empty, ring closed.")
    returning = m.reg("returning")                                  # the ring's pulse, back at the entry
    at_end = m.delay(m.wire("entering", m.input("IN") | returning), 52, "at_joint")       # cell (76, 54)
    open_ = m.reg("open")
    rebuilding = m.line("rebuilding", m.wire("rebuild", at_end & open_), 5)
    turn = m.delay(m.wire("passes_joint", at_end & ~open_ & rebuilding.eq(0)), 4, "turn")
    returning.next = m.delay(turn, 53)

    def counter(n, pulse):
        built = m.reg(f"built_{n}", w=4)
        full = m.wire(f"full_{n}", built.eq(10))
        built.next = m.mux(pulse, m.mux(full, 0, built + 1), built)
        return m.wire(f"through_{n}", pulse & full)

    carry = m.delay(counter(1, turn), 18, "carry")
    out = m.delay(counter(2, carry), 50, "out_pulse")
    stop = m.delay(out, 30, "stop_pulse")
    open_.next = stop | (open_ & ~rebuilding.bit(3))
    m.output("OUT", out)
    m.output("RING", turn)
    m.output("CARRY", carry)
    m.output("STOP", stop)
    return m


def clock(cap, ring, period, phase, latency):
    n = cap.split()[0]
    pulses = ring // period

    def build(rest=False):
        every = "every generation" if period == 1 else f"every {period} generations"
        m = Model(f"clock_{n}", f"Y is 1 {every}: a ring of {ring} generations with {pulses} pulse{'s' if pulses > 1 else ''} in it.\n"
                  f"Y(t) = Y(t - {ring}) OR START(t - {latency}). START is an optional input, not wired on the sheet.\n"
                  "`head` is the ring's place at Y, `ring` the places behind it. Starts as drawn, running.")
        on = lambda t: not rest and t % period == phase
        head = m.reg("head", init=on(0))
        loop = m.line("ring", head, ring - 1, init=sum(1 << (k - 1) for k in range(1, ring) if on(-k)))
        head.next = loop.bit(ring - 2) | m.delay(m.input("START"), latency - 1, "joining")
        m.output("Y", head)
        return m
    empty = ("from rest", "started with one pulse", "started as drawn", "any word repeats", "a pulse on a pulse")
    return Spec(build, variant={e: {"rest": True} for e in empty})


def single_pulse_gate():
    m = Model("single_pulse_gate", "Y(t + 7) = IN(t) for the first pulse only; every later one is stopped.\n"
              "`gate`: the wire cell (187, 20) is there. The signal's own copy destroys it, for good.\n"
              "Starts with the gate there and the wires empty.")
    gate = m.reg("gate", init=1)
    arriving = m.delay(m.input("IN"), 6, "arriving")
    gate.next = gate & ~arriving
    m.output("Y", m.delay(m.wire("passing", arriving & gate), 1))
    return m


def single_pulse_gate_rearm(rest=False):
    m = Model("single_pulse_gate_rearm", "Y(t + 7) = IN(t) while the gate is there. The first pulse out removes it; RST toggles it.\n"
              "`gate`: the cell (193, 34) is there, and the second inverter works.\n"
              "Two more bits are on their way when the gate goes: a window of 3 generations.\n"
              "Starts as drawn: gate there, both inverters excited, wires empty.")
    signal = m.line("in_path", m.input("IN"), 4, init=15 if rest else 0).bit(3)
    build = m.delay(m.input("RST"), 4, "build")                     # the special line's end (192, 34)
    gate = m.reg("gate", init=1)
    leaving = m.delay(m.wire("inverted_twice", signal & gate), 2, "leaving")
    gate.next = m.mux(gate, ~(leaving | build), build)
    m.output("Y", m.delay(leaving, 1))
    return m


def line_converter(rest=False, filled=False):
    m = Model("line_converter", "Y(t + 27) = A(t), for any stream; X'(t + 2) = X(t), a wire that crosses the line.\n"
              "`place`: the cell (258, 65) is there. Each one of the stream builds or destroys it.\n"
              "The receiver compares the place with itself a generation ago: a change is a one.\n"
              "Starts as drawn: place empty, line empty, the two inverting cells excited.")
    line = m.delay(m.input("A"), 10, "line_end")
    place = m.reg("place", init=filled)
    place.next = place ^ line
    sensed = m.delay(place, 7, "sensed")
    unchanged = m.wire("unchanged", ~(sensed ^ m.delay(sensed, 1, "sensed_before")))    # XNOR (263, 65)
    path = m.line("unchanged_path", unchanged, 6, init=0 if rest else 63)
    m.output("Y", m.delay(m.wire("changed", ~path.bit(5)), 3))                          # NOT (266, 65)
    m.output("LINE", line)
    m.output("X'", m.delay(m.input("X"), 2))
    return m


def join():
    m = Model("join", "Y(max(tA, tB) + 13) = 1 for one pulse on A at tA and one on B at tB, in either order.\n"
              "`bolt_a`, `bolt_b`: the cells (411, 16), (411, 18) are there and hold the output cell shut.\n"
              "A pulse removes its own bolt; the one that finds both gone goes through and brings both back.\n"
              "Starts at rest: both bolts there.")
    a, b = m.input("A"), m.input("B")
    bolt_a, bolt_b = m.reg("bolt_a", init=1), m.reg("bolt_b", init=1)
    arriving = m.wire("arriving", m.delay(a, 7) | m.delay(b, 7))
    fire = m.wire("fire", arriving & ~bolt_a & ~bolt_b)
    restore = m.delay(fire, 10, "restore")
    bolt_a.next = bolt_a ^ (m.delay(a, 6) | restore)
    bolt_b.next = bolt_b ^ (m.delay(b, 6) | restore)
    m.output("Y", m.delay(fire, 6))
    return m


STRAIGHT = {"straight wire in its place": "the circuit's cells replaced by a straight wire: a different circuit"}

MODELS = {
    "delay-1": Spec(wire_delay("delay_1", 3, "Two cells apart; the confluent cell between adds one generation."), skip=STRAIGHT),
    "delay-2": Spec(wire_delay("delay_2", 5, "Three cells apart; the detour adds two generations."), skip=STRAIGHT),
    "delay-51": Spec(wire_delay("delay_51", 60, "Nine cells apart; the folded wire with its 15 confluent cells adds 51."), skip=STRAIGHT),
    "delay-13289": Spec(delay_13289, skip={
        **STRAIGHT,
        "two pulses in a row": "pulses in consecutive generations are a different construction order at the breaks: outside the model's stated range",
        "broken by a pulse too early": "the second pulse changes a cell of the ring for good: a different circuit from then on",
    }, written=True),
    **{f"clock-{cap.split()[0]}": clock(cap, ring, period, phase, lat) for cap, _, ring, period, phase, _, lat, _ in CLOCKS},
    "single-pulse-gate": Spec(single_pulse_gate, given={"as drawn": {"IN": [1, 2, 3]}, "a pulse after the drawn ones": {"IN": [1, 2, 3]}}),
    "single-pulse-gate-rearm": Spec(single_pulse_gate_rearm, given={"as drawn": {"IN": [1, 4, 5, 6]}},
                           variant={"from rest": {"rest": True}, "closed after a start from rest": {"rest": True}}),
    "line-converter": Spec(
        line_converter, given={"as drawn": {"A": [1, 3, 4, 7, 8, 9]}},
        variant={"from rest": {"rest": True}, "place filled at the start": {"filled": True}},
        skip={"crossing wire as drawn": "the wire's open end is built on: the circuit changes its cells",
              "line in contact": "a tenth cell of special line set in (258, 65): a different circuit"}),
    "join": Spec(join, given={"as drawn": {"A": [2], "B": [8]}}),
}
