"""Expression parser and evaluator for the decompiled Java (see java_eval)."""
import java_eval as E
from java_eval import (UNK, Bounded, Num, Arr, SB, BITS, INTS, FLOATS, Arr as _Arr, wrap, as_int, arith, bitop,
                       shift, cmp, cast, jstr, is_true, to_int, to_long, to_float, CONST_CALLS, DEVICE,
                       CONST_FIELDS, boxed_static, math_static, textutils, string_method, java_format,
                       Unsupported, JavaThrow, TokenError)

KEYWORDS = {"if", "else", "while", "for", "do", "try", "catch", "finally", "switch", "case", "default",
            "return", "throw", "break", "continue", "goto", "new", "this", "super", "instanceof",
            "assert", "synchronized", "class", "interface", "enum", "extends", "implements", "package",
            "import", "static", "final", "void", "null", "true", "false", "var", "throws"}
UNARY_START_OPS = {"(", "!", "~"}
ASSIGN_OPS = {"=", "+=", "-=", "*=", "/=", "%=", "&=", "|=", "^=", "<<=", ">>=", ">>>="}
LEVELS = [("||",), ("&&",), ("|",), ("^",), ("&",), ("==", "!="), ("<", ">", "<=", ">="), ("<<", ">>", ">>>"),
          ("+", "-"), ("*", "/", "%")]
BOXED = E.BOXED


class Parser(object):
    """Parses and evaluates token triples (kind, value, line).

    hooks: method name -> list of parameter type names of a string decryptor
           (without its trailing Object[]); every call with that name and
           arity is recorded in self.calls as (name, line, [values]).
    statics: static fields of the class, readable from every method.
    """

    def __init__(self, toks, statics=None, resolver=None, hooks=None):
        self.t = list(toks)
        self.i = 0
        self.statics = statics if statics is not None else {}
        self.resolver = resolver
        self.hooks = hooks if hooks is not None else {}
        self.calls = []
        self.failed = []
        self.errors = []
        self.defs = {}

    # ---- token helpers
    def peek(self, k=0):
        j = self.i + k
        return self.t[j] if j < len(self.t) else ("eof", "", -1)

    def at(self, text, k=0):
        tok = self.peek(k)
        return tok[1] == text and tok[0] in ("id", "op")

    def kind(self, k=0):
        return self.peek(k)[0]

    def take(self, n=1):
        tok = self.peek()
        self.i += n
        return tok

    def expect(self, text):
        if not self.at(text):
            raise Unsupported("expected %r got %r" % (text, self.peek()[:2]))
        return self.take()

    def eof(self):
        return self.i >= len(self.t)

    # ---- types
    def type_name(self):
        if self.kind() != "id" or self.peek()[1] in KEYWORDS:
            return None
        name = self.take()[1]
        while self.at(".") and self.kind(1) == "id" and self.peek(1)[1] not in KEYWORDS:
            self.take()
            name += "." + self.take()[1]
        return name

    def skip_generic(self):
        depth = 1
        self.take()
        while depth > 0:
            kd, x, _ = self.take()
            if kd == "eof" or x in (";", "{", "}", "&&", "||", "?", ":") or x in ASSIGN_OPS or x in ("==", "<=", ">="):
                raise Unsupported("bad generic")
            if x == "<":
                depth += 1
            elif x == "<<":
                depth += 2
            elif x == ">":
                depth -= 1
            elif x == ">>":
                depth -= 2
            elif x == ">>>":
                depth -= 3

    def try_type(self, ctx):
        """(name, dims) if a type starts here, else None (position restored)."""
        p = self.i
        name = self.type_name()
        if name is None:
            return None
        if self.at("<"):
            try:
                self.skip_generic()
            except Unsupported:
                self.i = p
                return None
            if ctx == "cast":
                ok = self.at(")")
            else:
                ok = (self.kind() == "id" and self.peek()[1] not in KEYWORDS) or (self.at("[") and self.at("]", 1))
            if not ok:
                self.i = p
                return None
        dims = 0
        while self.at("[") and self.at("]", 1):
            self.take(2)
            dims += 1
        return (name, dims)

    # ---- expressions (AST nodes are tuples)
    def expr(self):
        left = self.ternary()
        if self.kind() == "op" and self.peek()[1] in ASSIGN_OPS:
            op = self.take()[1]
            return ("assign", op, left, self.expr())
        return left

    def ternary(self):
        c = self.binary(0)
        if self.at("?"):
            self.take()
            a = self.expr()
            self.expect(":")
            return ("tern", c, a, self.ternary())
        return c

    def binary(self, level):
        if level >= len(LEVELS):
            return self.unary()
        ops = LEVELS[level]
        e = self.binary(level + 1)
        while self.kind() == "op" and self.peek()[1] in ops:
            op = self.take()[1]
            e = ("bin", op, e, self.binary(level + 1))
        if level == 6:
            while self.at("instanceof"):
                self.take()
                self.try_type("cast")
                e = ("tern", e, ("lit", True), ("lit", False))
        return e

    def unary(self):
        kd, x, _ = self.peek()
        if kd == "op" and x in ("+", "-", "~", "!", "++", "--"):
            self.take()
            return ("un", x, self.unary())
        if x == "(":
            save = self.i
            self.take()
            ty = self.try_type("cast")
            if ty is not None and self.at(")") and self._starts_unary(ty[0]):
                self.take()
                return ("cast", ty[0], self.unary())
            self.i = save
        return self.postfix()

    def _starts_unary(self, cast_type=None):
        kd, x, _ = self.peek(1)
        if kd in ("num", "str"):
            return True
        if kd == "id":
            return x not in KEYWORDS
        if kd == "op" and x in UNARY_START_OPS:
            return True
        # a sign only follows a cast to a primitive type: (int) -1
        return kd == "op" and x in ("+", "-") and cast_type in BITS

    def postfix(self):
        e = self.primary()
        while True:
            if self.at("."):
                self.take()
                kd, x, ln = self.take()
                if kd != "id":
                    raise Unsupported("bad member access")
                if self.at("<"):
                    save = self.i
                    try:
                        self.skip_generic()
                    except Unsupported:
                        self.i = save
                    if not self.at("("):
                        self.i = save
                if self.at("("):
                    if x in ("class", "this", "super"):
                        raise Unsupported("member call on " + x)
                    e = ("mcall", e, x, self.args(), ln)
                elif x in ("class", "this", "super"):
                    e = ("lit", UNK)
                else:
                    e = ("field", e, x)
            elif self.at("["):
                self.take()
                idx = self.expr()
                self.expect("]")
                e = ("index", e, idx)
            elif self.at("++") or self.at("--"):
                self.take()
                e = ("post", e)
            else:
                return e

    def args(self):
        self.expect("(")
        out = []
        if self.at(")"):
            self.take()
            return out
        while True:
            out.append(self.expr())
            if self.at(","):
                self.take()
                continue
            self.expect(")")
            return out

    def new_expr(self):
        self.expect("new")
        ty = self.type_name()
        if ty is None:
            raise Unsupported("bad new")
        dims = []
        while self.at("["):
            self.take()
            if self.at("]"):
                self.take()
                dims.append(None)
            else:
                dims.append(self.expr())
                self.expect("]")
        if self.at("{"):
            if dims and dims[-1] is not None:
                raise Unsupported("array creation with both size and initializer")
            return self.array_init(ty + "[]" * len(dims), len(dims) + 1)
        if dims:
            return ("newarr", ty, dims)
        node = ("new", ty, self.args())
        if self.at("{"):
            raise Unsupported("anonymous class")
        return node

    def array_init(self, ty, depth):
        """Array initializer; returns an ('arrlit', type, elements) node."""
        self.expect("{")
        elems = []
        while not self.at("}"):
            if self.at("{"):
                if depth <= 1:
                    raise Unsupported("nested initializer")
                elems.append(self.array_init(ty[:-2], depth - 1))
            else:
                elems.append(self.expr())
            if self.at(","):
                self.take()
        self.expect("}")
        return ("arrlit", ty, elems)

    def primary(self):
        kd, x, ln = self.peek()
        if kd == "num":
            self.take()
            return ("lit", x)
        if kd == "str":
            self.take()
            return ("lit", x)
        if x == "true":
            self.take()
            return ("lit", True)
        if x == "false":
            self.take()
            return ("lit", False)
        if x == "null":
            self.take()
            return ("lit", None)
        if x == "new":
            return self.new_expr()
        if x in ("this", "super"):
            self.take()
            if self.at("("):
                raise Unsupported("explicit constructor call")
            if self.at(".") and self.kind(1) == "id" and self.peek(1)[1] not in KEYWORDS:
                self.take(2)
                name = self.peek()[1]
                if self.at("("):
                    return ("mcall", ("base", x), name, self.args(), ln)
                return ("field", ("base", x), name)
            return ("base", x)
        if x == "(":
            self.take()
            e = self.expr()
            self.expect(")")
            return e
        if kd != "id" or x in KEYWORDS:
            raise Unsupported("unexpected %r" % ((kd, x),))
        if self.at("->", 1) or self.at("::", 1):
            raise Unsupported("lambda / method reference")
        segs = [self.take()[1]]
        while self.at(".") and self.kind(1) == "id" and self.peek(1)[1] not in KEYWORDS:
            self.take()
            segs.append(self.take()[1])
        if self.at("<"):
            save = self.i
            try:
                self.skip_generic()
            except Unsupported:
                self.i = save
            if not self.at("("):
                self.i = save
        if self.at("("):
            return ("ncall", segs, self.args(), ln)
        if len(segs) > 1:
            return ("nfield", segs)
        return ("var", x)
