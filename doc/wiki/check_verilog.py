"""The compiled models against the experiments: `python check_verilog.py [module ...]`.

`hdl/compile.mjs` gives the Spade texts to the Spade compiler, which writes them as Verilog
(`hdl/build/component_basis.sv`). Here that Verilog is run, a clock a generation, on the
experiments of the IPs, and its outputs are compared with GHL's as the models' are
(`check_models.cover`). So what is checked is the printed text as compiled, not the model it was
printed from. A text written by hand is besides compared with the model on noise.

The compiler writes a small part of the language: wires, constants, registers with a start value,
instances, and one operation a line. That part is translated to Python here, and nothing else: a
line of another form, a register without a start value, a loop without a register or a width that
does not fit is an error, never a guess."""
import dataclasses
import json
import os
import random
import re
import subprocess
import sys
import time
from concurrent.futures import ProcessPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
SV = os.path.join(HERE, "hdl", "build", "component_basis.sv")

ID = r"(?:«[^»]*»|[A-Za-z_]\w*)"                        # see `plain`
W = r"(?:\[(\d+):0\])?"
PRIM = rf"(?:\{{[^{{}}]*\}}|{ID}(?:\[[^\]]*\])?|(?:\d*'[bd])?\d+)"
FORMS = [("not", re.compile(rf"~({PRIM})")), ("mux", re.compile(rf"({PRIM}) \? ({PRIM}) : ({PRIM})")),
         ("op", re.compile(rf"({PRIM}) (\||&|\^|==|<<|\+) ({PRIM})")), ("prim", re.compile(rf"({PRIM})"))]


class Unknown(Exception):
    pass


@dataclasses.dataclass
class Module:
    name: str
    inputs: dict = dataclasses.field(default_factory=dict)      # name: width
    width: dict = dataclasses.field(default_factory=dict)       # every signal's width, `output__` too
    const: dict = dataclasses.field(default_factory=dict)
    assign: dict = dataclasses.field(default_factory=dict)      # signal: right-hand side
    start: dict = dataclasses.field(default_factory=dict)       # register: value
    then: dict = dataclasses.field(default_factory=dict)        # register: right-hand side at a clock
    inst: list = dataclasses.field(default_factory=list)        # (module, name, {port: right-hand side})


def plain(line):
    """A line with its escaped names (a backslash up to a space) as plain ones where they are, as
    `«name»` where not, and one space at most between tokens."""
    line = re.sub(r"\\(\S+)(?:\s|$)", lambda x: (x.group(1) if re.fullmatch(r"[A-Za-z_]\w*", x.group(1)) else f"«{x.group(1)}»") + " ", line)
    return re.sub(r" +(?=[\[\]}),;]|$)", "", re.sub(r"\s+", " ", line.strip()))


def number(t):
    m = re.fullmatch(r"(?:\d*'([bd]))?(\d+)", t)
    return int(m.group(2), 2 if m.group(1) == "b" else 10)


def parse(text):
    """{name: Module} of a Verilog text of the Spade compiler."""
    out = {}
    for chunk in re.split(r"^(?=module )", text, flags=re.M)[1:]:
        chunk = re.sub(r"\(\*.*?\*\)", "", chunk[:chunk.index("endmodule")], flags=re.S)
        head, body = chunk.split(");", 1)
        m = Module(re.match(rf"module ({ID})", plain(head.split("\n")[0])).group(1).strip("«»"))
        for line in head.split("\n")[1:]:
            line = plain(line).rstrip(",")
            if line:
                p = re.fullmatch(rf"(input|output){W} (\w+)", line)
                if not p:
                    raise Unknown(f"{m.name}: port {line!r}")
                w = int(p.group(2) or 0) + 1
                m.width[p.group(3)] = w
                if p.group(1) == "input":
                    m.inputs[p.group(3)] = w
        block = None
        for line in map(plain, body.split("\n")):
            if not line or line.startswith("`COCOTB_CODE("):
                continue
            if p := re.fullmatch(rf"(?:logic|reg){W} ({ID});", line):
                m.width[p.group(2)] = int(p.group(1) or 0) + 1
            elif p := re.fullmatch(rf"localparam{W} ({ID}) = (\S+);", line):
                m.width[p.group(2)], m.const[p.group(2)] = int(p.group(1) or 0) + 1, number(p.group(3))
            elif p := re.fullmatch(rf"assign ({ID}) = (.*);", line):
                if p.group(1) in m.assign:
                    raise Unknown(f"{m.name}: {p.group(1)} assigned twice")
                m.assign[p.group(1)] = p.group(2)
            elif line == "initial begin" and block is None:
                block = "start"
            elif re.fullmatch(r"always @\(posedge (tick|clk)\) begin", line) and block is None:
                block = "then"
            elif line == "end" and block:
                block = None
            elif block == "start" and (p := re.fullmatch(rf"({ID}) = ('b[01]+);", line)):
                m.start[p.group(1)] = number(p.group(2))
            elif block == "then" and (p := re.fullmatch(rf"({ID}) <= (.*);", line)):
                m.then[p.group(1)] = p.group(2)
            elif p := re.fullmatch(rf"({ID}) {ID} \((\..*)\);", line):
                ports = re.findall(rf"\.(\w+)\(({PRIM})\)", p.group(2))
                if ", ".join(f".{a}({b})" for a, b in ports) != p.group(2):
                    raise Unknown(f"{m.name}: instance {line!r}")
                m.inst.append((p.group(1), dict(ports)))
            else:
                raise Unknown(f"{m.name}: {line!r}")
        out[m.name] = m
    return out


class Compiled:
    """One entity's Verilog, flattened and translated: `inputs`, `outputs` and `run`, like a `Model`."""

    def __init__(self, modules, top, inputs, outputs):
        """`inputs`, `outputs`: {port of the IP: its name in the Spade text}, outputs in order."""
        self.mods, self.inputs, self.outputs = modules, inputs, outputs
        self.width, self.code, self.regs = {}, {}, {}           # flat names v0, v1, ...
        m = self.mods[top]
        env = {}
        for p, w in m.inputs.items():
            env[p] = self._new(w)
        want = {"tick_i"} | {f"{n}_i" for n in inputs.values()}
        if set(m.inputs) != want or m.width["output__"] != len(outputs):
            raise Unknown(f"{top}: ports {sorted(m.inputs)}, {m.width['output__']} output bits; the model has {sorted(want)}, {len(outputs)}")
        self.free = {env[p] for p in m.inputs}
        out = self._flatten(m, env)
        self._compile(env, out)

    def _new(self, w):
        v = f"v{len(self.width)}"
        self.width[v] = w
        return v

    def _flatten(self, m, env):
        """Adds the module's logic; `env` names its inputs. Returns the flat name of its output."""
        for s, w in m.width.items():
            if s not in env:
                env[s] = self._new(w)
        for s, v in m.const.items():
            if v >> m.width[s]:
                raise Unknown(f"{m.name}: {s} = {v} does not fit {m.width[s]} bits")
            self.code[env[s]] = (str(v), [])
        for s, e in m.assign.items():
            self.code[env[s]] = self._expr(m, env, e, m.width[s])
        for s, e in m.then.items():
            if s not in m.start:
                raise Unknown(f"{m.name}: register {s} has no start value")
            self.regs[env[s]] = (m.start[s], self._expr(m, env, e, m.width[s]))
        for name, ports in m.inst:
            sub = self.mods[name.strip("«»")]
            if set(ports) != set(sub.inputs) | {"output__"}:
                raise Unknown(f"{m.name}: ports of {name}")
            inner = {}
            for p, w in sub.inputs.items():
                inner[p] = self._new(w)
                self.code[inner[p]] = self._expr(m, env, ports[p], w)
            out = self._flatten(sub, inner)
            if self.width[out] != m.width[ports["output__"]]:
                raise Unknown(f"{m.name}: width of the output of {name}")
            self.code[env[ports["output__"]]] = (out, [out])
        return env["output__"]

    def _prim(self, m, env, t):
        """(Python text, signals read, width or None for a bare number)."""
        if t[0] == "{":
            parts = [self._prim(m, env, x.strip()) for x in t[1:-1].split(",")]
            code, deps, width = "0", [], 0
            for c, d, w in parts:
                if w is None:
                    raise Unknown(f"{m.name}: {t}")
                code = c if code == "0" and not width else f"({code} << {w} | {c})"
                deps, width = deps + d, width + w
            return code, deps, width
        if t[0].isdigit() or t[0] == "'":
            return str(number(t)), [], None
        p = re.fullmatch(rf"({ID})(?:\[(.*)\])?", t)
        s, i = p.group(1), p.group(2)
        if s not in env:
            raise Unknown(f"{m.name}: {t}")
        v, w = env[s], m.width[s]
        if i is None:
            return v, [v], w
        if q := re.fullmatch(r"(\d+)(?:(:|-:)(\d+))?", i):         # one bit, [high:low] or [high-:count]
            hi, lo = int(q.group(1)), int(q.group(3) or q.group(1))
            lo = hi - lo + 1 if q.group(2) == "-:" else lo
            if not 0 <= lo <= hi < w:
                raise Unknown(f"{m.name}: {t} of {w} bits")
            return f"({v} >> {lo} & {(1 << hi - lo + 1) - 1})", [v], hi - lo + 1
        if i in m.const:
            if m.const[i] >= w:
                raise Unknown(f"{m.name}: {t} of {w} bits")
            return f"({v} >> {m.const[i]} & 1)", [v], 1
        if i in env and 1 << m.width[i] <= w:
            return f"({v} >> {env[i]} & 1)", [v, env[i]], 1
        raise Unknown(f"{m.name}: index {t} of {w} bits")

    def _expr(self, m, env, e, w):
        for kind, form in FORMS:
            if p := form.fullmatch(e):
                break
        else:
            raise Unknown(f"{m.name}: {e!r}")
        mask = (1 << w) - 1
        if kind == "op":
            a, b = self._prim(m, env, p.group(1)), self._prim(m, env, p.group(3))
            op = p.group(2)
            if a[2] is None or (op != "<<" and a[2] != b[2]) or (w != 1 if op == "==" else w not in ((a[2], a[2] + 1) if op == "+" else (a[2],))):
                raise Unknown(f"{m.name}: widths of {e!r}")
            # a sum may be one bit wider than its operands: Verilog widens them to the target
            code = f"int({a[0]} == {b[0]})" if op == "==" else f"({a[0]} {op} {b[0]})" + (f" & {mask}" if op in ("<<", "+") else "")
            return code, a[1] + b[1]
        args = [self._prim(m, env, x) for x in p.groups()]
        if any(x[2] != w for x in (args[1:] if kind == "mux" else args)) or (kind == "mux" and args[0][2] != 1):
            raise Unknown(f"{m.name}: widths of {e!r}, {w} wanted")
        deps = [d for x in args for d in x[1]]
        if kind == "not":
            return f"{args[0][0]} ^ {mask}", deps
        return (f"({args[1][0]} if {args[0][0]} else {args[2][0]})" if kind == "mux" else args[0][0]), deps

    def _compile(self, env, out):
        # copies of a signal are the signal
        same = {}
        for v, (c, d) in self.code.items():
            if d and c == d[0]:
                same[v] = c

        def of(v):
            while v in same:
                v = same[v]
            return v

        name = lambda c: re.sub(r"v\d+", lambda x: of(x.group()), c)
        order, state = [], {}

        def visit(v):                                    # the wires in an order in which they can be computed
            todo = [(of(v), False)]
            while todo:
                v, done = todo.pop()
                if done:
                    state[v] = 2
                    order.append(v)
                elif state.get(v) == 1:
                    raise Unknown("a loop without a register")
                elif v not in state and v not in self.regs and v not in self.free:
                    if v not in self.code:
                        raise Unknown("a signal that nothing drives")
                    state[v] = 1
                    todo.append((v, True))
                    for d in self.code[v][1]:
                        if state.get(of(d)) == 1:
                            raise Unknown("a loop without a register")
                        if state.get(of(d)) != 2:
                            todo.append((of(d), False))

        visit(out)
        for _, (_, deps) in self.regs.values():
            for d in deps:
                visit(d)
        ins = [env[f"{n}_i"] for n in self.inputs.values()]
        regs = list(self.regs)
        src = [f"def run(n, {', '.join(f's{i}' for i in range(len(ins)))}{',' if ins else ''}):", "  out = []"]
        src += [f"  {r} = {self.regs[r][0]}" for r in regs]
        src += ["  for t in range(n):"] + [f"    {v} = t in s{i}" for i, v in enumerate(ins)]
        src += [f"    {v} = {name(self.code[v][0])}" for v in order]
        src += [f"    if {of(out)}: out.append((t, {of(out)}))"]
        if regs:
            src.append(f"    {', '.join(regs)}, = {', '.join(name(self.regs[r][1][0]) for r in regs)},")
        src.append("  return out")
        scope = {}
        exec("\n".join(src), scope)
        self._run = scope["run"]

    def run(self, drive, n):
        seen = self._run(n, *(frozenset(drive.get(p, ())) for p in self.inputs))
        k = len(self.outputs)                            # a struct's first field is its highest bit
        return {p: [t for t, v in seen if v >> (k - 1 - i) & 1] for i, p in enumerate(self.outputs)}


def compile_spade():
    """Runs the Spade compiler on `hdl/src`; its report if it fails."""
    d = os.path.join(HERE, "hdl")
    if not os.path.isdir(os.path.join(d, "node_modules")):
        raise SystemExit("the Spade compiler is not installed: `npm ci --ignore-scripts` in doc/wiki/hdl")
    r = subprocess.run(["node", "compile.mjs", SV], cwd=d, capture_output=True, text=True, encoding="utf-8")
    if r.returncode:
        raise SystemExit("Spade: " + (r.stdout + r.stderr).strip())
    lock = json.load(open(os.path.join(d, "package-lock.json"), encoding="utf-8"))
    return lock["packages"]["node_modules/@spade-lang/spade"]["version"]


def output_fields(name, text):
    """The fields of the struct an entity returns, in order; None where it returns one bool."""
    out = re.search(rf"pub entity {name}\((?:[^()]|\([^()]*\))*\) -> (\w+)", text).group(1)
    if out == "bool":
        return None
    where = re.search(rf"use lib::(\w+)::{out};", text)
    if where:
        with open(os.path.join(HERE, "hdl", "src", where.group(1) + ".spade"), encoding="utf-8") as f:
            text = f.read()
    body = re.search(rf"pub struct {out} \{{(.*?)\}}", text, re.S).group(1)
    return [f.split(":")[0].strip() for f in re.sub(r"//[^\n]*", "", body).split(",") if f.strip()]


def same_on_noise(id, model, compiled, n=6000):
    """A text written by hand and the model of the same circuit are two descriptions: they must
    agree on any input, so also on noise, sparse and dense, far outside what the ports ask for."""
    rng = random.Random(id)
    for density in (0.002, 0.02, 0.1, 0.3, 0.5, 0.9):
        drive = {p: [t for t in range(n) if rng.random() < density * rng.choice((0.3, 1))] for p in model.inputs}
        a, b = model.run(drive, n), compiled.run(drive, n)
        for p in a:
            if a[p] != b[p]:
                first = min(set(a[p]) ^ set(b[p]))
                raise AssertionError(f"{id}: on noise of density {density} the text and the model differ at {p} from generation {first} on")


def cover(name):
    """{ip id: (covered, skipped)} of a module: `check_models.cover` with the compiled entity."""
    import check_models as CM
    import rtl
    modules, out = parse(open(SV, encoding="utf-8").read()), {}
    for id, (ip, spec) in CM.load([name]).items():
        t = time.time()
        m = spec.build()
        name, text = CM.text(spec)                       # printing settles the names of the ports
        named = (lambda p, x: rtl.ident(p)) if spec.written else (lambda p, x: x.name)
        ins, outs = ({named(p, x): p for p, x in ports.items()} for ports in (m.inputs, m.outputs))
        fields = output_fields(name, text)
        if fields and set(fields) != set(outs) or not fields and len(outs) != 1:
            raise Unknown(f"{id}: the entity gives {fields or 'one value'}, the component {sorted(outs)}")
        c = Compiled(modules, f"component_basis::{name}::{name}", {p: n for n, p in ins.items()}, {outs[f]: f for f in fields or outs})
        other = {k: "starts from another state than the printed text" for k in spec.variant if k not in spec.skip}
        done, skipped = CM.cover(ip, dataclasses.replace(spec, skip={**spec.skip, **other}, variant={}), build=lambda: c)
        if spec.written:
            same_on_noise(id, spec.build(), c)
        out[id] = (done, skipped, len(ip.experiments), time.time() - t)
    return out


def check(names=None, jobs=2):
    import check_models as CM
    with ProcessPoolExecutor(jobs) as pool:
        out = {}
        for r in pool.map(cover, names or CM.modules()):
            out.update(r)
    return out


if __name__ == "__main__":
    print("compiled by Spade", compile_spade())
    r = check(sys.argv[1:] or None)
    for id, (done, skipped, n, s) in r.items():
        print(f"ok    {id}: {len(done)} of {n} experiments, {s:.1f} s")
    print(f"{len(r)} entities, {sum(len(x[0]) for x in r.values())} of {sum(x[2] for x in r.values())} experiments")
