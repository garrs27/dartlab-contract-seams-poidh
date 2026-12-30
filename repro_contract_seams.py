#!/usr/bin/env python3
"""DartLab Genome contract-seam probes (POIDH #1617/#1618 companion).

Stdlib only. Imports the six preview engines from DARTLAB_ENGINE_DIR
(default: ./engines/six-engine-preview relative to this file's parent repo).
Each probe prints one JSON line: name, expected_contract, observed.
Run: DARTLAB_ENGINE_DIR=/path/to/engines/six-engine-preview python3 repro_contract_seams.py
"""
import json
import os
import sys
from pathlib import Path

ENGINE_DIR = Path(os.environ.get(
    "DARTLAB_ENGINE_DIR",
    str(Path(__file__).resolve().parent / "engines" / "six-engine-preview"),
)).resolve()
sys.path.insert(0, str(ENGINE_DIR))

import causal  # noqa: E402
import connectivity  # noqa: E402
import push_sum  # noqa: E402
import queue_mm1  # noqa: E402
import ramsey  # noqa: E402
import regret_matching  # noqa: E402


def probe(name, expected, fn):
    try:
        observed = fn()
    except Exception as exc:  # noqa: BLE001 - probe records any rejection
        observed = {"raised": type(exc).__name__, "message": str(exc)}
    print(json.dumps({"probe": name, "expected_contract": expected,
                      "observed": observed}, default=str, sort_keys=True))


# 1. Silent typo: unknown keys are ignored by every engine, so a misspelled
#    optional key silently changes the question being answered.
probe("connectivity_typo_removedd",
      "unknown key 'removedd' should be rejected, not silently ignored",
      lambda: connectivity.graph({"nodes": 3, "edges": [[0, 1], [1, 2]],
                                  "removedd": [1]}))
probe("connectivity_correct_removed",
      "control: correctly spelled 'removed' removes node 1 -> sizes [1, 1]",
      lambda: connectivity.graph({"nodes": 3, "edges": [[0, 1], [1, 2]],
                                  "removed": [1]}))
probe("regret_typo_extra_key",
      "unknown key should be rejected",
      lambda: regret_matching.regret({"payoffs": [[3, 0], [0, 1]],
                                     "steps": 100, "stepz": 100000}))

# 2. Causal: strata absent from the sample are silently dropped and the
#    remaining strata reweighted; the estimand quietly becomes
#    'ATE over observed strata only' with no coverage field.
PROTOCOL = {
    "treatment": "t", "outcome": "y", "estimand": "ATE",
    "selection": "unselected",
    "confounders": ["z"], "mediators": [], "colliders": [],
    "adjust": ["z"], "observed": ["t", "y", "z"],
    "edges": [["z", "t"], ["z", "y"], ["t", "y"]],
    "consistency": True, "exchangeability": True, "measurement": True,
    "temporal_order": True, "no_interference": True, "positivity": True,
}
# Only z=0 present in sample; population also has z=1 (never observed).
ROWS_Z0_ONLY = ([{"t": 1, "y": 13.0, "z": 0}] * 50
                + [{"t": 0, "y": 10.0, "z": 0}] * 50)
probe("causal_missing_stratum",
      "estimate should flag that z=1 stratum is unobserved / coverage < 1",
      lambda: causal.estimate(dict(PROTOCOL), list(ROWS_Z0_ONLY)))

# 3. Queue: subnormal arrival rate vs huge service rate.
probe("queue_subnormal_arrival",
      "utilization > 0 whenever arrival_rate > 0 and stable",
      lambda: queue_mm1.queue({"arrival_rate": 1e-320,
                               "service_rate": 1e9}))
probe("queue_zero_arrival",
      "control: arrival 0 -> utilization 0, mean_system_time = 1/mu",
      lambda: queue_mm1.queue({"arrival_rate": 0, "service_rate": 2}))

# 4. Push-sum: duplicate edges and explicit self-loops are set semantics.
probe("push_sum_duplicate_edges",
      "duplicate/self-loop edges must not change estimates vs deduplicated",
      lambda: {
          "with_dupes": push_sum.push_sum(
              {"initial": [0.0, 10.0],
               "edges": [[0, 1], [0, 1], [0, 0], [1, 0], [1, 1]],
               "steps": 50})["estimates"],
          "deduped": push_sum.push_sum(
              {"initial": [0.0, 10.0], "edges": [[0, 1], [1, 0]],
               "steps": 50})["estimates"],
      })

# 5. Ramsey: witness must be triangle-free in both colours (independent check).
def ramsey_check():
    out = {}
    for n in (3, 4, 5, 6):
        r = ramsey.ramsey({"nodes": n})
        red = {tuple(e) for e in r["red_edges"]}
        from itertools import combinations
        bad = []
        for triple in combinations(range(n), 3):
            es = [tuple(sorted(e)) for e in combinations(triple, 2)]
            if all(e in red for e in es) or all(e not in red for e in es):
                bad.append(triple)
        out[n] = {"status": r["status"],
                  "colourings_examined": r["colourings_examined"],
                  "monochrome_triangles_in_witness": bad}
    return out

probe("ramsey_witness_independent_check",
      "COUNTEREXAMPLE witness has zero monochrome triangles; n=6 EXHAUSTED",
      ramsey_check)
