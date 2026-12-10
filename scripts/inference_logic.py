"""Audit a named propositional reconstruction with the published Lean verdicts."""
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
CERTIFICATES = ROOT / "web/reasoning.json"
CERTIFICATE_SHA256 = "82c2c71e6fb0a1ff67f3a24ddfd750ae63bb5751118d4213c251f149c65a87a1"


class InferenceMismatch(RuntimeError):
    """Two independent evaluations or a pinned model artifact disagree."""


@lru_cache(maxsize=1)
def tables():
    payload = CERTIFICATES.read_bytes()
    if hashlib.sha256(payload).hexdigest() != CERTIFICATE_SHA256:
        raise InferenceMismatch("Propositional tables differ from the pinned Lean export.")
    return json.loads(payload)


def compile_formulas(atoms, premises, conclusion, *, max_nodes=512, max_depth=32):
    if (not isinstance(atoms, list) or not 1 <= len(atoms) <= 10
            or any(not isinstance(i, str) or not i.strip() or len(i) > 128 for i in atoms)
            or len(set(atoms)) != len(atoms)):
        raise ValueError("Declare 1 to 10 distinct nonempty atom IDs.")
    if not isinstance(premises, list) or len(premises) > 32:
        raise ValueError("Supply a list of at most 32 premises.")
    nodes = 0

    def compile_node(node, depth):
        nonlocal nodes
        nodes += 1
        if nodes > max_nodes or depth > max_depth:
            raise ValueError(f"Expressions exceed depth {max_depth} or the {max_nodes}-node budget.")
        if not isinstance(node, dict) or len(node) != 1:
            raise ValueError("Each formula needs exactly one operator.")
        op, value = next(iter(node.items()))
        if op == "atom":
            if not isinstance(value, str) or value not in atoms:
                raise ValueError("Undeclared atom.")
            return (op, atoms.index(value))
        if op == "not":
            return (op, compile_node(value, depth + 1))
        if op not in ("and", "or", "implies") or not isinstance(value, list) or len(value) != 2:
            raise ValueError("Use a known binary operator with exactly two operands.")
        return (op, compile_node(value[0], depth + 1), compile_node(value[1], depth + 1))

    return [compile_node(expr, 1) for expr in premises], compile_node(conclusion, 1)


def snapshot_verdict(atoms, premises, conclusion):
    clauses, target = compile_formulas(atoms, premises, conclusion)
    export = tables()
    operations = export["operations"]

    def holds(expr, world):
        op = expr[0]
        if op == "atom":
            return bool(world & (1 << expr[1]))
        p = holds(expr[1], world)
        q = False if op == "not" else holds(expr[2], world)
        return operations[2 * p + q][op]

    count = 1 << len(atoms)
    consistent = False
    for start in range(0, count, 8):
        p_mask = c_mask = 0
        for bit, world in enumerate(range(start, min(start + 8, count))):
            if all(holds(expr, world) for expr in clauses):
                p_mask |= 1 << bit
            if holds(target, world):
                c_mask |= 1 << bit
        certificate = export["certificates"][p_mask][c_mask]
        if certificate == "E":
            consistent = True
        elif certificate != "I":
            world = start + int(certificate)
            witness = {atom: bool(world & (1 << i)) for i, atom in enumerate(atoms)}
            return {"status": "counterexample", "counterexample": witness}
    return {"status": "valid" if consistent else "inconsistentPremises", "counterexample": None}


def check_inference(atom_ids, premises, conclusion, mode="live"):
    if mode not in ("live", "snapshot"):
        raise ValueError("Unknown inference engine.")
    expected = snapshot_verdict(atom_ids, premises, conclusion)
    if mode == "snapshot":
        return expected
    request = {"atoms": atom_ids, "premises": premises, "conclusion": conclusion}
    try:
        result = subprocess.run(["lake", "env", "lean", "--run", "scripts/check_inference.lean"],
                                input=json.dumps(request, ensure_ascii=True) + "\n", cwd=ROOT,
                                text=True, capture_output=True, timeout=120)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise RuntimeError("Live Lean is unavailable.") from exc
    if result.returncode:
        raise RuntimeError("Live Lean could not evaluate the reconstructed inference.")
    try:
        answer = json.loads(result.stdout)
    except ValueError as exc:
        raise InferenceMismatch("Lean returned invalid JSON.") from exc
    if answer != expected:
        raise InferenceMismatch("The Lean run and published finite model disagree.")
    return answer
