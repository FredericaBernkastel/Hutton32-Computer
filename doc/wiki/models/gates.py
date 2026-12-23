"""Models of the logic gates. The start state is rest: every signal taken out, as in the gates'
experiments. An inverting confluent cell is then a source of ones from the first generation, and
the split of each latency into its stages is what reproduces the gates' start-up outputs."""
from rtl import Model, Spec


def gate_not():
    m = Model("gate_not", "NOT: Y(t + 7) = NOT A(t). A source of ones while A is 0.")
    a = m.input("A")
    m.output("Y", m.delay(~a, 7))
    return m


def gate_or():
    m = Model("gate_or", "OR: Y(t + 3) = A(t) OR B(t). Two wires that end in one cell.")
    a, b = m.input("A"), m.input("B")
    m.output("Y", m.delay(a | b, 3))
    return m


def gate_and():
    m = Model("gate_and", "AND: Y(t + 4) = A(t) AND B(t). One confluent cell.")
    a, b = m.input("A"), m.input("B")
    m.output("Y", m.delay(m.delay(a, 1) & m.delay(b, 1), 3))
    return m


def gate_xor():
    m = Model("gate_xor", "XOR: Y(t + 10) = A(t) XOR B(t). An XNOR cell, then an inverting cell.\nFrom rest the inverter sends six ones before the first stage's output reaches it.")
    a, b = m.input("A"), m.input("B")
    agree = m.wire("agree", ~(m.delay(a, 1) ^ m.delay(b, 1)))      # the XNOR cell (34, 57)
    m.output("Y", m.delay(~m.delay(agree, 6), 3))                  # the inverting cell (37, 57)
    return m


def gate_nand():
    m = Model("gate_nand", "NAND: Y(t + 11) = NOT (A(t) AND B(t)). The AND cell, then the NOT.")
    a, b = m.input("A"), m.input("B")
    both = m.wire("both", m.delay(a, 1) & m.delay(b, 1))           # the AND cell (32, 69)
    m.output("Y", m.delay(~m.delay(both, 3), 7))                   # the NOT of (34, 69)
    return m


def gate_xnor():
    m = Model("gate_xnor", "XNOR: Y(t + 4) = NOT (A(t) XOR B(t)). One confluent cell between two facing inputs.")
    a, b = m.input("A"), m.input("B")
    m.output("Y", m.delay(~(m.delay(a, 1) ^ m.delay(b, 1)), 3))
    return m


MODELS = {
    "gate-not": Spec(gate_not), "gate-or": Spec(gate_or), "gate-and": Spec(gate_and),
    "gate-xor": Spec(gate_xor), "gate-nand": Spec(gate_nand),
    "gate-xnor": Spec(gate_xnor, skip={"west side cell removed": "a cell is taken out: another circuit, an AND"}),
}
