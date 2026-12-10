import NyayLean.Conflicts

def main : IO Unit := IO.println (Lean.toJson NyayLean.Conflicts.pairExport).compress
