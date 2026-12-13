import pathlib, sys
p = pathlib.Path(sys.argv[1])
q = chr(34)
old = ("version = " + q + sys.argv[2] + q).encode()
new = ("version = " + q + sys.argv[3] + q).encode()
b = p.read_bytes()
assert old in b, "pattern not found: %r" % old
p.write_bytes(b.replace(old, new, 1))
print("mutated", p, sys.argv[2], "->", sys.argv[3])
