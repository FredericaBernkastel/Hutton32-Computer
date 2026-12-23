# Terms and bit order of the reference

The sheet's captions are not a source for the reference's wording. Its author calls them flawed
throughout: little and big endian are mixed up, the terms are not the standard ones, and the
"packet specification" drawings mistake the direction a circuit happens to face for a bit order.
The reference states what GHL measured, in standard terms, and quotes the sheet only to say where
to find a thing on it and where its caption is wrong.

`lint_terms.py` holds the rules below; `build.py` runs it and does not write a page that breaks
them.

## 1. Bit order is order in time

* A serial word is its bits in consecutive generations. Say which bit comes first **in time**:
  `LSB first` (the bit of weight 1 in the earliest generation) or `MSB first`. Bits that have no
  weight are `d0, d1, ...` with d0 the earliest: `d[k]` is the bit k generations after d0.
* Never say little endian or big endian in the reference's own words. (Endianness is byte order;
  for the bits of a serial word the standard words are LSB first and MSB first.)
* Never give a bit order by position in a drawing ("the left bit", "the eastern cell") without the
  time order beside it. On a wire the bit sent first is the cell furthest along the direction of
  travel: on a wire that runs east a word reads last bit first from left to right, on one that
  runs west first bit first. A statement of bit order must not depend on which way the wire runs.
* A weight is stated only where a circuit gives the bits one (adder, binary to BCD, counters,
  the programmable delay). A serialiser, a ROM or a comparator has no weights: d0 .. d7.
* A word of several digits (BCD): which digit comes first in time, and each digit's bits.
* For a parallel word say which wire carries which bit by the wire's cell, e.g. "D0 at (x, y),
  the northernmost, is d0, the bit sent first".
* Every bit order stated must be held by an experiment that would fail with the order reversed
  (a value that is not a palindrome). Add one where it is missing.
* Where the caption states an order (`Big Endian`, `BE`, `LE`, a bit-order drawing), quote it in
  `sheet`, and if it disagrees with the measurement in standard terms, say so in `findings`.
  Known: the sheet says "Big Endian" for the adder's input and "u5 BE" (unsigned, 5 bits, big
  endian) for the interval counter's output; both are LSB first in time.

## 2. Terms

| In the reference | Means | The sheet's word (quote only in `sheet`) |
|---|---|---|
| pulse | a single 1: one excited generation | |
| stream | a wire's bits, a bit a generation | |
| level | a 1 in every generation while a state holds | |
| word | N bits that belong together; a serial word is marked by a strobe at its first bit, or by a start bit before it (then it is a frame) | |
| frame | start bit, two guard bits, N data bits on one wire | channel packet |
| start bit | the 1 that opens a frame on a line that idles at 0 | pre-flight, pre-flight ES |
| guard bits | the two 0 after the start bit | gap |
| data bits, `d[k]` | the frame's N bits after the guard bits, d0 first | payload |
| strobe, `STB` | a pulse on a wire of its own in the generation in which data is valid: all bits of a parallel word, or d0 of a serial one | ES, HEAD, CLK |
| clock | a periodic pulse train, nothing else | (the sheet also calls single strobes CLK) |
| start-bit synchronisation | the receiver takes its timing from the start bit, as in asynchronous serial links | autosynchronous model |
| state cell | a cell whose presence is the stored bit | active element |
| generation | the unit of time | f, bits |
| latency | generations from an input port's pulse to the output port's | |
| delay added | the latency less what a straight wire between the same ports takes | the numbers under DELAY |
| frame period | generations from one start bit to the next | input clock |
| serialiser / deserialiser | parallel to serial / serial to parallel | multiplexer / demultiplexer |
| demultiplexer 1:N | one input to one of N outputs | signal router |

Port names: a strobe is `STB` (`STB0`, `STB1`, `STB_IN`, `STB_OUT` where there are several);
serial data `D` or `Q` (`D0..D7` for the wires of a parallel word); the interval counter's inputs
are `START` and `STOP`; a pulse that latches a value is `LOAD`; set and reset are `S` and `R`; an input whose pulse toggles is `T`.
Keep a caption's port name where it is a standard one (A, B, Y, S, C, Q, T, RST, CTL, IN, OUT).

## 3. Names and ids

| old id | new id | name |
|---|---|---|
| gate-* | (kept) | NOT, OR, AND, XOR, NAND, XNOR |
| delay-N | (kept) | Delay element, N generations (delay-13289: Long delay, 13289 generations) |
| clock-N | (kept) | Clock generator, period N |
| one-pass | single-pulse-gate | Single-pulse gate |
| one-pass-reset | single-pulse-gate-rearm | Single-pulse gate with re-arm |
| indirect-transmission | line-converter | Special-to-ordinary line converter |
| phase-sync | join | Join (waits for a pulse on both inputs) |
| router-1-2, router-1-4 | demux-1-2, demux-1-4 | Demultiplexer 1:2 / 1:4, select stepped by pulses |
| and-pass | and-tap | AND gate with pass-through |
| ff-toggle | t-flip-flop | T flip-flop |
| ff-on-off | t-flip-flop-reset | T flip-flop with reset (measured: its "on" input toggles, so it is no set-reset latch) |
| edge-trigger | edge-detector | Edge detector |
| half-adder | (kept) | Half adder |
| head-splitter-8, -16 | start-bit-separator-8, -16 | Start-bit separator, 8 / 16 data bits |
| packet | frame | Serial frame format |
| mux | serialiser-8 | Serialiser, 8 bits |
| demux | deserialiser-8 | Deserialiser, 8 bits |
| splitter | word-splitter-64 | Word splitter, 64 bits into two of 32 |
| rendez-vous | synchroniser | Synchroniser (retiming buffer) |
| rom-parallel, rom-serial | (kept) | ROM, parallel / serial read-out |
| dynamic-delay | programmable-delay | Programmable delay line |
| adder-8bit | (kept) | 8-bit serial adder |
| bin-bcd | (kept) | Binary-to-BCD converter |
| serial-decoder, -final | address-decoder, -final | Serial address decoder, one stage / final stage |
| serial-comparator | (kept) | Serial equality comparator |
| pattern-detector-* | sequence-detector-* | Sequence detector (linear / tree / pairs) |
| time-counter | interval-counter | Time-interval counter, 5 bits |
| seg-latch-*, seven-segment-* | (kept) | (kept) |

`group` is not shown on the page (the boxes' headings are in `build.py`); it may keep the sheet's
title or take the new one.

A name may be improved where the measured behaviour asks for it; the id
follows the name. A model's entity is named after the id (`Model("address_decoder", ...)`), its
`MODELS` key is the id.

## 4. The fields

* `sheet`: one or two sentences with the sheet's own words in quotation marks “ ”: the box's
  caption, this component's caption, the captions of its ports, and any note of the caption that
  the entry replaces. Example: `Captioned “TIME COUNTER”; inputs “CLK1”, “CLK2”, outputs “CLK”
  and “TIME: u5 BE”; “Valid for CLK2-CLK1 < 32f, CLK1-CLK2 > 12f”.` Every IP has one.
* `findings`: what a user of the circuit gets wrong by trusting the caption, the name or
  intuition. Short, one or two sentences each, about four; shown under the drawing. Each is one of
  two kinds (`ip.py`), and one sentence is never both: split it.
  - `Pitfall`, bold and red: following the caption, the name or intuition gives wrong data (a bit
    order captioned the wrong way round, a carry that is lost), loses data, damages the circuit,
    or brings output nobody asked for (at start-up, for example).
  - `Remark`, in normal type: what a caption or a name means in standard terms, or a property that
    explains the circuit. Nothing goes wrong for want of it.
  Each must be held by an experiment of the IP. Routine limits stay in `limits`, open questions
  in `notes`. No finding is invented to fill the field: leave it empty where there is none.
* Everywhere else (name, summary, ports, function, truth, timing, operation, behaviour, limits,
  notes, experiment names and notes, a model's doc string and its register names) the sheet's
  words of the table in section 2 and the old names of section 3 do not appear, except inside
  “ ” where a caption is quoted. `python lint_terms.py [module ...]` lists what is left.

## 5. Checks

```
python lint_terms.py NAME          # no sheet words left, every IP has `sheet`
python check.py --extra NAME       # every experiment in GHL
python check_models.py NAME        # every model against its experiments
```
