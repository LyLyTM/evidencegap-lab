import itertools
import unittest
from fractions import Fraction as F

from evidencegap.core import (
    Rule, Task, and_task, backbone, census, chain_gap_probabilities,
    chain_task, cheapest_derivation, closure, direct_recovery, filter_bias,
    minimal_sufficient_sets, necessity, no_visual_parallel, parallel_task,
    robustness, solvable, weave,
)


class TestClosureAndAccess(unittest.TestCase):
    def test_chain_needs_every_fact(self):
        t = chain_task(4)
        self.assertTrue(solvable(t))
        self.assertFalse(solvable(t, channel_access=("text",)))
        for i in range(1, 5):
            self.assertTrue(necessity(t, f"v{i}"))

    def test_text_chain_solvable_without_visual(self):
        t = chain_task(3, visual=False)
        self.assertTrue(solvable(t, channel_access=("text",)))

    def test_shortcut_bypasses_prefix(self):
        t = chain_task(4, shortcut_at=3)
        # only v4 still needed; v1..v3 no longer necessary
        self.assertTrue(necessity(t, "v4"))
        for i in (1, 2, 3):
            self.assertFalse(necessity(t, f"v{i}"))
        self.assertFalse(solvable(t, channel_access=("text",)))

    def test_leak_alone_not_direct_until_last_step(self):
        self.assertFalse(direct_recovery(chain_task(4, leak_at=2)))
        self.assertTrue(direct_recovery(chain_task(4, shortcut_at=4)))
        t = chain_task(4, leak_at=3)
        self.assertTrue(necessity(t, "v4"))
        self.assertFalse(necessity(t, "v1"))

    def test_closure_fixed_point(self):
        rules = [Rule(frozenset({"a"}), "b"), Rule(frozenset({"b"}), "c")]
        self.assertEqual(closure({"a"}, rules), {"a", "b", "c"})
        self.assertEqual(closure(set(), rules), set())


class TestMinimalSufficient(unittest.TestCase):
    def test_and_task_backbone_is_everything(self):
        t = and_task(3, 3)
        self.assertEqual(len(backbone(t)), 9)
        self.assertEqual([len(s) for s in minimal_sufficient_sets(t)], [9])

    def test_parallel_task_empty_backbone(self):
        t = parallel_task(3, 3)
        self.assertEqual(backbone(t), frozenset())
        sizes = sorted(len(s) for s in minimal_sufficient_sets(t))
        self.assertEqual(sizes, [3, 3, 3])

    def test_construction_can_exceed_minimal(self):
        t = parallel_task(2, 4)
        self.assertEqual(len(t.construction), 8)
        self.assertEqual(min(len(s) for s in minimal_sufficient_sets(t)), 4)


class TestCheapestDerivation(unittest.TestCase):
    def test_solver_takes_shortcut(self):
        t = chain_task(4, shortcut_at=3)
        cost, used, _ = cheapest_derivation(t)
        self.assertEqual(used, frozenset({"v4"}))
        full_cost, full_used, _ = cheapest_derivation(
            chain_task(4), use_shortcuts=True)
        self.assertEqual(len(full_used), 4)
        self.assertLess(cost, full_cost)

    def test_no_visual_no_derivation(self):
        self.assertIsNone(cheapest_derivation(
            chain_task(3), channel_access=("text",)))


class TestChainGapExact(unittest.TestCase):
    def test_no_flags_no_gap(self):
        g = chain_gap_probabilities(4)
        self.assertEqual(g["no_visual"], 0)
        self.assertEqual(g["direct"], 0)
        self.assertEqual(g["necessary"], 1)
        self.assertEqual(g["visual_exercised"], 1)

    def test_recoverable_only_is_r_to_L(self):
        for length in range(1, 6):
            g = chain_gap_probabilities(length, r=F(1, 2))
            self.assertEqual(g["no_visual"], F(1, 2) ** length)
            # necessity is about banning evidence, not channel: still 1
            self.assertEqual(g["necessary"], 1)

    def test_shortcut_only_direct_is_b(self):
        # direct recovery needs a shortcut at the final step only
        g = chain_gap_probabilities(4, b=F(1, 5))
        self.assertEqual(g["direct"], F(1, 5))
        self.assertEqual(g["no_visual"], F(1, 5))  # text-only also needs it

    def test_leak_only_never_direct_never_text(self):
        g = chain_gap_probabilities(4, l=F(1, 2))
        self.assertEqual(g["direct"], 0)
        self.assertEqual(g["no_visual"], 0)
        self.assertLess(g["necessary"], 1)

    def test_gap_grows_with_each_flag(self):
        base = chain_gap_probabilities(4, r=F(1, 2))
        more = chain_gap_probabilities(4, r=F(1, 2), b=F(1, 5), l=F(1, 5))
        self.assertGreater(more["no_visual"], base["no_visual"])
        self.assertLess(more["necessary"], base["necessary"])
        self.assertLess(more["visual_exercised"], base["visual_exercised"])


class TestRobustnessTradeoff(unittest.TestCase):
    def test_closed_form_matches_enumeration(self):
        paths, length, e = 2, 3, F(1, 10)
        names = [f"p{p}v{i}" for p in range(paths)
                 for i in range(1, length + 1)]
        total = F(0)
        for mask in range(1 << len(names)):
            failed = {names[i] for i in range(len(names)) if mask >> i & 1}
            prob = e ** len(failed) * (1 - e) ** (len(names) - len(failed))
            if solvable(parallel_task(paths, length), banned=failed):
                total += prob
        self.assertEqual(total, robustness(paths, length, e))

    def test_redundancy_helps_robustness_hurts_necessity(self):
        e, r = F(1, 10), F(1, 2)
        self.assertLess(robustness(1, 4, e), robustness(3, 4, e))
        self.assertLess(no_visual_parallel(1, 4, r),
                        no_visual_parallel(3, 4, r))
        self.assertEqual(no_visual_parallel(1, 4, r), r ** 4)


class TestWeaveAndFilter(unittest.TestCase):
    def test_weave_closes_all_three_channels(self):
        t = chain_task(4, shortcut_at=3, leak_at=2)
        t.facts["v4"] = "both"
        self.assertTrue(solvable(t, channel_access=("text",)))
        w = weave(t)
        self.assertFalse(solvable(w, channel_access=("text",)))
        self.assertFalse(direct_recovery(w))
        self.assertTrue(solvable(w))  # intended route preserved
        for i in range(1, 5):
            self.assertTrue(necessity(w, f"v{i}"))

    def test_filter_bias_shifts_to_longer_chains(self):
        post = filter_bias([1, 2, 3, 4], F(1, 2), F(0), F(0))
        self.assertEqual(sum(post.values()), 1)
        self.assertLess(post[1], F(1, 4))
        self.assertGreater(post[4], F(1, 4))
        # exact: weights 1-(1/2)^L
        w = {L: 1 - F(1, 2) ** L for L in [1, 2, 3, 4]}
        self.assertEqual(post[1], w[1] / sum(w.values()))


class TestCensus(unittest.TestCase):
    def test_census_invariants(self):
        s = census(120, seed=7)
        self.assertGreater(s["counted"], 0)
        self.assertLessEqual(s["solvable_no_visual"], s["counted"])
        self.assertLessEqual(s["direct"], s["counted"])
        # weaving never opens a gap channel
        self.assertLessEqual(s["weave_no_visual"], s["solvable_no_visual"])
        self.assertEqual(s["weave_direct"], 0)
        self.assertGreaterEqual(s["weave_necessary_frac"],
                                s["necessary_frac"])
        # construction evidence is never smaller than minimal sufficient
        self.assertGreaterEqual(s["construction"], s["min_sufficient"])
        self.assertGreaterEqual(s["min_sufficient"], s["backbone"])


if __name__ == "__main__":
    unittest.main()


class TestChainFormulaVsBruteForce(unittest.TestCase):
    def test_metrics_match_brute_force(self):
        # Recompute chain_gap_probabilities by brute force over flag
        # combos using the generic closure machinery, L=3.
        from evidencegap.core import DERIVED, Task as T
        length, r, b, l = 3, F(1, 3), F(1, 4), F(1, 5)
        brute = {k: F(0) for k in
                 ("no_visual", "direct", "necessary", "visual_exercised")}
        for combo in itertools.product(range(8), repeat=length):
            prob = F(1)
            facts, rules, prompt, prev = {}, [], set(), None
            for i, flags in enumerate(combo, start=1):
                rec, byp, leak = flags & 1, flags & 2, flags & 4
                prob *= (r if rec else 1 - r) * (b if byp else 1 - b) \
                    * (l if leak else 1 - l)
                facts[f"v{i}"] = "both" if rec else "visual"
                concl = "target" if i == length else f"a{i}"
                facts[concl] = DERIVED
                prem = {f"v{i}"} if prev is None else {prev, f"v{i}"}
                rules.append(Rule(frozenset(prem), concl))
                if byp:
                    rules.append(Rule(frozenset(), concl, intended=False))
                if leak and i < length:
                    prompt.add(concl)
                prev = concl
            task = T(facts, rules, "target", prompt=frozenset(prompt))
            if solvable(task, channel_access=("text",)):
                brute["no_visual"] += prob
            if direct_recovery(task):
                brute["direct"] += prob
            brute["necessary"] += prob * F(
                sum(1 for i in range(1, length + 1)
                    if necessity(task, f"v{i}")), length)
            brute["visual_exercised"] += prob * F(
                len(cheapest_derivation(task)[1]), length)
        self.assertEqual(brute, chain_gap_probabilities(length, r, b, l))
