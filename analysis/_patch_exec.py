p = "java_exec.py"
lines = open(p, encoding="utf-8").read().split("\n")
a = next(i for i, l in enumerate(lines) if l.startswith("    def _statement(self, env, run):"))
b = next(i for i, l in enumerate(lines) if l.startswith("    def cond(self, env, run):"))
new = r'''    def _statement(self, env, run):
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
                self.guarded(env, True)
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
            count = 0
            while True:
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
                    self.expect("(")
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
            try:
                self.statement(env, run)
            except Exit as e:
                if not (e.kind == "break" and e.value == x):
                    raise
                self.jump_past()
            return
        self.simple(env, run)
        self.expect(";")

    def guarded(self, env, run):
        """Runs the next statement; an unlabelled break is swallowed (True is
        returned), an unlabelled continue swallowed (False), anything else
        propagates after the parser has been moved past the statement."""
        save = self.i
        try:
            self.statement(env, run)
        except Exit as e:
            if save < self.i:
                end = self.jump_past(save)
                self.i = end
            if e.kind == "break" and not e.value:
                return True
            if e.kind == "continue" and not e.value:
                return False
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
'''.split("\n")
lines[a:b] = new
open(p, "w", encoding="utf-8", newline="\n").write("\n".join(lines))
print("patched", a, b, len(new))
