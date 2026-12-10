import itertools
import json
from pathlib import Path
import random
import shutil
import subprocess
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from inference_logic import ROOT, check_inference, tables


def oracle(ids, premises, conclusion):
    def formula(expr, state):
        op, v = next(iter(expr.items()))
        if op == "atom":
            return state[v]
        if op == "not":
            return not formula(v, state)
        p, q = (formula(x, state) for x in v)
        return {"and": p and q, "or": p or q, "implies": not p or q}[op]

    models = []
    for values in itertools.product((False, True), repeat=len(ids)):
        state = dict(zip(ids, reversed(values)))
        if all(formula(expr, state) for expr in premises):
            if not formula(conclusion, state):
                return {"status": "counterexample", "counterexample": state}
            models.append(state)
    return {"status": "valid" if models else "inconsistentPremises", "counterexample": None}


def examples():
    ids = list("ABCDEFGHIJ")
    a, b, c, d, e, f, g, h, i, j = ({"atom": k} for k in ids)
    return [
        (ids[:2], [a, {"implies": [a, b]}], b),
        (ids[:1], [a, {"not": a}], a),
        (ids[:2], [], {"or": [a, {"not": a}]}),
        (ids[:4], [d], {"and": [a, b]}),
        (ids, [j, i, h, g, f, e, d, c, b], a),  # first counterexample at world 1022
        (ids, [{"or": [a, b]}, {"not": a}], b),
    ]


class TestInferenceLogic(unittest.TestCase):
    def test_published_certificates_match_every_eight_world_mask_pair(self):
        for p, row in enumerate(tables()["certificates"]):
            for c, actual in enumerate(row):
                contrary = p & ~c
                first = (contrary & -contrary).bit_length() - 1
                expected = "I" if p == 0 else str(first) if contrary else "E"
                self.assertEqual(actual, expected, (p, c))

    def test_model_oracle(self):
        cases = examples()
        rng = random.Random(4827)
        for size in range(1, 9):
            ids = [f'p{i}' for i in range(size)]
            def tree(depth):
                if not depth or rng.randrange(4) == 0:
                    return {"atom": rng.choice(ids)}
                op = rng.choice(["not", "and", "or", "implies"])
                a = tree(depth - 1)
                return {op: a if op == "not" else [a, tree(depth - 1)]}
            for _ in range(6):
                cases.append((ids, [tree(3), tree(3)], tree(3)))
        for case in cases:
            with self.subTest(case=case):
                self.assertEqual(check_inference(*case, mode="snapshot"), oracle(*case))

    def test_schema_invalidity(self):
        p = {"atom": "P"}
        too_deep = p
        for _ in range(32):
            too_deep = {"not": too_deep}
        for invalid in ({}, {"atom": "Q"}, {"not": p, "atom": "P"}, {"eval": p}, {"or": [p]}, too_deep):
            with self.assertRaises(ValueError):
                check_inference(["P"], [], invalid, mode="snapshot")
        for ids in ([], ["P", "P"], ["P"] + list("abcdefghij")):
            with self.assertRaises(ValueError):
                check_inference(ids, [], p, mode="snapshot")

    @unittest.skipUnless(shutil.which("lake"), "Lean toolchain unavailable")
    def test_live_lean_matches_published_export_and_independent_oracle(self):
        p = subprocess.run(["lake", "env", "lean", "--run", "scripts/export_reasoning.lean"],
                           cwd=ROOT, capture_output=True, text=True, timeout=120, check=True)
        self.assertEqual(json.loads(p.stdout), tables())
        compiler = subprocess.run(["lake", "env", "lean", "scripts/check_inference.lean"], cwd=ROOT,
                                  capture_output=True, text=True, timeout=120)
        self.assertEqual(compiler.returncode, 0, compiler.stdout + compiler.stderr)
        for case in examples():
            with self.subTest(case=case):
                self.assertEqual(check_inference(*case, mode="live"), oracle(*case))
