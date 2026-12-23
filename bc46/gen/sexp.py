"""Minimal KiCad s-expression reader/writer (no third-party dependency).

Atoms: Sym for bare symbols, str for quoted strings, int/float for numbers.
"""
import re


class Sym(str):
    pass


_TOK = re.compile(r'\(|\)|"(?:[^"\\]|\\.)*"|[^\s()"]+')


def loads(text):
    stack = [[]]
    for m in _TOK.finditer(text):
        t = m.group(0)
        if t == "(":
            stack.append([])
        elif t == ")":
            done = stack.pop()
            stack[-1].append(done)
        elif t[0] == '"':
            stack[-1].append(t[1:-1].replace('\\"', '"').replace("\\\\", "\\"))
        else:
            try:
                stack[-1].append(int(t))
            except ValueError:
                try:
                    stack[-1].append(float(t))
                except ValueError:
                    stack[-1].append(Sym(t))
    return stack[0][0]


def _atom(a):
    if isinstance(a, Sym):
        return str(a)
    if isinstance(a, str):
        return '"' + a.replace("\\", "\\\\").replace('"', '\\"') + '"'
    if isinstance(a, bool):
        return "yes" if a else "no"
    if isinstance(a, float):
        s = ("%.6f" % a).rstrip("0").rstrip(".")
        return "0" if s in ("-0", "") else s
    return str(a)


def dumps(node, indent=0):
    if not isinstance(node, list):
        return _atom(node)
    flat = all(not isinstance(x, list) for x in node)
    if flat or len(dumps_flat(node)) < 100:
        return dumps_flat(node)
    pad = "  " * (indent + 1)
    head = [ _atom(x) for x in node if not isinstance(x, list)]
    out = "(" + " ".join(head)
    for x in node:
        if isinstance(x, list):
            out += "\n" + pad + dumps(x, indent + 1)
    return out + "\n" + "  " * indent + ")"


def dumps_flat(node):
    if not isinstance(node, list):
        return _atom(node)
    return "(" + " ".join(dumps_flat(x) for x in node) + ")"


def find(node, head):
    return [x for x in node if isinstance(x, list) and x and x[0] == head]


def first(node, head):
    r = find(node, head)
    return r[0] if r else None
