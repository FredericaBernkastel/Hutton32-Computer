"""LOGIC GATES: NOT, OR, AND, XOR, NAND, XNOR (frame x 0..55, y 0..84)."""
from ip import IP, Port, Experiment, Pitfall, Remark, at

GROUP = "Logic gates"
# the four input pairs as two streams, a bit a generation, and a longer pair for the diagrams
A4, B4 = "0011", "0101"
AL, BL = "0011010111", "0101001101"


def fn(f, a, b):
    return "".join("1" if f(x == "1", y == "1") else "0" for x, y in zip(a, b))


def two_input(id, name, y, core, a, b, out, latency, f, idle, summary, operation, limits=(), startup=None, findings=()):
    """A gate of two inputs on the sheet's row `y` (the demonstration's wires run from x = 28 to
    the terminator at x = 43). `latency`: from either input port to the output port."""
    t0 = 16
    want = lambda sa, sb: [t0 + latency + i for i, v in enumerate(fn(f, sa, sb)) if v == "1"]
    span = lambda n: (t0 + latency, t0 + latency + n)
    ex = [
        Experiment("truth table", drive={"A": at(A4, t0), "B": at(B4, t0)}, expect={"Y": want(A4, B4)}, window=span(4), run=64,
                   note="A = 0011 and B = 0101, a bit a generation: every pair of inputs once."),
        Experiment("streams", drive={"A": at(AL, t0), "B": at(BL, t0)}, expect={"Y": want(AL, BL)}, window=span(len(AL)), run=64, show=True,
                   note=f"A = {AL}, B = {BL}, a bit a generation."),
    ]
    if startup is not None:
        ex.append(Experiment("start from rest", expect={"Y": startup}, window=(0, 40), run=40, note="Every signal taken out at generation 0, no input."))
    return IP(
        id=id, name=name, group=GROUP, region=(27, y - 2, 44, y + 2), core=core, summary=summary,
        ports=[Port("A", "in", a, "last cell of the upper input wire"), Port("B", "in", b, "last cell of the lower input wire"), Port("Y", "out", out, "first cell of the output wire")],
        function=f"Y(t + {latency}) = {name}(A(t), B(t))",
        truth=[["A", "B", "Y"]] + [[x, z, fn(f, x, z)] for x, z in zip(A4, B4)],
        timing=[("latency A, B → Y", f"{latency} generations", f"{abs(out[0] - a[0]) + abs(out[1] - a[1])} cells apart: a wire alone takes that many"),
                ("bit period", "1 generation", "consecutive generations are independent bits"),
                ("output at rest", "1 every generation" if idle else "0", "inputs at 0")],
        operation=operation, limits=list(limits), experiments=ex,
        sheet=f"Box “LOGIC GATES”, captioned “{name}”. The ports have no captions.", findings=list(findings))


def ips():
    out = []
    # NOT: one input
    t0, lat = 16, 7
    out.append(IP(
        id="gate-not", name="NOT", group=GROUP, region=(27, 19, 44, 23), core=(34, 20, 36, 22),
        summary="Inverts a stream. A confluent cell in the rule's XNOR arrangement, its second input a wire that is never driven.",
        ports=[Port("A", "in", (33, 21), "last cell of the input wire"), Port("Y", "out", (37, 21), "first cell of the output wire")],
        function=f"Y(t + {lat}) = NOT A(t)",
        truth=[["A", "Y"], ["0", "1"], ["1", "0"]],
        timing=[("latency A → Y", f"{lat} generations", "4 cells apart"), ("bit period", "1 generation", ""), ("output at rest", "1 every generation", "the gate is a source of ones while A is 0")],
        operation=[
            "The confluent cell (34, 21) has the input wire on its west and a west-pointing cell on its east that nothing drives; the cells north and south of it are transmission cells that do not point at it. That is Hutton32b's XNOR arrangement: the confluent cell is excited when its two facing inputs agree. One of them is always 0, so it is excited exactly when A is 0.",
            "An excited confluent cell excites every transmission cell beside it that does not point at it: here the two east-pointing cells north and south. Both paths go around the dummy cell and meet again in the east-pointing cell (36, 21); they are equally long, so the two copies arrive together.",
        ],
        limits=["From rest (all cells quiescent) the output is 0 for the first 7 generations, then 1.", "The dummy cell (35, 21) must stay undriven; nothing may point at it."],
        experiments=[
            Experiment("streams", drive={"A": at(AL, t0)}, expect={"Y": [t0 + lat + i for i, v in enumerate(AL) if v == "0"]},
                       window=(t0 + lat, t0 + lat + len(AL)), run=64, show=True, note=f"A = {AL}, a bit a generation."),
            Experiment("start from rest", expect={"Y": list(range(7, 40))}, run=40, note="Every signal taken out at generation 0, no input."),
        ],
        sheet="Box “LOGIC GATES”, captioned “NOT”. The ports have no captions.",
        findings=[Remark("The output is not a level that waits for an input: with A at 0 the gate sends a one in every generation, from 7 generations after the pattern is loaded. Whatever it feeds receives that stream.")]))
    out.append(two_input(
        "gate-or", "OR", 33, (35, 32, 35, 34), (34, 32), (34, 34), (36, 33), 3, lambda a, b: a or b, False,
        "Two wires that end in one cell. No confluent cell: an ordinary transmission cell is excited when any cell pointing at it is.",
        ["The upper wire turns south and the lower wire north into the cell (35, 33), which points east. A transmission cell takes the OR of the cells that point at it, at no cost: the three cells are plain wire."]))
    out.append(two_input(
        "gate-and", "AND", 45, (35, 44, 35, 46), (34, 44), (34, 46), (36, 45), 4, lambda a, b: a and b, False,
        "A confluent cell with both wires pointing at it: von Neumann's own AND.",
        ["The confluent cell (35, 45) has two cells pointing at it, from the north and from the south, and is excited only when both are; it excites the east-pointing cell beside it. A signal spends two generations in a confluent cell, one more than in a wire cell."]))
    out.append(two_input(
        "gate-xor", "XOR", 57, (32, 56, 37, 58), (33, 56), (33, 58), (38, 57), 10, lambda a, b: a != b, False,
        "An XNOR confluent cell followed by a NOT made of a second one.",
        ["The confluent cell (34, 57) takes A from the north and B from the south, with transmission cells that point away on its east and west: the XNOR arrangement. Its west output goes into the stub (33, 57)–(32, 57), two cells that point at each other; a cell does not take a signal from the cell it points to, so the stub swallows it.",
         "Its east output runs south, east and north into the confluent cell (37, 57) from below. That cell's other input, the south-pointing cell (37, 56), is never driven, so it inverts: XNOR followed by NOT. The second cell's west output ends in the stub (36, 57)–(36, 56)."],
        limits=["From rest the output carries six spurious ones (generations 3 to 8 at Y): the second stage inverts zeros until the first stage's ones reach it.", "The undriven cells (37, 56) and the stubs must stay as they are."],
        startup=list(range(3, 9)),
        findings=[Pitfall("Loaded with its wires empty, the gate sends six ones that no input asked for, at generations 3 to 8 at Y. A circuit behind it that counts or toggles has taken six pulses before the first input arrives.")]))
    out.append(two_input(
        "gate-nand", "NAND", 69, (32, 68, 36, 70), (31, 68), (31, 70), (37, 69), 11, lambda a, b: not (a and b), True,
        "The AND cell followed by the NOT.",
        ["The confluent cell (32, 69) is the AND of the two wires; one wire cell later the NOT's confluent cell (34, 69) inverts it, exactly as in the NOT above."],
        limits=["From rest the output is 0 for the first 7 generations, then 1."],
        startup=list(range(7, 40)),
        findings=[Remark("With both inputs at 0 the gate sends a one in every generation, from generation 7 after the pattern is loaded: it is a source of pulses, not a level that waits.")]))
    out.append(two_input(
        "gate-xnor", "XNOR", 81, (32, 80, 34, 82), (33, 80), (33, 82), (35, 81), 4, lambda a, b: a == b, True,
        "One confluent cell: the gate Hutton32b adds to Hutton32, 3 × 3 cells with its inputs' last cells.",
        ["The confluent cell (34, 81) has A pointing at it from the north and B from the south, and on its east and west transmission cells that do not point at it. In Hutton32 such a cell is the AND of its inputs; Hutton32b makes it their XNOR when exactly two inputs face each other across it and the other two sides are transmission cells pointing elsewhere. The east cell is the output; the west one ends in a two-cell stub."],
        limits=["Both side cells must be transmission cells that point away from the confluent cell: with one of them missing the cell is an AND again."],
        startup=list(range(3, 40)),
        findings=[Remark("With both inputs at 0 the gate sends a one in every generation, from generation 3 after the pattern is loaded."),
                  Remark("The same cell with one side cell missing is an AND, at the same latency: whether a confluent cell between two facing wires is an XNOR or an AND is decided by its other two neighbours, not by the cell.")]))
    out[-1].experiments.append(Experiment(
        "west side cell removed", sets=[(33, 81, 0)], drive={"A": at(A4, 16), "B": at(B4, 16)}, expect={"Y": [23]}, window=(20, 24), run=64,
        note="The cell (33, 81) set to ground, A = 0011 and B = 0101: one output, for A = B = 1. The cell is an AND, with the same latency."))
    return out
