import ast, difflib, sys
old_p = sys.argv[1]
new_p = sys.argv[2]

def seg(src, name):
    tree = ast.parse(src)
    lines = src.split("\n")
    for n in tree.body:
        if isinstance(n, ast.FunctionDef) and n.name == name:
            return "\n".join(lines[n.lineno - 1:n.end_lineno])
    return None

old = open(old_p, encoding="utf-8").read()
new = open(new_p, encoding="utf-8").read()
for name in ("test_approved_datasets_allow_empty", "test_below_gate_terminal_routes_are_legal"):
    o = seg(old, name); n = seg(new, name)
    print("=== %s ===" % name)
    if o is None or n is None:
        print("   MISSING in one tree")
        continue
    if o == n:
        print("   RAW TEXT IDENTICAL")
    else:
        for l in difflib.unified_diff(o.split("\n"), n.split("\n"), lineterm="", n=0):
            if l.startswith("---") or l.startswith("+++"):
                continue
            print("   " + l)