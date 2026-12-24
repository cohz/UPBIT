"""Statement execution for java_parser.Parser (mixin). A statement is either
executed or only skipped; skipping parses it without evaluating anything."""
from java_eval import Unsupported, TokenError, JavaThrow, UNK, MAX_LOOP, Exit


class Executor(object):

    def eof(self):
        return self.i >= len(self.t)

    def statement(self, env, run):
        start = self.i
        try:
            self._statement(env, run)
        except (Unsupported, TokenError) as e:
            self.errors.append((self.peek()[2], str(e)[:80]))
            self.i = start
            self.skip_statement()

    def _statement(self, env, run):
        kd, x, ln = self.peek()
        if x == "{":
            self.block(env, run)
            return
        if x == ";":
            self.take()
            return
        if x == "if":
            self.take()
            self.expect("(")
            c = self.cond(env, run)
            self.expect(")")
            if run and c is None:
                # Unknown condition: run the branch optimistically but keep going.
                self.guarded(env, True, True)
            else:
                self.statement(env, run and c is not False)
            if self.at("else"):
                self.take()
                if run and c is None:
                    self.statement(env, False)
                else:
                    self.statement(env, run and c is True)
            return
        if x == "while":
            self.take()
            self.expect("(")
            p = self.i
            count = 0
            while True:
                self.i = p
                c = self.cond(env, run)
                self.expect(")")
                if not (run and (c is True or (c is None and count == 0)) and count < MAX_LOOP):
                    self.statement(env, False)
                    return
                if self.guarded(env, True):
                    return
                count += 1
        if x == "do":
            self.take()
            p_body = self.i
            count = 0
            while True:
                self.i = p_body
                brk = self.guarded(env, run and count < MAX_LOOP)
                self.expect("while")
                self.expect("(")
                c = self.cond(env, run)
                self.expect(")")
                self.expect(";")
                count += 1
                if brk or not run or c is not True or count >= MAX_LOOP:
                    return
        if x == "for":
            self.take()
            self.expect("(")
            if not self.at(";"):
                self.simple(env, run)
            self.expect(";")
            p_cond = self.i
            if not self.at(";"):
                self.expr_list(None, False)
            self.expect(";")
            p_upd = self.i
            if not self.at(")"):
                self.expr_list(None, False)
            self.expect(")")
            count = 0
            while True:
                self.i = p_cond
                c = True if self.at(";") else self.cond(env, run)
                self.expect(";")
                go = run and (c is True or (c is None and count == 0)) and count < MAX_LOOP
                self.i = p_upd
                if not self.at(")"):
                    self.expr_list(None, False)
                self.expect(")")
                if not go:
                    self.statement(env, False)
                    return
                if self.guarded(env, True):
                    return
                self.i = p_upd
                if not self.at(")"):
                    self.expr_list(env, True)
                self.expect(")")
                count += 1
        if x == "try":
            self.take()
            if self.at("("):
                self.skip_parens()
            raised = pending = None
            try:
                self.statement(env, run)
            except JavaThrow as e:
                raised = e
            except Exit as e:
                pending = e
            while self.at("catch") or self.at("finally"):
                if self.at("finally"):
                    self.take()
                    self.guarded(env, run)
                    raised = None
                else:
                    self.take()
                    self.skip_parens()
                    if raised is not None and run:
                        raised = None
                        self.guarded(env, True)
                    else:
                        self.statement(env, False)
            if pending is not None:
                raise pending
            return
        if x == "switch":
            self.take()
            self.skip_parens()
            self.skip_statement()
            return
        if x == "synchronized":
            self.take()
            self.skip_parens()
            self.statement(env, run)
            return
        if x in ("return", "throw"):
            self.take()
            v = None
            if not self.at(";"):
                if run:
                    v = self.eval(self.expr(), env)
                else:
                    self.expr()
            self.expect(";")
            if run:
                raise Exit(x, v)
            return
        if x in ("break", "continue"):
            self.take()
            label = None
            if self.kind() == "id":
                label = self.take()[1]
            self.expect(";")
            if run:
                raise Exit(x, label)
            return
        if x == "goto":
            self.take()
            if self.kind() == "id":
                self.take()
            return
        if x == "assert":
            self.take()
            self.expr_list(None, False)
            self.expect(";")
            return
        if x in ("class", "interface", "enum"):
            raise Unsupported("local type declaration")
        if kd == "id" and self.at(":", 1):
            self.take(2)
            save = self.i
            try:
                self.statement(env, run)
            except Exit as e:
                if not (e.kind == "break" and e.value == x):
                    raise
                self.jump_past(save)
            return
        self.simple(env, run)
        self.expect(";")

    def guarded(self, env, run, swallow=False):
        """Runs the next statement; an unlabelled break is swallowed (True is
        returned) and an unlabelled continue swallowed (False); anything else
        propagates after the parser has been moved past the statement. With
        swallow, Java exceptions are swallowed too (optimistic branches)."""
        save = self.i
        try:
            self.statement(env, run)
        except Exit as e:
            if save < self.i:
                self.jump_past(save)
            if swallow:
                return False          # unknown condition: assume it did not leave
            if e.kind == "break" and not e.value:
                return True
            if e.kind == "continue" and not e.value:
                return False
            raise
        except JavaThrow:
            if save < self.i:
                self.jump_past(save)
            if not swallow:
                raise
        return False

    def jump_past(self, save=None):
        """Index just past the block that starts at the given token (default: just before self.i)."""
        i = self.i - 1 if save is None else save
        depth = 0
        n = len(self.t)
        while i < n:
            kd, x, _ = self.t[i]
            if kd == "op":
                if x == "{":
                    depth += 1
                elif x == "}":
                    depth -= 1
                    if depth == 0:
                        self.i = i + 1
                        return self.i
            i += 1
        raise Unsupported("eof")

    def cond(self, env, run):
        node = self.expr()
        if run:
            from java_eval import is_true
            return is_true(self.eval(node, env))
        return None

    def expr_list(self, env, run):
        while True:
            node = self.expr()
            if run:
                self.eval(node, env)
            if self.at(","):
                self.take()
                continue
            return

    def simple(self, env, run):
        """A declaration or a comma separated list of expressions."""
        p = self.i
        start = p
        if self.at("final"):
            self.take()
        ty = self.try_type("decl")
        if ty is not None and self.kind() == "id" and self.peek()[1] not in KEYWORDS and self.peek(1)[1] in ("=", ";", ",", "["):
            while True:
                name = self.take()[1]
                dims = ty[1]
                while self.at("[") and self.at("]", 1):
                    self.take(2)
                    dims += 1
                if self.at("="):
                    self.take()
                    node = self.array_init(ty[0] + "[]" * (dims - 1), dims) if self.at("{") else self.expr()
                    v = self.eval(node, env) if run else None
                    if run:
                        env[name] = v
                        self.defs[name] = self.t[start][2]
                elif run:
                    env[name] = UNK
                if self.at(","):
                    self.take()
                    continue
                return
        self.i = p
        self.expr_list(env, run)

    def block(self, env, run):
        self.expect("{")
        while not self.at("}"):
            if self.eof():
                raise Unsupported("unterminated block")
            self.statement(env, run)
        self.take()

    # ---- skipping
    def skip_parens(self):
        self.skip_group("(", 1)

    def skip_braces(self):
        self.skip_group("{", 1)

    def skip_group(self, opener, depth):
        self.expect(opener)
        while depth:
            kd, x, _ = self.take()
            if kd == "eof":
                raise Unsupported("eof")
            if kd != "op":
                continue
            if x in "([{":
                depth += 1
            elif x in ")]}":
                depth -= 1

    def skip_statement(self):
        kd, x, ln = self.peek()
        if x == ";":
            self.take()
            return
        if x == "{":
            self.skip_braces()
            return
        if kd == "id" and self.at(":", 1):
            self.take(2)
            self.skip_statement()
            return
        if x in ("if", "while", "for", "switch", "synchronized", "catch"):
            self.take()
            self.skip_parens()
            self.skip_statement()
            if x == "if" and self.at("else"):
                self.take()
                self.skip_statement()
            return
        if x == "do":
            self.take()
            self.skip_statement()
            self.expect("while")
            self.skip_parens()
            self.expect(";")
            return
        if x == "try":
            self.take()
            if self.at("("):
                self.skip_parens()
            self.skip_statement()
            while self.at("catch") or self.at("finally"):
                if self.at("finally"):
                    self.take()
                else:
                    self.take()
                    self.skip_parens()
                self.skip_statement()
            return
        if x in ("return", "throw", "assert"):
            self.take()
            if not self.at(";"):
                self.expr_list(None, False)
            self.expect(";")
            return
        if x in ("break", "continue", "goto"):
            self.take()
            if self.kind() == "id":
                self.take()
            if self.at(";"):
                self.take()
            return
        if x == "else":
            self.take()
            self.skip_statement()
            return
        depth = 0
        while True:
            kd, x, ln = self.peek()
            if kd == "eof":
                raise Unsupported("eof")
            if kd == "op" and x == "{":
                if depth == 0:
                    self.skip_braces()
                    if self.at(";"):
                        self.take()
                        return
                    continue
                depth += 1
                self.take()
                continue
            if kd == "op" and x in "([":
                depth += 1
            elif kd == "op" and x in ")]}":
                depth -= 1
            elif kd == "op" and x == ";" and depth == 0:
                self.take()
                return
            self.take()


from java_parser import Parser, KEYWORDS
from java_evaluator import Evaluator


class Java(Parser, Evaluator, Executor):
    """Complete interpreter: token helpers, expressions, evaluation, statements."""
    pass
