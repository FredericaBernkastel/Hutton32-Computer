# Wiki

The pages of <https://fredericabernkastel.github.io/Hutton32-Computer/>. Every `.html` file of this folder is a page;
`.github/workflows/pages.yml` publishes them, as they are committed, when they change on `master`.
Nothing is built there: a page is built here, checked, and committed.

| Page | What it is |
|---|---|
| `index.html` | Leads to the reference, the only page so far. |
| `component-basis.html` | The reference of the circuits in `component-basis.rle`. Written by `build.py`, do not edit. |

# The component basis, studied

[`component-basis.rle`](../../component-basis.rle) is a sheet of circuits for the cellular automaton
Hutton32b: 24 framed boxes, each with one or more components and a caption drawn in cells. This
folder holds what is needed to find out what each component does, to state it, and to have GHL
check every statement:

| File | What it is |
|---|---|
| `src/main.rs`, `Cargo.toml` | `basis-probe`: GHL steps a pattern one generation at a time while cells are set at given generations and watched. Built with `cargo build --release` here. It needs [GHL](https://github.com/FredericaBernkastel/GHL) cloned beside this repository in a folder named `hutton32-gpu` (the path is in `Cargo.toml`). Python needs `numpy`; the Spade models need Node (`hdl/`, below). |
| `sheet.py` | The sheet as a numpy array (`read_rle`), text dumps and pictures of parts of it, and `probe(script)`, which runs a script of the probe. Nothing in Python steps a cell. |
| `ip.py` | `IP`, `Port`, `Experiment`: a component as data, with the experiments that hold what is said of it (`findings`: a `Pitfall` is shown in red, a `Remark` is not). `run`, `check`, `latency`. |
| `ips/*.py` | The components, a module a box or a few. `ips/gates.py` is the worked example. |
| `check.py` | `python check.py [--extra] [module ...]`: runs every experiment in GHL; with `--extra` also the modules' own `extra_checks()` (states of cells, sweeps). |
| `rtl.py` | A component at its ports as synchronous logic, one clock a generation: `Model` (inputs, registers, delay lines, logic), which can be run and printed as a Spade entity. |
| `models/*.py` | The models, a module beside each module of `ips/`: `MODELS = {ip id: Spec}`. |
| `check_models.py` | `python check_models.py [module ...]`: runs every model against its IP's experiments; `--spade ID` prints one model's Spade text. |
| `build.py`, `page.template` | `python build.py [--cached]`: runs everything and writes `component-basis.html` and `hdl/`. With `--cached`, only the experiments that changed (`out/`, not in git). |
| `spade_html.py` | Marks the tokens of the Spade listings on the page, in the classes of Spade's own editor grammar. |
| `hdl/` | The models as Spade, a project (`swim.toml`, `src/*.spade`): written by hand where a circuit is built of parts (`Spec.written`, and `cells.spade`), printed by `build.py` where it is not; `compile.mjs` compiles it to `build/component_basis.sv` with the Spade compiler of `package.json` (its WebAssembly build, for Node; `npm ci --ignore-scripts` here installs it, in this folder only). |
| `check_verilog.py` | `python check_verilog.py [module ...]`: compiles `hdl/` and runs the Verilog on the experiments. No simulator is needed: it translates the few forms the compiler writes, and refuses any other. |
| `TERMS.md`, `lint_terms.py` | The reference's wording: bit order stated in time (LSB first, MSB first), standard terms, the table of names. The sheet's captions are flawed (endianness mixed up, terms of their own, drawings that follow a circuit's direction), so their words stand only in an IP's `sheet` field and in quotations; `python lint_terms.py` finds the rest, and `build.py` writes no page that has any. |

## The rule, as far as it was needed so far

Coordinates: x to the east, y to the south. A transition's cells in the table
([`doc/Hutton32b.rule`](../Hutton32b.rule)) are C, N, E, S, W.

| States | Meaning | In dumps |
|---|---|---|
| 0 | ground | `.` |
| 1..8 | sensitised (S, S0, S1, S00, S01, S10, S11, S000). 8 does not change by itself: the sheet's captions and frames are drawn in it. Captions in red are state 1 and decay to 8 when the sheet runs; the signature is in state 22. None of them is part of a circuit. | `1`..`7`, `#` |
| 9, 10, 11, 12 | ordinary transmission (OTS), quiescent, pointing east, north, west, south | `>` `^` `<` `v` |
| 13..16 | the same, excited | `R` `U` `L` `D` |
| 17..20 | special transmission (STS), quiescent, east, north, west, south | `e` `n` `w` `s` |
| 21..24 | the same, excited | `E` `N` `W` `S` |
| 25 | confluent, at rest | `o` |
| 26, 27, 28 | confluent: excited next, excited now, both | `p` `q` `O` |
| 29, 30, 31 | crossing states of a confluent cell | `x` `y` `z` |

Measured in GHL (each is an experiment in `ips/gates.py` or was run while writing this):

* **Wire.** An excited transmission cell excites the cell it points to one generation later: a
  signal moves one cell a generation. A wire carries one bit a generation; consecutive generations
  are independent bits (the sheet's own demonstrations are streams like `R>R>>>`).
* **OR.** A transmission cell is excited when any transmission cell of its kind that points at it
  is. Wires that end in one cell are an OR, at no cost.
* **No way back.** A cell takes no signal from the cell it points to. Two cells that point at each
  other (`>L`) are a stub that swallows a signal.
* **Confluent cell.** It is excited when all transmission cells pointing at it are (AND), and then
  excites every transmission cell beside it that does not point at it. A signal that is in the
  last wire cell at t is in the first cell after the confluent cell at t + 3 (26 at t + 1, 27 at
  t + 2): one generation more than a wire cell. A confluent cell with nothing to excite is a
  terminator; the demonstrations end in one.
* **XNOR (new in Hutton32b).** A confluent cell with exactly two inputs that face each other
  across it, and on the two other sides transmission cells that do not point at it, is excited
  when the two inputs agree. With one input never driven it is a NOT. Such a cell is excited at
  rest: NOT, NAND and XNOR send a one every generation while their inputs are 0.
* **From rest.** A circuit whose signals are all taken out needs some generations until its
  inverting cells are excited again; XOR sends six spurious ones meanwhile.

* **Crossing.** A confluent cell with two inputs at right angles, and opposite each a transmission
  cell that points away, passes each signal straight on (states 29, 30, 31): the cell before it
  at t, the cell after it at t + 2, like a wire cell, and two signals at once do not mix. With
  ground opposite an input it is an AND again, with a confluent cell's timing.
* **Special transmission cells write and erase.** An excited special cell that points at ground
  writes an ordinary transmission cell of its own direction there, in one generation, without
  sensitised states. One that points at an ordinary transmission cell or a confluent cell erases
  it to ground. Two pulses in a row write and erase. A confluent cell hands a signal from an
  ordinary wire to a special one.
* **The cell that removes itself.** An ordinary transmission cell that points at a special one,
  whichever way that one points, turns to ground when a signal reaches it and passes nothing on;
  the special cell is not changed (Hutton32: ordinary cells cannot destroy special ones).
* **Open end.** A wire that ends in ground builds: a one followed by zeros appends a cell in the
  wire's direction, through the sensitised states, while the last cell shows state 21..24 for
  four generations. Outputs are continued or ended by a confluent cell.
* **Gate cells.** Most state on the sheet is the presence of one cell beside a confluent cell: a
  never-excited transmission cell pointing at it shuts an AND, one pointing away completes the
  XNOR arrangement or a crossing. Special cells write and erase them.

Anything else in the rule table has to be measured before it is relied on: write a small
experiment, do not guess.

## Models and HDL

`rtl.py` describes a component at its ports as registers, delay lines and logic, one clock a
generation. `check_models.py` runs each model against the experiments of its IP: driven at the
same generations, its outputs must be 1 at exactly the generations GHL gave. Then the
model is printed as Spade. A model is one flat body, which is no way to describe eight equal
stages: a circuit that is built of parts is written in Spade by hand, with an entity a part, and
its `Spec` says `written=True`. `check_verilog.py` holds both kinds to the experiments once
compiled, and a written text to its model on random input. What a model leaves out is named in its `Spec.skip` with the reason
(a circuit altered by the experiment, an input outside the stated range).

## Looking at the sheet

```
python sheet.py dump X0 Y0 X1 Y1          # cells as text, with rulers
python sheet.py png X0 Y0 X1 Y1 OUT.png 8 # a picture, 8 pixels a cell
```

Many circuits on the sheet are drawn with signals in flight (a demonstration input in the wires,
a clock running, a memory holding a value). An experiment takes them out first (`quiesce`) unless
they are what is studied.

## The probe

`sheet.probe(script)` runs lines like these and returns the watches:

```
load "PATH" X Y W H      # the pattern's cells of that rectangle, at their own coordinates
set X Y S                # a cell, now
at T X Y S               # a cell, when the universe stands at generation T
watch NAME X Y           # the cell's state at every generation from here on
frames "PATH" X Y W H N  # the rectangle's states to a file every N-th generation (raw bytes)
snap "PATH" X Y W H      # the rectangle's states now
run N
```

`frames` and `snap` are the way to watch a whole circuit move (read the file with numpy, print it
with `sheet.dump`). Write scratch files to the system's temporary folder, never into the repository.

## A component as data

See `ips/gates.py`. In short:

```python
from ip import IP, Port, Experiment, at, bits, latency

IP(id="gate-and", name="AND", group="Logic gates",
   region=(27, 43, 44, 47),          # loaded and drawn: the demonstration with its wires
   core=(35, 44, 35, 46),            # the component proper
   summary="one sentence",
   ports=[Port("A", "in", (34, 44), "last cell of the upper input wire"), ...],
   function="Y(t + 4) = A(t) AND B(t)",
   truth=[["A", "B", "Y"], ["0", "0", "0"], ...],
   timing=[("latency A, B → Y", "4 generations", "3 cells apart"), ...],
   operation=["how it works, cell by cell, a paragraph each"],
   behaviour="pseudo-code of the behaviour at the ports, generation by generation",
   limits=["what it must not be asked to do, start-up behaviour"],
   experiments=[Experiment("truth table", drive={"A": at("0011", 16), "B": at("0101", 16)},
                           expect={"Y": [23]}, window=(20, 24), run=64, show=True)])
```

Conventions:

* **Ports are wire cells.** An input port is the last cell of the wire that feeds the component
  (the cell that points into it); an output port is the first transmission cell that carries the
  result out. Give the sheet's coordinates. `kind` is `in`, `out`, `io` or `tap` (an inner cell
  worth watching or drawing).
* **Driving a port at generation t** sets its cell to its excited state when the universe stands
  at t. **A port fires at t** when its cell is excited at generation t. Latency is the difference.
* **Experiment.** `drive`: {port or (x, y): [generations]}; `expect`: {port or (x, y): [generations
  at which the cell is excited]}, compared over `[0, run)` or over `window`; `also`: ports recorded
  for the timing diagram without being compared; `quiesce`: True takes every signal out of the
  region before generation 0 (a rectangle takes them out of that rectangle only, False leaves the
  sheet's own state); `sets`: [(x, y, state)] applied after that; `show=True` draws it in the page.
  `at("1011", t0, period)` gives the generations of a bit string's ones; `bits(times, t0, n, period)`
  reads one back; `latency(ip, {port: bits}, out, f)` finds the delay for which `out` spells
  `f(inputs)`.
* **Every claim has an experiment.** A latency, a truth table, a period, a capacity, a limit: if
  the page says it, an experiment in the IP shows it, and `python check.py MODULE` passes. Sweep
  where a sweep is feasible (all inputs of a small function, the smallest spacing that still
  works and the first that fails).
* **Say what was not understood.** `notes` takes open questions; a guess is marked as one.
* **Words.** The page is formal documentation for someone who designs circuits in this automaton:
  plain, exact sentences; cells by their coordinates; no history of how it was found out.
