"""Exact small-scale model of the sufficiency-necessity gap in task synthesis.

A task is built from evidence: atomic leaf facts (some visually grounded,
some textual) composed by derivation rules into intermediate answers and
finally the target (AND of premises -> conclusion; several rules for one
conclusion are OR alternatives).  Leaf facts are retrievable through their
channel; intermediate answers are not retrievable, only derivable.  The
construction evidence is *sufficient* by design.  It is *necessary* only
if no cheaper route exists: a visual fact recoverable from text alone, a
premise bypassed through a shortcut rule the constructor did not intend,
or an intermediate answer leaked into the prompt.

Everything here is exact: closures over finite fact sets, exhaustive subset
enumeration for minimal sufficient sets and backbones, and Fraction
probabilities obtained by enumerating independent per-fact flags
(text-recoverable / bypassable / leaked / retrieval-fails).
"""

from __future__ import annotations

import itertools
import random
from dataclasses import dataclass
from fractions import Fraction

DERIVED = "derived"  # channel of intermediate answers: not retrievable


@dataclass(frozen=True)
class Rule:
    premises: frozenset
    conclusion: str
    cost: int = 1          # solver effort of using this derivation step
    intended: bool = True  # False for shortcut/bypass rules the world allows


@dataclass
class Task:
    facts: dict            # name -> "visual" | "text" | "both" | "derived"
    rules: list            # list[Rule]
    target: str
    prompt: frozenset = frozenset()        # facts given away (leak)
    construction: frozenset = frozenset()  # evidence used to build query

    @property
    def evidence(self):
        return [n for n, ch in self.facts.items() if ch != DERIVED]

    def retrievable(self, channel_access):
        """Leaf facts obtainable directly given channel access."""
        return {n for n, ch in self.facts.items()
                if ch == "both" or (ch != DERIVED and ch in channel_access)}


def closure(seeds, rules):
    """Least fixed point of derivable facts from seeds under rules."""
    known = set(seeds)
    changed = True
    while changed:
        changed = False
        for r in rules:
            if r.conclusion not in known and r.premises <= known:
                known.add(r.conclusion)
                changed = True
    return known


def solvable(task, channel_access=("visual", "text"), use_shortcuts=True,
             banned=frozenset()):
    """Can the solver derive the target under the given access regime?

    Banning a fact removes it from retrieval and from the prompt, and
    blocks rules concluding it (operational necessity test).
    """
    seeds = (task.retrievable(set(channel_access))
             | set(task.prompt)) - set(banned)
    rules = [r for r in task.rules
             if (use_shortcuts or r.intended)
             and r.conclusion not in banned]
    return task.target in closure(seeds, rules)


def direct_recovery(task):
    """Target derivable with no retrieval at all: prompt leaks plus
    premise-free shortcut rules only."""
    seeds = set(task.prompt)
    return task.target in closure(seeds, task.rules)


def minimal_sufficient_sets(task, use_shortcuts=True):
    """All inclusion-minimal evidence seed sets deriving the target
    (prompt facts always present).  Exhaustive: |evidence| <= ~18."""
    candidates = sorted(task.evidence)
    rules = [r for r in task.rules if use_shortcuts or r.intended]
    sufficient = []
    for mask in range(1 << len(candidates)):
        seeds = {candidates[i] for i in range(len(candidates))
                 if mask >> i & 1} | set(task.prompt)
        if task.target in closure(seeds, rules):
            sufficient.append(frozenset(seeds - set(task.prompt)))
    return [s for s in sufficient if not any(t < s for t in sufficient)]


def backbone(task, **kw):
    """Evidence present in every minimal sufficient set: truly necessary."""
    mss = minimal_sufficient_sets(task, **kw)
    if not mss:
        return frozenset()
    return frozenset.intersection(*mss)


def necessity(task, fact, **kw):
    """True iff banning `fact` makes the task unsolvable under full access."""
    return solvable(task, **kw) and not solvable(task, banned={fact}, **kw)


# --------------------------------------------------------------------------
# Cheapest derivation (what a cost-minimising solver actually exercises)
# --------------------------------------------------------------------------

def cheapest_derivation(task, channel_access=("visual", "text"),
                        use_shortcuts=True, fact_cost=None):
    """Minimum-cost derivation of the target (AND-OR shortest path).

    Returns (cost, used_evidence, used_rules) or None.  Retrieving a leaf
    costs 1 by default; prompt facts cost 0; facts outside the channel
    access cannot be retrieved.
    """
    access = task.retrievable(set(channel_access)) | set(task.prompt)
    rules = [r for r in task.rules if use_shortcuts or r.intended]
    best = {}
    for name in task.facts:
        if name in task.prompt:
            best[name] = (0, frozenset(), frozenset())
        elif name in access:
            c = 1 if fact_cost is None else fact_cost.get(name, 1)
            best[name] = (c, frozenset({name}), frozenset())
    changed = True
    while changed:
        changed = False
        for r in rules:
            if all(p in best for p in r.premises):
                cost = r.cost + sum(best[p][0] for p in r.premises)
                if r.conclusion not in best or cost < best[r.conclusion][0]:
                    used_f = frozenset().union(
                        *[best[p][1] for p in r.premises]) if r.premises \
                        else frozenset()
                    used_r = (frozenset().union(
                        *[best[p][2] for p in r.premises]) | {r}
                        if r.premises else frozenset({r}))
                    best[r.conclusion] = (cost, used_f, used_r)
                    changed = True
    return best.get(task.target)


# --------------------------------------------------------------------------
# Canonical task families.  Evidence v_i (visual leaves) and intermediate
# answers a_i with a_i derived from {a_{i-1}, v_i}; target = a_L renamed.
# --------------------------------------------------------------------------

def chain_task(length, visual=True, shortcut_at=None, leak_at=None):
    """Chain of `length` evidence facts; a_i needs a_{i-1} and v_i.

    shortcut_at=k adds a premise-free rule deriving a_k (premise bypass of
    the first k steps); leak_at=k puts intermediate answer a_k in prompt.
    """
    facts, rules = {}, []
    prev = None
    for i in range(1, length + 1):
        facts[f"v{i}"] = "visual" if visual else "text"
        concl = "target" if i == length else f"a{i}"
        facts[concl] = DERIVED
        premises = {f"v{i}"} if prev is None else {prev, f"v{i}"}
        rules.append(Rule(frozenset(premises), concl))
        prev = concl
    if shortcut_at is not None:
        concl = "target" if shortcut_at == length else f"a{shortcut_at}"
        rules.append(Rule(frozenset(), concl, intended=False))
    prompt = frozenset()
    if leak_at is not None:
        prompt = frozenset({"target" if leak_at == length
                            else f"a{leak_at}"})
    return Task(facts, rules, "target", prompt=prompt,
                construction=frozenset(f"v{i}"
                                       for i in range(1, length + 1)))


def parallel_task(paths, length):
    """Target derivable from any one of `paths` independent chains of
    `length` visual evidence facts (redundancy)."""
    facts, rules, tops = {}, [], []
    for p in range(paths):
        prev = None
        for i in range(1, length + 1):
            facts[f"p{p}v{i}"] = "visual"
            concl = f"p{p}a{i}"
            facts[concl] = DERIVED
            premises = {f"p{p}v{i}"} if prev is None else {prev, f"p{p}v{i}"}
            rules.append(Rule(frozenset(premises), concl))
            prev = concl
        tops.append(prev)
    facts["target"] = DERIVED
    for t in tops:
        rules.append(Rule(frozenset({t}), "target"))
    return Task(facts, rules, "target",
                construction=frozenset(n for n, ch in facts.items()
                                       if ch != DERIVED))


def and_task(branches, length):
    """Target needs ALL `branches` chains of `length` visual facts."""
    facts, rules, tops = {}, [], []
    for b in range(branches):
        prev = None
        for i in range(1, length + 1):
            facts[f"b{b}v{i}"] = "visual"
            concl = f"b{b}a{i}"
            facts[concl] = DERIVED
            premises = {f"b{b}v{i}"} if prev is None else {prev, f"b{b}v{i}"}
            rules.append(Rule(frozenset(premises), concl))
            prev = concl
        tops.append(prev)
    facts["target"] = DERIVED
    rules.append(Rule(frozenset(tops), "target"))
    return Task(facts, rules, "target",
                construction=frozenset(n for n, ch in facts.items()
                                       if ch != DERIVED))


# --------------------------------------------------------------------------
# Exact flag ensembles over a visual chain: each evidence fact v_i may be
# text-recoverable w.p. r; each step i may admit a premise-free shortcut
# deriving a_i w.p. b; each intermediate a_i (i<L) may leak w.p. l.
# --------------------------------------------------------------------------

def chain_gap_probabilities(length, r=Fraction(0), b=Fraction(0),
                            l=Fraction(0)):
    """Exact gap probabilities for a visual chain (Fraction enumeration).

    Returns: no_visual P(solvable text-only); direct P(direct recovery,
    no retrieval); necessary expected fraction of evidence facts that are
    operationally necessary under full access; visual_exercised expected
    fraction of intended visual facts used by a cheapest derivation.
    """
    totals = {k: Fraction(0) for k in
              ("no_visual", "direct", "necessary", "visual_exercised")}
    # Per combo, metrics have O(L) closed forms (cross-checked against
    # brute-force closure/necessity/cheapest-derivation in the tests):
    # let m = latest step with a shortcut or leak (0 if none).  A cheapest
    # solver starts at a_m and retrieves v_{m+1..L}; v_i is necessary iff
    # no shortcut/leak sits at a step >= i; text-only solvability holds
    # iff some start point s (0, or a shortcut/leak step) has every
    # v_{s+1..L} text-recoverable; direct recovery iff shortcut at L.
    for combo in itertools.product(range(8), repeat=length):
        prob = Fraction(1)
        for flags in combo:
            rec, byp, leak = flags & 1, flags & 2, flags & 4
            prob *= (r if rec else 1 - r) * (b if byp else 1 - b) \
                * (l if leak else 1 - l)
            if prob == 0:
                break
        if prob == 0:
            continue
        starts = [0] + [i for i, flags in enumerate(combo, start=1)
                        if flags & 6 and i < length or flags & 2]
        m = max(starts)
        if any(all(combo[j] & 1 for j in range(s, length))
               for s in starts):
            totals["no_visual"] += prob
        if combo[-1] & 2:
            totals["direct"] += prob
        nec = sum(1 for i in range(1, length + 1)
                  if not any(s >= i for s in starts if s > 0))
        totals["necessary"] += prob * Fraction(nec, length)
        totals["visual_exercised"] += prob * Fraction(length - m, length)
    return totals


def robustness(paths, length, e):
    """P(solvable) when each visual fact independently fails retrieval
    w.p. e, `paths` redundant chains: 1 - (1 - (1-e)^length)^paths."""
    return 1 - (1 - (1 - e) ** length) ** paths


def no_visual_parallel(paths, length, r):
    """P(solvable text-only) with redundant chains, each visual fact
    text-recoverable w.p. r: 1 - (1 - r^length)^paths."""
    return 1 - (1 - r ** length) ** paths


# --------------------------------------------------------------------------
# Random layered DAG census: leaves are evidence, upper nodes derived.
# --------------------------------------------------------------------------

def random_task(rng, layers=3, width=3, visual_share=Fraction(2, 3),
                shortcut_prob=Fraction(1, 4), leak_prob=Fraction(1, 6),
                recoverable_prob=Fraction(1, 3)):
    """Layered AND/OR evidence DAG.  Layer 0 = evidence leaves (visual
    w.p. visual_share; a visual leaf is text-recoverable, channel "both",
    w.p. recoverable_prob).  Upper nodes are derived answers with 1-2
    intended rules over the layer below.  Shortcut rules derive a derived
    node from nothing w.p. shortcut_prob; intermediate answers leak into
    the prompt w.p. leak_prob."""
    facts, rules, prev = {}, [], []
    for layer in range(layers):
        cur = []
        for j in range(width):
            name = f"L{layer}_{j}"
            cur.append(name)
            if layer == 0:
                if rng.random() < float(visual_share):
                    facts[name] = "both" if rng.random() < float(
                        recoverable_prob) else "visual"
                else:
                    facts[name] = "text"
            else:
                facts[name] = DERIVED
                for _ in range(rng.choice([1, 1, 2])):
                    k = rng.randint(1, min(2, len(prev)))
                    rules.append(Rule(frozenset(rng.sample(prev, k)), name))
        prev = cur
    facts["target"] = DERIVED
    rules.append(Rule(frozenset(rng.sample(prev, rng.randint(1, len(prev)))),
                      "target"))
    derived = [n for n, ch in facts.items()
               if ch == DERIVED and n != "target"]
    for n in derived:
        if rng.random() < float(shortcut_prob):
            rules.append(Rule(frozenset(), n, intended=False))
    prompt = frozenset(n for n in derived
                       if rng.random() < float(leak_prob))
    return Task(facts, rules, "target", prompt=prompt,
                construction=frozenset(task_evidence(facts)))


def task_evidence(facts):
    return [n for n, ch in facts.items() if ch != DERIVED]


def census(n_tasks=400, seed=20261222, **kw):
    """Gap-metric distribution over random tasks (exact per task)."""
    rng = random.Random(seed)
    stats = {"counted": 0, "solvable_no_visual": 0, "direct": 0,
             "construction": Fraction(0), "min_sufficient": Fraction(0),
             "backbone": Fraction(0), "necessary_frac": Fraction(0),
             "visual_exercised_frac": Fraction(0),
             "weave_no_visual": 0, "weave_direct": 0,
             "weave_necessary_frac": Fraction(0)}
    for _ in range(n_tasks):
        task = random_task(rng, **kw)
        if not solvable(task):
            continue
        stats["counted"] += 1
        if solvable(task, channel_access=("text",)):
            stats["solvable_no_visual"] += 1
        if direct_recovery(task):
            stats["direct"] += 1
        mss = minimal_sufficient_sets(task)
        stats["construction"] += len(task.construction)
        stats["min_sufficient"] += min(len(s) for s in mss)
        stats["backbone"] += len(backbone(task))
        ev = task.evidence
        stats["necessary_frac"] += Fraction(
            sum(1 for n in ev if necessity(task, n)), len(ev))
        deriv = cheapest_derivation(task)
        visual = {n for n in ev if task.facts[n] in ("visual", "both")}
        if visual and deriv:
            stats["visual_exercised_frac"] += Fraction(
                len(deriv[1] & visual), len(visual))
        woven = weave(task)
        if solvable(woven, channel_access=("text",)):
            stats["weave_no_visual"] += 1
        if direct_recovery(woven):
            stats["weave_direct"] += 1
        stats["weave_necessary_frac"] += Fraction(
            sum(1 for n in ev if necessity(woven, n)), len(ev))
    return stats


# --------------------------------------------------------------------------
# Interventions (EvidenceWeave-style) and solver-based filtering
# --------------------------------------------------------------------------

def weave(task):
    """EvidenceWeave-style fixes: (1) evidence access — visual facts no
    longer text-recoverable ("both" -> "visual"); (2) premise dependence —
    shortcut rules removed; (3) information exposure — prompt leaks
    removed.  Intended solvability is preserved iff intended rules alone
    derive the target from retrievable evidence."""
    facts = {n: ("visual" if ch == "both" else ch)
             for n, ch in task.facts.items()}
    rules = [r for r in task.rules if r.intended]
    return Task(facts, rules, task.target, prompt=frozenset(),
                construction=task.construction)


def filter_bias(lengths, r, b, l):
    """Solver-based filtering keeps only tasks not solvable text-only;
    exact conditional distribution over chain length (uniform prior)."""
    weights = {}
    for length in lengths:
        gap = chain_gap_probabilities(length, r=r, b=b, l=l)
        weights[length] = 1 - gap["no_visual"]
    total = sum(weights.values())
    return {length: w / total for length, w in weights.items()}
