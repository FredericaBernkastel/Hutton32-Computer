"""Models of the components at their ports: synchronous logic, one clock a generation.

A `Model` is inputs, registers, delay lines and the logic between them. It can be run, to compare
it with what GHL did in an IP's experiments (`check_models.py`), and printed as a Spade entity
(`Model.spade`). A model is one flat body, and so is the text printed from it. A circuit that is
built of parts is therefore written in Spade by hand (`Spec.written`), as the parts it has; its
model then stands for the experiments that start from another state than the text does.

Time. Tick t of a model is generation t of the automaton. An input is 1 at tick t when its port's
cell is excited at generation t; an output likewise. Outputs and logic are functions of the
inputs and the state of the same tick; registers and lines take their new values for tick t + 1.
A component that answers L generations later has L registers between input and output:
`m.delay(x, L)`.

Values. A `Sig` is a bool (`w == 0`) or an unsigned integer of `w` bits. Python's `&`, `|`, `^`,
`~` work on both kinds (operands of one kind and width); `+` and `-` wrap at the width;
comparisons are methods (`a.eq(b)`, `ne`, `lt`, `le`, `gt`, `ge`) because Python's own `==` must
stay what it is. A Python int or bool beside a `Sig` becomes a constant of the `Sig`'s type.

    m = Model("ff_toggle", "Toggle flip-flop: Q is the parity of the pulses on T, 8 generations on.")
    t = m.input("T")
    q = m.reg("q")                       # a bool, 0 at the start
    q.next = q ^ m.delay(t, 7)           # T(t - 7) reaches the state cell, which is q at t + 1
    m.output("Q", q)

State.
    m.reg(name, init=0, w=0)             one register; `r.next = expr` gives its next value
    m.delay(x, n, name=None)             x, n generations ago; empty (all 0) at the start
    m.line(name, x, n, init=0)           a shift register of n bits as an integer: bit k - 1 is x,
                                         k generations ago (`line.bit(k - 1)`); `init` is its
                                         content at the start, so bit k - 1 of `init` is what
                                         "x at generation -k" was. For taps and for loops that
                                         start full.
Logic.
    m.mux(c, a, b)                       a where c is 1, else b
    m.wire(name, x)                      names a value (a `let` in Spade)
    m.const(v, w=0), m.uint(b, w)        a constant; a bool as an integer of w bits
    x.bit(i)                             bit i of an integer (i an int, or a Sig for a variable tap)
    x.shl(n), x.shr(n), x.trunc(w), x.ext(w)
"""
import re
from dataclasses import dataclass, field

_CMP = {"eq": "==", "ne": "!=", "lt": "<", "le": "<=", "gt": ">", "ge": ">="}
_RESERVED = set("""in out set reg let inst entity fn pipeline stage decl if else match true false mod use struct enum
impl trait port inv gen initial reset assert as pub self lib where extern clock bool uint int bit tick loop type
const wire mut""".split())


@dataclass
class Spec:
    """The model of an IP and how it stands to the IP's experiments. `build(**kwargs)` returns a new
    Model whose inputs and outputs bear the IP's port names. Every experiment of the IP is run on
    it and must give what GHL gave, except those named in `skip`, each with the reason."""
    build: object
    skip: dict = field(default_factory=dict)       # {experiment: why the model does not cover it}
    given: dict = field(default_factory=dict)      # {experiment: {input port: generations}}: signals the
    #                                                sheet draws in the wires, for runs "as drawn"
    variant: dict = field(default_factory=dict)    # {experiment: kwargs of build}, e.g. another start state
    written: bool = False                          # the Spade text is written by hand, hdl/src/NAME.spade;
    #                                                its ports are the IP's, by `ident`, in any order


def ident(name):
    """A Spade identifier for a port or signal name."""
    s = re.sub(r"[^a-z0-9_]", "_", name.lower().replace("'", "_out"))
    s = re.sub(r"_+", "_", s).strip("_") or "x"
    if s[0].isdigit():
        s = "n" + s
    return s + "_" if s in _RESERVED else s


class Sig:
    __slots__ = ("m", "op", "a", "w", "name", "k", "id", "anon", "auto")

    def __init__(self, m, op, a=(), w=0, name=None, k=None):
        self.m, self.op, self.a, self.w, self.name, self.k, self.anon = m, op, tuple(a), w, name, k, False
        self.auto = name is None            # the name, if any, was not chosen by the model's author
        self.id = len(m.nodes)
        m.nodes.append(self)

    def __bool__(self):
        raise TypeError("a Sig has no truth value while the model is built: use m.mux(c, a, b), &, |, ^, ~")

    def _other(self, b):
        if isinstance(b, Sig):
            assert b.m is self.m, "signals of two models"
            assert b.w == self.w, f"widths differ: {self.w} and {b.w} (0 is bool)"
            return b
        return self.m.const(int(b), self.w)

    def _bin(self, op, b, w=None):
        b = self._other(b)
        return Sig(self.m, op, (self, b), self.w if w is None else w)

    def __and__(self, b): return self._bin("and", b)
    def __or__(self, b): return self._bin("or", b)
    def __xor__(self, b): return self._bin("xor", b)
    __rand__, __ror__, __rxor__ = __and__, __or__, __xor__
    def __invert__(self): return Sig(self.m, "not", (self,), self.w)

    def __add__(self, b):
        assert self.w, "+ is for integers"
        return self._bin("add", b)

    def __sub__(self, b):
        assert self.w, "- is for integers"
        return self._bin("sub", b)

    def eq(self, b): return self._bin("eq", b, 0)
    def ne(self, b): return self._bin("ne", b, 0)

    def _order(self, op, b):
        assert self.w, "an order needs integers"
        return self._bin(op, b, 0)

    def lt(self, b): return self._order("lt", b)
    def le(self, b): return self._order("le", b)
    def gt(self, b): return self._order("gt", b)
    def ge(self, b): return self._order("ge", b)

    def bit(self, i):
        """Bit i as a bool; i is an int or an integer Sig just wide enough to index every bit."""
        assert self.w, "bit of a bool"
        if isinstance(i, Sig):
            assert i.w == max(1, (self.w - 1).bit_length()), f"the index of {self.w} bits must be {max(1, (self.w - 1).bit_length())} bits wide, not {i.w}"
            return Sig(self.m, "sel", (self, i), 0)
        assert 0 <= i < self.w, f"bit {i} of {self.w}"
        return Sig(self.m, "bit", (self,), 0, k=i)

    def shl(self, n=1):
        assert self.w
        return Sig(self.m, "shl", (self,), self.w, k=n)

    def shr(self, n=1):
        assert self.w
        return Sig(self.m, "shr", (self,), self.w, k=n)

    def trunc(self, w):
        assert 0 < w <= self.w
        return self if w == self.w else Sig(self.m, "trunc", (self,), w)

    def ext(self, w):
        assert self.w and w >= self.w
        return self if w == self.w else Sig(self.m, "ext", (self,), w)

    @property
    def next(self):
        return self.m._next.get(self.id)

    @next.setter
    def next(self, v):
        assert self.op == "reg", "only a register has a next value"
        assert self.id not in self.m._next, f"{self.name}: next value given twice"
        self.m._next[self.id] = self._other(v)


class Model:
    def __init__(self, name, doc=""):
        self.name, self.doc = ident(name), doc.strip()
        self.nodes, self._next = [], {}
        self.inputs, self.outputs = {}, {}          # port name -> Sig
        self._names, self._step = set(), None

    # ---- building -----------------------------------------------------------------------------

    def _name(self, name, port=False):
        n = ident(name)
        assert n not in self._names, f"{self.name}: the name {n} is used twice"
        self._names.add(n)
        return n

    def _auto(self, base):
        n, i = ident(base), 2
        while n in self._names:
            n, i = f"{ident(base)}_{i}", i + 1
        self._names.add(n)
        return n

    def input(self, port, name=None):
        assert port not in self.inputs
        s = Sig(self, "in", name=self._name(name or port), k=port)
        self.inputs[port] = s
        return s

    def output(self, port, x, name=None):
        assert port not in self.outputs and x.w == 0
        n = ident(name or port)
        if x.auto and x.op not in ("in", "reg", "line"):
            self._names.discard(x.name)
            x.name, x.auto = self._name(n), False
        elif x.name != n:
            x = Sig(self, "id", (x,), 0, name=self._name(n))
        self.outputs[port] = x
        return x

    def const(self, v, w=0):
        assert 0 <= v < (1 << max(w, 1)), f"{v} does not fit {w or 'a bool'}"
        return Sig(self, "const", w=w, k=int(v))

    def reg(self, name, init=0, w=0):
        assert 0 <= init < (1 << max(w, 1))
        return Sig(self, "reg", w=w, name=self._name(name), k=int(init))

    def line(self, name, x, n, init=0):
        assert n >= 1 and x.w == 0 and 0 <= init < (1 << n)
        s = Sig(self, "line", w=n, name=self._name(name), k=int(init))
        self._next[s.id] = x
        return s

    def delay(self, x, n, name=None):
        assert x.w == 0 and n >= 0
        if n == 0:
            return x
        base = name or (f"{x.name}_{n}" if x.name else f"d{len(self.nodes)}")
        out = self._name(base) if name else self._auto(base)
        s = Sig(self, "line", w=n, name=self._auto(out + "_line"), k=0)
        s.anon = True
        self._next[s.id] = x
        t = Sig(self, "bit", (s,), 0, name=out, k=n - 1)
        t.auto = name is None
        return t

    def mux(self, c, a, b):
        assert c.w == 0
        if not isinstance(a, Sig):
            a = b._other(a)
        b = a._other(b)
        return Sig(self, "mux", (c, a, b), a.w)

    def uint(self, b, w):
        assert b.w == 0 and w >= 1
        return Sig(self, "b2u", (b,), w)

    def wire(self, name, x):
        if x.name is None and x.op not in ("in", "reg", "line", "const"):
            x.name, x.auto = self._name(name), False
            return x
        return Sig(self, "id", (x,), x.w, name=self._name(name))

    # ---- running ------------------------------------------------------------------------------

    def _state(self):
        return [s for s in self.nodes if s.op in ("reg", "line")]

    def _compile(self):
        for s in self._state():
            assert s.id in self._next, f"{self.name}: register {s.name} has no next value"
        slot = {s.id: i for i, s in enumerate(self._state())}
        inp = {s.id: i for i, s in enumerate(self.inputs.values())}
        src = ["def step(S, I):"]
        for s in self.nodes:
            a = [f"v{x.id}" for x in s.a]
            mask = (1 << s.w) - 1
            e = {
                "in": lambda: f"I[{inp[s.id]}]", "const": lambda: str(s.k), "reg": lambda: f"S[{slot[s.id]}]", "line": lambda: f"S[{slot[s.id]}]",
                "id": lambda: a[0], "not": lambda: f"{mask} & ~{a[0]}" if s.w else f"1 - {a[0]}",
                "and": lambda: f"{a[0]} & {a[1]}", "or": lambda: f"{a[0]} | {a[1]}", "xor": lambda: f"{a[0]} ^ {a[1]}",
                "add": lambda: f"({a[0]} + {a[1]}) & {mask}", "sub": lambda: f"({a[0]} - {a[1]}) & {mask}",
                "bit": lambda: f"({a[0]} >> {s.k}) & 1", "sel": lambda: f"({a[0]} >> {a[1]}) & 1",
                "shl": lambda: f"({a[0]} << {s.k}) & {mask}", "shr": lambda: f"{a[0]} >> {s.k}",
                "trunc": lambda: f"{a[0]} & {mask}", "ext": lambda: a[0], "b2u": lambda: a[0],
                "mux": lambda: f"({a[1]} if {a[0]} else {a[2]})",
            }.get(s.op) or (lambda: f"int({a[0]} {_CMP[s.op]} {a[1]})")
            src.append(f" v{s.id} = {e()}")
        src.append(" O = (" + "".join(f"v{x.id}, " for x in self.outputs.values()) + ")")
        for s in self._state():
            nx = self._next[s.id]
            src.append(f" S[{slot[s.id]}] = v{nx.id}" if s.op == "reg" else f" S[{slot[s.id]}] = ((v{s.id} << 1) | v{nx.id}) & {(1 << s.w) - 1}")
        src.append(" return O")
        env = {}
        exec("\n".join(src), env)
        self._step = env["step"]

    def run(self, drive, n):
        """{output port: generations in [0, n) at which it is 1}, for {input port: generations at
        which it is 1}."""
        if self._step is None:
            self._compile()
        for p in drive:
            assert p in self.inputs, f"{self.name}: no input {p}"
        S = [s.k for s in self._state()]
        ins = [frozenset(drive.get(p, ())) for p in self.inputs]
        out = {p: [] for p in self.outputs}
        ports = list(self.outputs)
        step = self._step
        for t in range(n):
            O = step(S, [1 if t in s else 0 for s in ins])
            for p, v in zip(ports, O):
                if v:
                    out[p].append(t)
        return out

    # ---- as Spade -----------------------------------------------------------------------------

    def _cyclic(self, line):
        """Does the input of an anonymous line depend on the line itself other than through a
        register or a named line? Then it cannot be an instance of `delay`: Spade closes loops
        only through registers of the same body."""
        seen, todo = set(), [self._next[line.id]]
        while todo:
            s = todo.pop()
            if s.id in seen:
                continue
            seen.add(s.id)
            if s is line:
                return True
            if s.op == "line" and s.anon:
                todo.append(self._next[s.id])
            todo.extend(s.a)
        return False

    def spade(self):
        if self._step is None:
            self._compile()
        ty = lambda w: f"uint<{w}>" if w else "bool"
        lit = lambda v, w: (f"{v}u{w}" if w else ("true" if v else "false"))
        uses = {}
        for s in self.nodes:
            for x in s.a:
                uses[x.id] = uses.get(x.id, 0) + 1
        for nx in self._next.values():
            uses[nx.id] = uses.get(nx.id, 0) + 1
        for x in self.outputs.values():
            uses[x.id] = uses.get(x.id, 0) + 1
        # anonymous lines: an instance of `delay`, or one register when one generation long
        inst = {s.id for s in self.nodes if s.op == "line" and s.anon and s.w > 1 and not self._cyclic(s)}
        one = {s.id for s in self.nodes if s.op == "line" and s.anon and s.w == 1}
        tap = {s.id: s.a[0] for s in self.nodes if s.op == "bit" and s.a[0].id in inst | one}
        ones = {s.id for s in self.nodes if s.op == "line" and not s.anon and s.w > 1 and s.k == (1 << s.w) - 1 and self._next[s.id].id < s.id
                and all(x.op == "bit" and x.k == s.w - 1 for x in self.nodes if s in x.a)}
        # names for values used more than once, and for what must stand alone to be typed
        k = 0
        for s in self.nodes:
            if s.name is None and s.op != "const" and (uses.get(s.id, 0) > 1 or s.op in ("sub", "trunc", "ext")):
                k += 1
                while f"t{k}" in self._names:
                    k += 1
                s.name = f"t{k}"
                self._names.add(s.name)
        refs = set()

        def ex(s, top=False):
            """The expression of s; its name unless `top` asks for the definition."""
            if s.name is not None and not top:
                refs.add(s.name)
                return s.name
            a = [ex(x) for x in s.a]
            if s.op == "const":
                return lit(s.k, s.w)
            if s.op == "id":
                return a[0]
            if s.op == "not":
                return f"~{a[0]}" if s.w else f"!{a[0]}"
            if s.op in ("and", "or", "xor"):
                o = {"and": "&", "or": "|", "xor": "^"}[s.op] * (1 if s.w else 2)
                return f"({a[0]} {o} {a[1]})"
            if s.op == "add":
                return f"({a[0]} +. {a[1]})"
            if s.op == "sub":
                return f"trunc({a[0]} - {a[1]})"
            if s.op in _CMP:
                return f"({a[0]} {_CMP[s.op]} {a[1]})"
            if s.op == "bit" and s.a[0].id in ones:
                return a[0]
            if s.op == "bit":
                return f"{a[0]}.msb()" if s.k == s.a[0].w - 1 else (f"{a[0]}.lsb()" if s.k == 0 else f"{a[0]}.as_bits()[{s.k}]")
            if s.op == "sel":
                return f"{a[0]}.as_bits()[{a[1]}]"
            if s.op == "shl":
                return f"({a[0]} << {s.k})"
            if s.op == "shr":
                return f"({a[0]} >> {s.k})"
            if s.op == "trunc":
                return f"trunc({a[0]})"
            if s.op == "ext":
                return f"zext({a[0]})"
            if s.op == "b2u":
                return f"if {a[0]} {{{lit(1, s.w)}}} else {{{lit(0, s.w)}}}"
            if s.op == "mux":
                return f"if {a[0]} {{{bare(a[1])}}} else {{{bare(a[2])}}}"
            raise ValueError(s.op)

        def bare(e):
            return e[1:-1] if e.startswith("(") and e.endswith(")") and _balanced(e[1:-1]) else e

        def register(s, name):
            """The statement of a register or line under `name`."""
            nx = bare(ex(self._next[s.id]))
            if s.op == "reg":
                return f"reg(tick) {name}{': ' + ty(s.w) if s.w else ''} initial({s.k if s.w else lit(s.k, 0)}) = {nx};"
            if s.id in one:
                return f"reg(tick) {name} initial(false) = {nx};"
            init = "0" if s.k == 0 else (f"0b{s.k:0{s.w}b}" if s.w <= 16 else f"0x{s.k:x}")
            return f"reg(tick) {name}: {ty(s.w)} initial({init}) = ({name} << 1) | (if {nx} {{1}} else {{0}});"

        # statements in the order of building; a register whose next value is built after it
        # comes last, and is declared ahead where something before its statement reads it
        now, late, used_delay = [], [], False
        used_ones = bool(ones)
        for s in self.nodes:
            refs.clear()
            if s.id in tap:
                ln = tap[s.id]
                if ln.id in inst:
                    now.append((f"let {s.name} = inst delay::<{ln.w}>(tick, {bare(ex(self._next[ln.id]))});", set(refs), s.name))
                    used_delay = True
                elif self._next[ln.id].id < ln.id:
                    now.append((register(ln, s.name), set(refs), s.name))
                else:
                    late.append((ln, s.name))
            elif s.op in ("reg", "line"):
                if s.id in inst or s.id in one:
                    continue
                if s.id in ones:
                    now.append((f"let {s.name} = inst delay_ones::<{s.w}>(tick, {bare(ex(self._next[s.id]))});", set(refs), s.name))
                    continue
                if self._next[s.id].id < s.id:
                    now.append((register(s, s.name), set(refs), s.name))
                else:
                    late.append((s, s.name))
            elif s.name is not None and s.op != "in":
                typed = f": {ty(s.w)}" if s.op in ("sub", "trunc", "ext") else ""
                now.append((f"let {s.name}{typed} = {bare(ex(s, top=True))};", set(refs), s.name))
        for s, name in late:
            refs.clear()
            text = register(s, name)
            now.append((text, set(refs) - {name}, name))
        decl, seen = [], set()
        late_names = {name for _, name in late}
        for text, r, name in now:
            for n in sorted(r):
                if n in late_names and n not in seen and n not in decl:
                    decl.append(n)
            seen.add(name)
        outs = list(self.outputs.items())
        cname = "".join(p.capitalize() for p in self.name.split("_")) + "Out"
        o = []
        uses_of = [f"use lib::cells::{n};" for n, u in (("delay", used_delay), ("delay_ones", used_ones)) if u]
        if uses_of:
            o += uses_of + [""]
        o += [f"/// {t}".rstrip() for t in self.doc.splitlines()]
        def listed(head, items, tail, indent=""):
            """`head item, item tail` on one line, or an item a line where that is too long."""
            line = indent + head + ", ".join(items) + tail
            if len(line) <= 100:
                return [line]
            return [indent + head.rstrip()] + [f"{indent}    {i}," for i in items] + [indent + tail.lstrip()]

        if len(outs) > 1:
            o += listed(f"pub struct {cname} {{ ", [f"{x.name}: bool" for _, x in outs], " }") + [""]
        o += listed(f"pub entity {self.name}(", ["tick: clock"] + [f"{s.name}: bool" for s in self.inputs.values()],
                    f") -> {cname if len(outs) > 1 else 'bool'} {{")
        body = [f"decl {n};" for n in decl] + [t for t, _, _ in now]
        o += ["    " + b for b in body]
        o += [outs[0][1].name.join(["    ", ""])] if len(outs) == 1 else listed(f"{cname} {{ ", [x.name for _, x in outs], " }", "    ")
        o.append("}")
        return "\n".join(o) + "\n"


def _balanced(e):
    d = 0
    for c in e:
        d += c == "("
        d -= c == ")"
        if d < 0:
            return False
    return d == 0
