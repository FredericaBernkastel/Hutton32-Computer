"""Run the experiments of the IPs in GHL: `python check.py [--extra] [module ...]` (all modules of
`ips/` without arguments). Prints a line an IP; exits 1 when an experiment does not hold. With
`--extra` a module's own `extra_checks()` runs too: what an `Experiment` cannot say."""
import importlib
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ip as I  # noqa: E402


def modules():
    here = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ips")
    return sorted(f[:-3] for f in os.listdir(here) if f.endswith(".py") and f != "__init__.py")


def main():
    extra = "--extra" in sys.argv
    names = [a for a in sys.argv[1:] if a != "--extra"] or modules()
    bad = 0
    for name in names:
        mod = importlib.import_module(f"ips.{name}")
        for p in mod.ips():
            t = time.time()
            try:
                I.check(p)
                print(f"ok    {name}: {p.id}: {len(p.experiments)} experiments, {time.time() - t:.1f} s")
            except AssertionError as e:
                bad += 1
                print(f"FAIL  {name}: {e}")
        if extra and hasattr(mod, "extra_checks"):
            t = time.time()
            try:
                mod.extra_checks()
                print(f"ok    {name}: extra checks, {time.time() - t:.1f} s")
            except AssertionError as e:
                bad += 1
                print(f"FAIL  {name}: extra checks: {e}")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
