"""Run the models of `models/` against the experiments of their IPs:

    python check_models.py [module ...]      all modules of models/ without arguments
    python check_models.py --spade ID        print the Spade text of one IP's model

An experiment states what GHL saw at the ports (`check.py` holds that). A model covers the
experiment when, driven at the same generations, it is 1 at its outputs at exactly the
generations stated. Experiments a model does not cover are named in its `Spec.skip`, each with
the reason; nothing is left out silently. Exits 1 when a model disagrees with an experiment.
"""
import importlib
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)


def modules():
    d = os.path.join(HERE, "models")
    return sorted(f[:-3] for f in os.listdir(d) if f.endswith(".py") and f != "__init__.py")


def load(names=None):
    """{ip id: (ip, spec)} for the named modules: models/NAME.py beside ips/NAME.py."""
    out = {}
    for n in names or modules():
        ips = {p.id: p for p in importlib.import_module(f"ips.{n}").ips()}
        for id, spec in importlib.import_module(f"models.{n}").MODELS.items():
            assert id in ips, f"models/{n}.py: no IP {id} in ips/{n}.py"
            out[id] = (ips[id], spec)
    return out


def text(spec):
    """(the entity's name, its Spade text): the file written by hand, or what the model prints."""
    m = spec.build()
    if not spec.written:
        return m.name, m.spade()
    with open(os.path.join(HERE, "hdl", "src", m.name + ".spade"), encoding="utf-8") as f:
        return m.name, f.read()


def cover(ip, spec, build=None):
    """Run every experiment the model covers (`build`: another maker of what is run); ([covered names], {skipped: reason}). Raises
    AssertionError where the model and the experiment disagree."""
    names = [e.name for e in ip.experiments]
    for table in (spec.skip, spec.given, spec.variant):
        for name in table:
            assert name in names, f"{ip.id}: the model names an experiment that is not there: {name}"
    done = []
    for e in ip.experiments:
        if e.name in spec.skip:
            continue
        m = build() if build else spec.build(**spec.variant.get(e.name, {}))
        drive = {}
        for key, times in e.drive.items():
            assert isinstance(key, str) and key in m.inputs, f"{ip.id} / {e.name}: the experiment drives {key}, which is no input of the model (cover it, or skip it with the reason)"
            drive[key] = times
        for key, times in spec.given.get(e.name, {}).items():
            drive[key] = sorted(set(drive.get(key, [])) | set(times))
        seen = m.run(drive, e.run)
        compared = 0
        for key, want in e.expect.items():
            if not (isinstance(key, str) and key in m.outputs):
                continue                                    # an input's own wire, or an inner cell
            got = seen[key]
            if e.window:
                got = [t for t in got if e.window[0] <= t < e.window[1]]
            assert got == list(want), f"{ip.id} / {e.name}: the model's {key} is 1 at {_short(got)}, GHL's at {_short(list(want))}"
            compared += 1
        assert compared, f"{ip.id} / {e.name}: the experiment states nothing about an output of the model (skip it with the reason)"
        done.append(e.name)
    return done, dict(spec.skip)


def _short(ts, n=24):
    return str(ts) if len(ts) <= n else f"{ts[:n]} ... ({len(ts)} in all)"


def main():
    args = sys.argv[1:]
    if args[:1] == ["--spade"]:
        found = load()
        print(text(found[args[1]][1])[1])
        return
    bad = 0
    for n in args or modules():
        for id, (ip, spec) in load([n]).items():
            t = time.time()
            try:
                done, skipped = cover(ip, spec)
                text(spec)
                print(f"ok    {n}: {id}: {len(done)} of {len(ip.experiments)} experiments" + (f", skipped: {', '.join(skipped)}" if skipped else "") + f", {time.time() - t:.1f} s")
            except AssertionError as e:
                bad += 1
                print(f"FAIL  {n}: {e}")
        ips = [p.id for p in importlib.import_module(f"ips.{n}").ips()]
        missing = [i for i in ips if i not in importlib.import_module(f"models.{n}").MODELS]
        if missing:
            print(f"      {n}: no model for {', '.join(missing)}")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
