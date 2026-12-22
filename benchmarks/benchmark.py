"""Benchmark tables for evidencegap-lab (exact Fractions throughout)."""
import time
from fractions import Fraction as F

from evidencegap.core import (
    and_task, backbone, census, chain_gap_probabilities, filter_bias,
    minimal_sufficient_sets, no_visual_parallel, parallel_task, robustness,
)


def pct(x):
    return f"{float(x) * 100:.2f}%"


def main():
    print("== 1. Chain length vs text-only solvability (r=1/2, b=l=1/5) ==")
    for length in [1, 2, 3, 4, 5, 6]:
        g = chain_gap_probabilities(length, r=F(1, 2), b=F(1, 5), l=F(1, 5))
        print(f"L={length} no_visual={pct(g['no_visual'])} "
              f"direct={pct(g['direct'])} necessary={pct(g['necessary'])} "
              f"visual_exercised={pct(g['visual_exercised'])}")

    print("\n== 2. Each gap channel alone (L=4) ==")
    for label, kw in [("recoverable r=1/2", dict(r=F(1, 2))),
                      ("shortcut    b=1/5", dict(b=F(1, 5))),
                      ("leak        l=1/5", dict(l=F(1, 5))),
                      ("all three", dict(r=F(1, 2), b=F(1, 5), l=F(1, 5)))]:
        g = chain_gap_probabilities(4, **kw)
        print(f"{label}: no_visual={pct(g['no_visual'])} "
              f"direct={pct(g['direct'])} necessary={pct(g['necessary'])} "
              f"exercised={pct(g['visual_exercised'])}")

    print("\n== 3. Construction vs minimal sufficient vs backbone ==")
    for label, task in [("AND 3 branches x 3", and_task(3, 3)),
                        ("parallel 3 paths x 3", parallel_task(3, 3)),
                        ("parallel 2 paths x 4", parallel_task(2, 4))]:
        mss = minimal_sufficient_sets(task)
        print(f"{label}: construction={len(task.construction)} "
              f"min_sufficient={min(len(s) for s in mss)} "
              f"backbone={len(backbone(task))} #mss={len(mss)}")

    print("\n== 4. Random layered DAG census (400 tasks, exact per task) ==")
    s = census(400)
    n = s["counted"]
    print(f"counted={n} no_visual={s['solvable_no_visual'] / n:.2%} "
          f"direct={s['direct'] / n:.2%}")
    print(f"avg construction={float(s['construction'] / n):.2f} "
          f"min_sufficient={float(s['min_sufficient'] / n):.2f} "
          f"backbone={float(s['backbone'] / n):.2f}")
    print(f"necessary_frac={float(s['necessary_frac'] / n):.2%} "
          f"visual_exercised={float(s['visual_exercised_frac'] / n):.2%}")
    print(f"after weave: no_visual={s['weave_no_visual'] / n:.2%} "
          f"direct={s['weave_direct'] / n:.2%} "
          f"necessary_frac={float(s['weave_necessary_frac'] / n):.2%}")

    print("\n== 5. Redundancy: robustness vs gap (L=4, e=1/10, r=1/2) ==")
    for paths in [1, 2, 3, 4, 6]:
        print(f"paths={paths} robust={pct(robustness(paths, 4, F(1, 10)))} "
              f"no_visual={pct(no_visual_parallel(paths, 4, F(1, 2)))}")

    print("\n== 6. Solver-based filtering bias over chain length ==")
    post = filter_bias([1, 2, 3, 4, 5, 6], F(1, 2), F(1, 5), F(1, 5))
    for length, p in post.items():
        print(f"L={length} prior=16.67% posterior={pct(p)}")

    print("\n== 7. Necessity collapse as shortcut rate grows (L=5) ==")
    for b in [F(0), F(1, 10), F(1, 5), F(2, 5)]:
        g = chain_gap_probabilities(5, b=b)
        print(f"b={float(b):.2f} necessary={pct(g['necessary'])} "
              f"exercised={pct(g['visual_exercised'])} "
              f"direct={pct(g['direct'])}")

    print("\n== 8. Exact enumeration cost ==")
    for length in [3, 4, 5, 6]:
        t0 = time.perf_counter()
        chain_gap_probabilities(length, r=F(1, 2), b=F(1, 5), l=F(1, 5))
        print(f"L={length} combos={8 ** length} "
              f"time={time.perf_counter() - t0:.2f}s")


if __name__ == "__main__":
    main()
