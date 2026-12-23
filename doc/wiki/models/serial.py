"""Models of the serial circuits: address decoder, equality comparator, sequence
detectors, time-interval counter. The start state is rest: every signal taken out, every switch cell
as the sheet draws it. "The sheet's own signal" is covered by giving the inputs what the sheet has in the wires; the rest of each circuit is
at rest there, but for inverters that have already filled their wires, which no output shows."""
from rtl import Model, Spec


def address_decoder():
    m = Model("address_decoder", """\
Serial address decoder, one stage: removes d0, the first bit in time, from a word.
The strobe comes with d0. With b = d0, STBb fires 37 generations later and the rest of the word,
d1 first, leaves on Qb, 36 generations after D.
State: `blocked`, the switch: 0 = Q0 open, 1 = Q1 open. d0 = 1 sets it for 17 generations.
Starts at rest, Q0 open. Exact when two strobes are at least 7 generations apart.""")
    stb, d = m.input("STB"), m.input("D")
    chosen = m.wire("chosen", m.delay(stb, 3, "stb_and") & m.delay(d, 3, "d_and"))       # the AND (88, 316)
    # the wire cell (90, 314) in the path of STB0: destroyed when d0 = 1, rebuilt by STB itself
    destroyed = m.delay(chosen, 7, "destroyed")
    ground = m.delay(destroyed, 1, "ground")
    in_cell = m.delay(m.delay(stb, 11, "stb_at_cell") & ~ground, 1, "stb_in_cell")
    m.output("STB0", m.delay(in_cell & ~destroyed, 25))
    # the pulse and its copy through the delay line, at (100, 316); each toggles the switch
    first = m.delay(chosen, 19, "set_pulse")
    second = m.delay(first, 17, "reset_pulse")
    toggle = m.delay(first | second, 5, "toggle")                                          # (103, 315), (103, 317)
    blocked = m.reg("blocked")                                                             # (104, 315) stands
    blocked.next = blocked ^ toggle
    d_at_1 = m.delay(d, 27, "d_at_switch1")
    d_at_0 = m.delay(d_at_1, 2, "d_at_switch0")
    m.output("Q0", m.delay(d_at_0 & ~blocked, 7))
    m.output("STB1", m.delay(chosen, 34))
    m.output("Q1", m.delay(d_at_1 & blocked, 9))
    return m


def final_stage():
    m = Model("address_decoder_final", """\
Serial address decoder, final stage: STB0(t + 16) = STB(t) AND NOT D(t), Q1(t + 16) = D(t).
State: `block`, a cell that one pulse builds and the next destroys; it stops STB only in
the generation in which it is new. D gives two pulses, so `block` lasts one generation.
Starts at rest, no cell. Exact for every input; the function holds while ones of D are apart.""")
    stb, d = m.input("STB"), m.input("D")
    d_9 = m.delay(d, 9, "d_pulse")
    pulse = m.wire("pulse", d_9 | m.delay(d_9, 1, "d_pulse_again"))        # the special cell (90, 361)
    block = m.reg("block")                                                 # the cell (91, 361)
    block.next = block ^ pulse
    fresh = m.reg("fresh")
    fresh.next = pulse & ~block
    m.output("STB0", m.delay(m.delay(stb, 10, "stb_at_block") & ~fresh, 6))
    m.output("Q1", m.delay(d, 16))
    return m


def serial_comparator():
    m = Model("serial_comparator", """\
Serial equality comparator, 8 bits: EQ(t + 38) = STB_IN(t) AND A(t + i) = B(t + i) for i = 0..7.
STB_OUT(t + 38) = STB_IN(t). STB_IN comes with d0. No state but the wires.
Three stages double the length compared: g1 spans 2 bits, g2 spans 4, g3 spans 8.
Starts at rest, wires empty.""")
    stb, a, b = m.input("STB_IN"), m.input("A"), m.input("B")
    agree = m.wire("agree", ~(m.delay(a, 4) ^ m.delay(b, 4)))              # the XNOR (220, 303)
    g1 = m.wire("g1", m.delay(agree, 8) & m.delay(agree, 9))               # (224, 303)
    g2 = m.wire("g2", m.delay(g1, 5) & m.delay(g1, 7))                     # (228, 303)
    g3 = m.wire("g3", m.delay(g2, 7) & m.delay(g2, 11))                    # (232, 303)
    stb_gate = m.delay(stb, 34, "stb_at_gate")
    m.output("STB_OUT", m.delay(stb_gate, 4))
    m.output("EQ", m.delay(stb_gate & m.delay(g3, 3), 4))                  # (234, 303)
    return m


def linear_detector(sequence="10110111"):
    m = Model("sequence_detector_linear", f"""\
Sequence detector, linear: Y(t + 55) = 1 when D(t) .. D(t + 7) = {' '.join(sequence)}.
The bit at t arrives first. State: only the wires, a rail with the stream, one with its inverse.
The rails take 5 generations a tap, the chain of ANDs 6: each tap meets the next bit.
Starts at rest, both rails empty.""")
    d = m.input("D")
    upper = m.line("upper_rail", d, 45)                                    # row 426
    lower = m.line("lower_rail", ~m.delay(d, 3, "d_at_not"), 42)           # row 430, after the NOT (199, 429)
    found = None
    for k, bit in enumerate(sequence):
        tap = upper.bit(9 + 5 * k) if bit == "1" else lower.bit(6 + 5 * k)
        found = m.wire(f"match{k + 1}", tap if found is None else m.delay(found, 6) & tap)
    m.output("Y", m.delay(found, 3))
    return m


def tree_detector():
    m = Model("sequence_detector_tree", """\
Sequence detector, tree.
Y(t + 42) = 1 when D(t) .. D(t + 7) = 1 0 1 1 0 1 1 1.
The bit at t arrives first. No state but the wires.
Three detectors of two bits, each result used twice: 01 at bits 1 and 4, 10 at 0 and 3,
11 at 2 and 6. Starts at rest, wires empty.""")
    d = m.input("D")
    not_a = m.wire("not_a", ~m.delay(d, 10))                               # the NOT (210, 490)
    not_b = m.wire("not_b", ~m.delay(d, 6))                                # the NOT (210, 494)
    pair01 = m.wire("pair01", m.delay(not_a, 6) & m.delay(d, 15))          # (213, 490)
    d_12 = m.delay(d, 12)
    d_13 = m.delay(d_12, 1, "d_13")
    pair10 = m.wire("pair10", d_13 & m.delay(not_b, 6))                    # (213, 494)
    pair11 = m.wire("pair11", d_13 & d_12)                                 # (211, 499)
    twice01 = m.wire("twice01", m.delay(pair01, 8) & m.delay(pair01, 11))  # (217, 490)
    twice10 = m.wire("twice10", m.delay(pair10, 9) & m.delay(pair10, 12))  # (217, 495)
    twice11 = m.wire("twice11", m.delay(pair11, 11) & m.delay(pair11, 15))  # (217, 499)
    upper = m.wire("upper", m.delay(twice01, 4) & m.delay(twice10, 7))     # (219, 491)
    m.output("Y", m.delay(m.delay(upper, 7) & m.delay(twice11, 9), 3))     # (221, 495)
    return m


def pair_detectors():
    m = Model("sequence_detector_pairs", """\
Sequence detectors, 2 bits, four independent circuits: Yab fires when a, then b arrived.
Latency from the first bit: 15 (Y00), 14 (Y01), 15 (Y10), 12 (Y11). No state but the wires.
Starts at rest, wires empty: Y00 is 1 from generation 15 on while its input is 0.""")
    d00, d01, d10, d11 = (m.input("D" + p) for p in ("00", "01", "10", "11"))
    inv00 = m.wire("inv00", ~d00)                                          # the NOT (188, 464)
    inv01 = m.wire("inv01", ~m.delay(d01, 4))                              # the NOT (190, 468)
    inv10 = m.wire("inv10", ~m.delay(d10, 4))                              # the NOT (190, 473)
    m.output("Y00", m.delay(m.delay(inv00, 12) & m.delay(inv00, 11), 3))
    m.output("Y01", m.delay(m.delay(inv01, 6) & m.delay(d01, 9), 4))
    m.output("Y10", m.delay(m.delay(d10, 11) & m.delay(inv10, 6), 4))
    m.output("Y11", m.delay(m.delay(d11, 9) & m.delay(d11, 8), 3))
    return m


def interval_counter():
    m = Model("interval_counter", """\
Time-interval counter: with START at a and STOP at b, STB(b + 78) = 1 and Q(b + 78 + i) = bit i of
(b - a) mod 32, i = 0..4, LSB first. Next START at b + 13 or later.
State: `gate`, 1 for b - a + 1 generations, and five toggles `odd`, each halving the burst of
ones it gets; the read-out finds bit k = NOT odd k, then clears the toggle.
Starts at rest, gate and toggles 0. Exact for every input, also outside the valid range.""")
    start, stop = m.input("START"), m.input("STOP")
    gate = m.reg("gate")                                                   # the cell (310, 429)
    gate.next = gate ^ (m.delay(start, 3) | m.delay(stop, 4))
    burst = m.delay(gate, 12, "burst0")
    probe = m.delay(stop, 18, "probe0")
    sent = None
    for k in range(5):
        odd = m.reg(f"odd{k}")                                             # (317 + 6k, 428)
        bit = m.wire(f"bit{k}", probe & ~m.delay(odd, 1, f"odd{k}_before"))
        clear = m.delay(m.delay(probe, 1, f"probe{k}_after") & odd, 9, f"clear{k}")
        odd.next = odd ^ (burst | clear)
        sent = bit if sent is None else m.wire(f"sent{k}", m.delay(sent, 11) | bit)    # the output line, row 436
        if k < 4:
            burst = m.delay(burst & ~odd, 12, f"burst{k + 1}")             # every second pulse goes on
            probe = m.delay(probe, 12, f"probe{k + 1}")
    m.output("STB", m.delay(probe, 12))
    m.output("Q", m.delay(sent, 16))
    return m


OWN = "the sheet's own signal"
MODELS = {
    "address-decoder": Spec(
        address_decoder,
        given={OWN: {"STB": [2, 20], "D": [*range(2, 18), 21, 22]}},
        skip={"strobes 3 apart damage the circuit": "two strobes less than 7 generations apart build a wrong cell: a damaged circuit, outside the model's stated range"}),
    "address-decoder-final": Spec(final_stage, given={OWN: {"STB": [1], "D": [1]}}),
    "serial-comparator": Spec(serial_comparator, given={OWN: {
        "STB_IN": [0, 8], "A": [0, 2, 3, 5, 6, 8, 10, 11, 13, 14, 15], "B": [0, 2, 3, 5, 6, 7, 8, 10, 11, 13, 14, 15]}}, written=True),
    "sequence-detector-linear": Spec(
        linear_detector, given={OWN: {"D": [2, 4, 5, 7, 8, 9]}},
        variant={"another sequence": {"sequence": "11110111"}}, written=True),
    "sequence-detector-tree": Spec(tree_detector, given={OWN: {"D": [1, 3, 4, 6, 7, 8]}}, written=True),
    "sequence-detector-pairs": Spec(pair_detectors, written=True),
    "interval-counter": Spec(interval_counter, given={OWN: {"START": [1], "STOP": [32]}}, written=True),
}
