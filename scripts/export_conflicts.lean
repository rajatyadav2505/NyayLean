import NyayLean.Conflicts

def main : IO Unit := IO.println (Lean.toJson NyayLean.Conflicts.results).compress
