"""
JavaScript Parser
Recursive-descent parser that converts a token stream into an AST.
Operator precedence (low → high):
  1  sequence        ,
  2  assignment      = += -= *= /= %= **= &&= ||= ??=
  3  ternary         ?:
  4  nullish         ??
  5  logical-or      ||
  6  logical-and     &&
  7  bitwise-or      |
  8  bitwise-xor     ^
  9  bitwise-and     &
  10 equality        == != === !==
  11 relational      < > <= >= instanceof in
  12 shift           << >> >>>
  13 additive        + -
  14 multiplicative  * / %
  15 exponent        **
  16 unary           ! ~ + - typeof void delete
  17 update          ++ -- (postfix)
  18 call/member     () [] .
  19 primary         literals, identifiers, (expr)
"""

from lexer import Lexer, Token, TT
import ast_nodes as N
from typing import Optional


class ParseError(Exception):
    pass


class Parser:
    def __init__(self, tokens: list[Token]):
        self.tokens = tokens
        self.pos = 0

    # ─────────────────── token helpers ───────────────────────────────────────

    def _cur(self) -> Token:
        return self.tokens[self.pos]

    def _peek(self, offset=1) -> Token:
        p = self.pos + offset
        return self.tokens[p] if p < len(self.tokens) else self.tokens[-1]

    def _advance(self) -> Token:
        t = self.tokens[self.pos]
        if t.type != TT.EOF:
            self.pos += 1
        return t

    def _expect(self, tt: TT) -> Token:
        t = self._cur()
        if t.type != tt:
            raise ParseError(
                f"Line {t.line}: Expected {tt.name}, got {t.type.name!r} ({t.value!r})"
            )
        return self._advance()

    def _match(self, *types: TT) -> bool:
        return self._cur().type in types

    def _eat(self, *types: TT) -> Optional[Token]:
        if self._match(*types):
            return self._advance()
        return None

    def _eat_semicolon(self):
        """Consume optional semicolon / ASI."""
        self._eat(TT.SEMICOLON)

    # ─────────────────── top level ────────────────────────────────────────────

    def parse(self) -> N.Program:
        body = []
        while not self._match(TT.EOF):
            body.append(self._parse_statement())
        return N.Program(body)

    # ─────────────────── statements ───────────────────────────────────────────

    def _parse_statement(self):
        t = self._cur()

        if t.type == TT.SEMICOLON:
            self._advance()
            return N.EmptyStatement()
        if t.type == TT.LBRACE:
            return self._parse_block()
        if t.type in (TT.LET, TT.CONST, TT.VAR):
            return self._parse_var_decl()
        if t.type == TT.FUNCTION:
            return self._parse_function_decl()
        if t.type == TT.CLASS:
            return self._parse_class_decl()
        if t.type == TT.RETURN:
            return self._parse_return()
        if t.type == TT.IF:
            return self._parse_if()
        if t.type == TT.FOR:
            return self._parse_for()
        if t.type == TT.WHILE:
            return self._parse_while()
        if t.type == TT.DO:
            return self._parse_do_while()
        if t.type == TT.SWITCH:
            return self._parse_switch()
        if t.type == TT.BREAK:
            self._advance()
            self._eat_semicolon()
            return N.BreakStatement()
        if t.type == TT.CONTINUE:
            self._advance()
            self._eat_semicolon()
            return N.ContinueStatement()
        if t.type == TT.THROW:
            return self._parse_throw()
        if t.type == TT.TRY:
            return self._parse_try()

        # expression statement
        expr = self._parse_expression()
        self._eat_semicolon()
        return N.ExpressionStatement(expr)

    def _parse_block(self) -> N.BlockStatement:
        self._expect(TT.LBRACE)
        body = []
        while not self._match(TT.RBRACE) and not self._match(TT.EOF):
            body.append(self._parse_statement())
        self._expect(TT.RBRACE)
        return N.BlockStatement(body)

    def _parse_var_decl(self) -> N.VariableDeclaration:
        kind = self._advance().value  # let | const | var
        decls = [self._parse_declarator()]
        while self._eat(TT.COMMA):
            decls.append(self._parse_declarator())
        self._eat_semicolon()
        return N.VariableDeclaration(kind, decls)

    def _parse_declarator(self) -> N.VariableDeclarator:
        id_ = self._parse_binding_pattern()
        init = None
        if self._eat(TT.ASSIGN):
            init = self._parse_assignment_expr()
        return N.VariableDeclarator(id_, init)

    def _parse_binding_pattern(self):
        if self._match(TT.LBRACKET):
            return self._parse_array_pattern()
        if self._match(TT.LBRACE):
            return self._parse_object_pattern()
        return N.Identifier(self._expect(TT.IDENT).value)

    def _parse_array_pattern(self) -> N.ArrayPattern:
        self._expect(TT.LBRACKET)
        elements = []
        while not self._match(TT.RBRACKET) and not self._match(TT.EOF):
            if self._match(TT.COMMA):
                elements.append(None)
            elif self._eat(TT.ELLIPSIS):
                elements.append(N.RestElement(self._parse_binding_pattern()))
            else:
                el = self._parse_binding_pattern()
                if self._eat(TT.ASSIGN):
                    el = N.AssignmentPattern(el, self._parse_assignment_expr())
                elements.append(el)
            if not self._match(TT.RBRACKET):
                self._eat(TT.COMMA)
        self._expect(TT.RBRACKET)
        return N.ArrayPattern(elements)

    def _parse_object_pattern(self) -> N.ObjectPattern:
        self._expect(TT.LBRACE)
        props = []
        while not self._match(TT.RBRACE) and not self._match(TT.EOF):
            if self._eat(TT.ELLIPSIS):
                props.append(N.RestElement(self._parse_binding_pattern()))
            else:
                key = self._parse_prop_key()
                if self._eat(TT.COLON):
                    val = self._parse_binding_pattern()
                    if self._eat(TT.ASSIGN):
                        val = N.AssignmentPattern(val, self._parse_assignment_expr())
                    props.append(N.Property(key, val))
                else:
                    name = key.name if isinstance(key, N.Identifier) else None
                    val = N.Identifier(name) if name else key
                    if self._eat(TT.ASSIGN):
                        val = N.AssignmentPattern(val, self._parse_assignment_expr())
                    props.append(N.Property(key, val, shorthand=True))
            if not self._match(TT.RBRACE):
                self._eat(TT.COMMA)
        self._expect(TT.RBRACE)
        return N.ObjectPattern(props)

    def _parse_function_decl(self) -> N.FunctionDeclaration:
        self._expect(TT.FUNCTION)
        name = self._expect(TT.IDENT).value
        params = self._parse_params()
        body = self._parse_block()
        return N.FunctionDeclaration(name, params, body)

    def _parse_class_decl(self) -> N.ClassDeclaration:
        self._expect(TT.CLASS)
        name = self._expect(TT.IDENT).value
        superclass = None
        if self._eat(TT.EXTENDS):
            superclass = self._parse_left_hand_side()
        self._expect(TT.LBRACE)
        methods = []
        while not self._match(TT.RBRACE) and not self._match(TT.EOF):
            self._eat(TT.SEMICOLON)
            if self._match(TT.RBRACE):
                break
            is_static = bool(self._eat(TT.IDENT) if self._cur().value == 'static' else None)
            # re-check after possible static consumption
            # simple parsing: key + params + block
            kind = 'method'
            if self._cur().value in ('get', 'set') and self._peek().type != TT.LPAREN:
                kind = self._advance().value
            key = self._parse_prop_key()
            if key == N.Identifier('constructor'):
                kind = 'constructor'
            params = self._parse_params()
            body = self._parse_block()
            fn = N.FunctionExpression(None, params, body)
            methods.append(N.MethodDefinition(key, fn, kind, is_static))
        self._expect(TT.RBRACE)
        return N.ClassDeclaration(name, superclass, methods)

    def _parse_return(self) -> N.ReturnStatement:
        self._expect(TT.RETURN)
        arg = None
        if not self._match(TT.SEMICOLON) and not self._match(TT.RBRACE) and not self._match(TT.EOF):
            arg = self._parse_expression()
        self._eat_semicolon()
        return N.ReturnStatement(arg)

    def _parse_if(self) -> N.IfStatement:
        self._expect(TT.IF)
        self._expect(TT.LPAREN)
        test = self._parse_expression()
        self._expect(TT.RPAREN)
        consequent = self._parse_statement()
        alternate = None
        if self._eat(TT.ELSE):
            alternate = self._parse_statement()
        return N.IfStatement(test, consequent, alternate)

    def _parse_for(self):
        self._expect(TT.FOR)
        self._expect(TT.LPAREN)

        # for..of / for..in detection
        # peek: (let/const/var IDENT of/in)
        if self._match(TT.LET, TT.CONST, TT.VAR):
            kind = self._advance().value
            left_id = self._parse_binding_pattern()
            if self._match(TT.OF) or self._match(TT.IN):
                is_of = self._match(TT.OF)
                self._advance()  # consume 'of' or 'in'
                right = self._parse_assignment_expr()
                self._expect(TT.RPAREN)
                body = self._parse_statement()
                left = N.VariableDeclaration(kind, [N.VariableDeclarator(left_id, None)])
                return N.ForInStatement(left, right, body, of=is_of)
            # regular for – reconstruct
            init_decl = None
            if self._eat(TT.ASSIGN):
                init_val = self._parse_assignment_expr()
                decl = N.VariableDeclarator(left_id, init_val)
            else:
                decl = N.VariableDeclarator(left_id, None)
            more = [decl]
            while self._eat(TT.COMMA):
                more.append(self._parse_declarator())
            init = N.VariableDeclaration(kind, more)
            self._expect(TT.SEMICOLON)
        else:
            if self._match(TT.SEMICOLON):
                init = None
                self._advance()
            else:
                init = N.ExpressionStatement(self._parse_expression())
                self._expect(TT.SEMICOLON)

        test = None
        if not self._match(TT.SEMICOLON):
            test = self._parse_expression()
        self._expect(TT.SEMICOLON)

        update = None
        if not self._match(TT.RPAREN):
            update = self._parse_expression()
        self._expect(TT.RPAREN)
        body = self._parse_statement()
        return N.ForStatement(init, test, update, body)

    def _parse_while(self) -> N.WhileStatement:
        self._expect(TT.WHILE)
        self._expect(TT.LPAREN)
        test = self._parse_expression()
        self._expect(TT.RPAREN)
        body = self._parse_statement()
        return N.WhileStatement(test, body)

    def _parse_do_while(self) -> N.DoWhileStatement:
        self._expect(TT.DO)
        body = self._parse_statement()
        self._expect(TT.WHILE)
        self._expect(TT.LPAREN)
        test = self._parse_expression()
        self._expect(TT.RPAREN)
        self._eat_semicolon()
        return N.DoWhileStatement(body, test)

    def _parse_switch(self) -> N.SwitchStatement:
        self._expect(TT.SWITCH)
        self._expect(TT.LPAREN)
        discriminant = self._parse_expression()
        self._expect(TT.RPAREN)
        self._expect(TT.LBRACE)
        cases = []
        while not self._match(TT.RBRACE) and not self._match(TT.EOF):
            if self._eat(TT.CASE):
                test = self._parse_expression()
                self._expect(TT.COLON)
            elif self._eat(TT.DEFAULT):
                test = None
                self._expect(TT.COLON)
            else:
                break
            consequent = []
            while not self._match(TT.CASE) and not self._match(TT.DEFAULT) \
                  and not self._match(TT.RBRACE) and not self._match(TT.EOF):
                consequent.append(self._parse_statement())
            cases.append(N.SwitchCase(test, consequent))
        self._expect(TT.RBRACE)
        return N.SwitchStatement(discriminant, cases)

    def _parse_throw(self) -> N.ThrowStatement:
        self._expect(TT.THROW)
        arg = self._parse_expression()
        self._eat_semicolon()
        return N.ThrowStatement(arg)

    def _parse_try(self) -> N.TryStatement:
        self._expect(TT.TRY)
        block = self._parse_block()
        handler = None
        finalizer = None
        if self._eat(TT.CATCH):
            param = None
            if self._eat(TT.LPAREN):
                param = self._parse_binding_pattern()
                self._expect(TT.RPAREN)
            body = self._parse_block()
            handler = N.CatchClause(param, body)
        if self._eat(TT.FINALLY):
            finalizer = self._parse_block()
        return N.TryStatement(block, handler, finalizer)

    # ─────────────────── expressions ──────────────────────────────────────────

    def _parse_expression(self):
        expr = self._parse_assignment_expr()
        if self._match(TT.COMMA):
            exprs = [expr]
            while self._eat(TT.COMMA):
                exprs.append(self._parse_assignment_expr())
            return N.SequenceExpression(exprs)
        return expr

    def _parse_assignment_expr(self):
        # Arrow functions: (params) => body  or  param => body
        arrow = self._try_arrow()
        if arrow:
            return arrow

        left = self._parse_conditional()

        assign_ops = {
            TT.ASSIGN: '=', TT.PLUS_ASSIGN: '+=', TT.MINUS_ASSIGN: '-=',
            TT.STAR_ASSIGN: '*=', TT.SLASH_ASSIGN: '/=', TT.MOD_ASSIGN: '%=',
            TT.STARSTAR_ASSIGN: '**=', TT.AND_ASSIGN: '&&=',
            TT.OR_ASSIGN: '||=', TT.NULLCOAL_ASSIGN: '??=',
        }
        if self._cur().type in assign_ops:
            op = assign_ops[self._advance().type]
            right = self._parse_assignment_expr()
            return N.AssignmentExpression(op, left, right)
        return left

    def _try_arrow(self):
        """Try to parse an arrow function; backtrack if not one."""
        saved_pos = self.pos

        # async not supported in this pass
        # single ident => expr
        if self._match(TT.IDENT):
            name_tok = self._advance()
            if self._eat(TT.ARROW):
                param = N.Identifier(name_tok.value)
                body = self._parse_arrow_body()
                return N.FunctionExpression(None, [param], body, is_arrow=True)
            self.pos = saved_pos
            return None

        # (params) =>
        if self._match(TT.LPAREN):
            try:
                params = self._parse_params()
                if self._eat(TT.ARROW):
                    body = self._parse_arrow_body()
                    return N.FunctionExpression(None, params, body, is_arrow=True)
            except Exception:
                pass
            self.pos = saved_pos
        return None

    def _parse_arrow_body(self):
        if self._match(TT.LBRACE):
            return self._parse_block()
        # expression body → wrap in implicit return
        expr = self._parse_assignment_expr()
        return N.BlockStatement([N.ReturnStatement(expr)])

    def _parse_conditional(self):
        expr = self._parse_nullish()
        if self._eat(TT.QUESTION):
            consequent = self._parse_assignment_expr()
            self._expect(TT.COLON)
            alternate = self._parse_assignment_expr()
            return N.ConditionalExpression(expr, consequent, alternate)
        return expr

    def _parse_nullish(self):
        left = self._parse_logical_or()
        while self._match(TT.NULLCOAL):
            op = self._advance().value
            right = self._parse_logical_or()
            left = N.LogicalExpression(op, left, right)
        return left

    def _parse_logical_or(self):
        left = self._parse_logical_and()
        while self._match(TT.OR):
            op = self._advance().value
            right = self._parse_logical_and()
            left = N.LogicalExpression(op, left, right)
        return left

    def _parse_logical_and(self):
        left = self._parse_bitor()
        while self._match(TT.AND):
            op = self._advance().value
            right = self._parse_bitor()
            left = N.LogicalExpression(op, left, right)
        return left

    def _parse_bitor(self):
        left = self._parse_bitxor()
        while self._match(TT.BITOR):
            self._advance()
            right = self._parse_bitxor()
            left = N.BinaryExpression('|', left, right)
        return left

    def _parse_bitxor(self):
        left = self._parse_bitand()
        while self._match(TT.BITXOR):
            self._advance()
            right = self._parse_bitand()
            left = N.BinaryExpression('^', left, right)
        return left

    def _parse_bitand(self):
        left = self._parse_equality()
        while self._match(TT.BITAND):
            self._advance()
            right = self._parse_equality()
            left = N.BinaryExpression('&', left, right)
        return left

    def _parse_equality(self):
        left = self._parse_relational()
        while self._match(TT.EQ, TT.NEQ, TT.EQ2, TT.NEQ2):
            op = self._advance().value
            right = self._parse_relational()
            left = N.BinaryExpression(op, left, right)
        return left

    def _parse_relational(self):
        left = self._parse_shift()
        while self._match(TT.LT, TT.LTE, TT.GT, TT.GTE, TT.INSTANCEOF, TT.IN):
            op = self._advance().value
            right = self._parse_shift()
            left = N.BinaryExpression(op, left, right)
        return left

    def _parse_shift(self):
        left = self._parse_additive()
        while self._match(TT.LSHIFT, TT.RSHIFT, TT.URSHIFT):
            op = self._advance().value
            right = self._parse_additive()
            left = N.BinaryExpression(op, left, right)
        return left

    def _parse_additive(self):
        left = self._parse_multiplicative()
        while self._match(TT.PLUS, TT.MINUS):
            op = self._advance().value
            right = self._parse_multiplicative()
            left = N.BinaryExpression(op, left, right)
        return left

    def _parse_multiplicative(self):
        left = self._parse_exponent()
        while self._match(TT.STAR, TT.SLASH, TT.MOD):
            op = self._advance().value
            right = self._parse_exponent()
            left = N.BinaryExpression(op, left, right)
        return left

    def _parse_exponent(self):
        left = self._parse_unary()
        if self._match(TT.STARSTAR):
            self._advance()
            right = self._parse_exponent()  # right-associative
            return N.BinaryExpression('**', left, right)
        return left

    def _parse_unary(self):
        if self._match(TT.NOT):
            self._advance()
            return N.UnaryExpression('!', self._parse_unary())
        if self._match(TT.BITNOT):
            self._advance()
            return N.UnaryExpression('~', self._parse_unary())
        if self._match(TT.TYPEOF):
            self._advance()
            return N.UnaryExpression('typeof', self._parse_unary())
        if self._match(TT.VOID):
            self._advance()
            return N.UnaryExpression('void', self._parse_unary())
        if self._match(TT.DELETE):
            self._advance()
            return N.UnaryExpression('delete', self._parse_unary())
        if self._match(TT.MINUS):
            self._advance()
            return N.UnaryExpression('-', self._parse_unary())
        if self._match(TT.PLUS):
            self._advance()
            return N.UnaryExpression('+', self._parse_unary())
        # prefix ++/--
        if self._match(TT.INC, TT.DEC):
            op = self._advance().value
            return N.UpdateExpression(op, self._parse_unary(), prefix=True)
        return self._parse_postfix()

    def _parse_postfix(self):
        expr = self._parse_call_member()
        if self._match(TT.INC, TT.DEC):
            op = self._advance().value
            return N.UpdateExpression(op, expr, prefix=False)
        return expr

    def _parse_call_member(self):
        expr = self._parse_primary()
        while True:
            if self._match(TT.LPAREN):
                args = self._parse_args()
                expr = N.CallExpression(expr, args)
            elif self._eat(TT.DOT):
                # allow keyword identifiers as property names
                if self._cur().type in (TT.IDENT,) or self._cur().value in (
                    'constructor', 'length', 'name', 'prototype',
                    'toString', 'valueOf', 'hasOwnProperty',
                ) or self._cur().type in (TT.LET, TT.CONST, TT.VAR,
                    TT.FUNCTION, TT.RETURN, TT.IF, TT.ELSE, TT.FOR,
                    TT.WHILE, TT.DO, TT.NEW, TT.THIS, TT.TYPEOF,
                    TT.INSTANCEOF, TT.IN, TT.OF, TT.BREAK, TT.CONTINUE,
                    TT.SWITCH, TT.CASE, TT.DEFAULT, TT.DELETE, TT.VOID,
                    TT.CLASS, TT.EXTENDS, TT.SUPER, TT.THROW, TT.TRY,
                    TT.CATCH, TT.FINALLY):
                    prop = N.Identifier(self._advance().value)
                elif self._cur().type == TT.IDENT:
                    prop = N.Identifier(self._advance().value)
                else:
                    raise ParseError(f"Expected property name, got {self._cur()}")
                expr = N.MemberExpression(expr, prop, computed=False)
            elif self._match(TT.LBRACKET):
                self._advance()
                prop = self._parse_expression()
                self._expect(TT.RBRACKET)
                expr = N.MemberExpression(expr, prop, computed=True)
            elif self._match(TT.QUESTION) and self._peek().type in (TT.DOT, TT.LBRACKET, TT.LPAREN):
                # optional chaining ?.
                self._advance()  # ?
                if self._eat(TT.DOT):
                    prop = N.Identifier(self._advance().value)
                    expr = N.MemberExpression(expr, prop, computed=False)
                elif self._match(TT.LBRACKET):
                    self._advance()
                    prop = self._parse_expression()
                    self._expect(TT.RBRACKET)
                    expr = N.MemberExpression(expr, prop, computed=True)
                elif self._match(TT.LPAREN):
                    args = self._parse_args()
                    expr = N.CallExpression(expr, args)
            else:
                break
        return expr

    def _parse_args(self) -> list:
        self._expect(TT.LPAREN)
        args = []
        while not self._match(TT.RPAREN) and not self._match(TT.EOF):
            if self._eat(TT.ELLIPSIS):
                args.append(N.SpreadElement(self._parse_assignment_expr()))
            else:
                args.append(self._parse_assignment_expr())
            if not self._match(TT.RPAREN):
                self._eat(TT.COMMA)
        self._expect(TT.RPAREN)
        return args

    def _parse_params(self) -> list:
        self._expect(TT.LPAREN)
        params = []
        while not self._match(TT.RPAREN) and not self._match(TT.EOF):
            if self._eat(TT.ELLIPSIS):
                params.append(N.RestElement(self._parse_binding_pattern()))
            else:
                p = self._parse_binding_pattern()
                if self._eat(TT.ASSIGN):
                    p = N.AssignmentPattern(p, self._parse_assignment_expr())
                params.append(p)
            if not self._match(TT.RPAREN):
                self._eat(TT.COMMA)
        self._expect(TT.RPAREN)
        return params

    def _parse_primary(self):
        t = self._cur()

        if t.type == TT.NUMBER:
            self._advance()
            return N.Literal(t.value)
        if t.type == TT.STRING:
            self._advance()
            val = t.value
            # Check for template literal markers
            if '${' in val:
                return self._build_template_literal(val)
            return N.Literal(val)
        if t.type == TT.BOOLEAN:
            self._advance()
            return N.Literal(t.value)
        if t.type == TT.NULL:
            self._advance()
            return N.Literal(None)
        if t.type == TT.UNDEFINED:
            self._advance()
            return N.Literal(None)  # treat as undefined
        if t.type == TT.THIS:
            self._advance()
            return N.Identifier('this')
        if t.type == TT.SUPER:
            self._advance()
            return N.Identifier('super')

        if t.type == TT.IDENT:
            self._advance()
            return N.Identifier(t.value)

        if t.type == TT.FUNCTION:
            return self._parse_function_expr()

        if t.type == TT.NEW:
            self._advance()
            callee = self._parse_call_member_no_call()
            args = []
            if self._match(TT.LPAREN):
                args = self._parse_args()
            return N.NewExpression(callee, args)

        if t.type == TT.LBRACKET:
            return self._parse_array_expr()
        if t.type == TT.LBRACE:
            return self._parse_object_expr()

        if t.type == TT.LPAREN:
            self._advance()
            if self._match(TT.RPAREN):
                # empty parens → must be arrow
                self._advance()
                self._expect(TT.ARROW)
                body = self._parse_arrow_body()
                return N.FunctionExpression(None, [], body, is_arrow=True)
            expr = self._parse_expression()
            self._expect(TT.RPAREN)
            return expr

        # If we're stuck, return a placeholder to avoid infinite loop
        self._advance()
        return N.Literal(None)

    def _parse_call_member_no_call(self):
        """Like _parse_call_member but without processing call ()."""
        expr = self._parse_primary()
        while True:
            if self._eat(TT.DOT):
                prop = N.Identifier(self._advance().value)
                expr = N.MemberExpression(expr, prop, computed=False)
            elif self._match(TT.LBRACKET):
                self._advance()
                prop = self._parse_expression()
                self._expect(TT.RBRACKET)
                expr = N.MemberExpression(expr, prop, computed=True)
            else:
                break
        return expr

    def _parse_function_expr(self) -> N.FunctionExpression:
        self._expect(TT.FUNCTION)
        name = None
        if self._match(TT.IDENT):
            name = self._advance().value
        params = self._parse_params()
        body = self._parse_block()
        return N.FunctionExpression(name, params, body)

    def _parse_array_expr(self) -> N.ArrayExpression:
        self._expect(TT.LBRACKET)
        elements = []
        while not self._match(TT.RBRACKET) and not self._match(TT.EOF):
            if self._match(TT.COMMA):
                elements.append(None)
                self._advance()
                continue
            if self._eat(TT.ELLIPSIS):
                elements.append(N.SpreadElement(self._parse_assignment_expr()))
            else:
                elements.append(self._parse_assignment_expr())
            if not self._match(TT.RBRACKET):
                self._eat(TT.COMMA)
        self._expect(TT.RBRACKET)
        return N.ArrayExpression(elements)

    def _parse_object_expr(self) -> N.ObjectExpression:
        self._expect(TT.LBRACE)
        props = []
        while not self._match(TT.RBRACE) and not self._match(TT.EOF):
            if self._eat(TT.ELLIPSIS):
                props.append(N.SpreadElement(self._parse_assignment_expr()))
            else:
                # getter/setter
                kind = 'init'
                if self._cur().value in ('get', 'set'):
                    maybe_kind = self._cur().value
                    saved = self.pos
                    self._advance()
                    if not self._match(TT.LPAREN) and not self._match(TT.COMMA) and not self._match(TT.RBRACE):
                        kind = maybe_kind
                    else:
                        self.pos = saved

                computed = self._match(TT.LBRACKET)
                key = self._parse_prop_key()
                shorthand = False
                method = False

                if self._match(TT.LPAREN):
                    # method shorthand
                    params = self._parse_params()
                    body = self._parse_block()
                    val = N.FunctionExpression(None, params, body)
                    method = True
                elif self._eat(TT.COLON):
                    val = self._parse_assignment_expr()
                else:
                    # shorthand: { x } or { x = default }
                    val = N.Identifier(key.name) if isinstance(key, N.Identifier) else key
                    if self._eat(TT.ASSIGN):
                        val = N.AssignmentPattern(val, self._parse_assignment_expr())
                    shorthand = True

                props.append(N.Property(key, val, computed=computed,
                                        shorthand=shorthand, method=method, kind=kind))
            if not self._match(TT.RBRACE):
                self._eat(TT.COMMA)
        self._expect(TT.RBRACE)
        return N.ObjectExpression(props)

    def _parse_prop_key(self):
        t = self._cur()
        if t.type == TT.LBRACKET:
            self._advance()
            key = self._parse_assignment_expr()
            self._expect(TT.RBRACKET)
            return key
        if t.type in (TT.STRING, TT.NUMBER):
            self._advance()
            return N.Literal(t.value)
        # keywords are valid property names
        self._advance()
        return N.Identifier(str(t.value))

    def _build_template_literal(self, raw: str):
        """Parse a template literal string that contains ${...} markers."""
        import re
        parts = re.split(r'(\$\{[^}]*\})', raw)
        quasis = []
        expressions = []
        for part in parts:
            if part.startswith('${') and part.endswith('}'):
                expr_src = part[2:-1]
                try:
                    sub_lexer = Lexer(expr_src)
                    sub_tokens = sub_lexer.tokenize()
                    sub_parser = Parser(sub_tokens)
                    expressions.append(sub_parser._parse_expression())
                except Exception:
                    expressions.append(N.Literal(None))
                quasis.append('')
            else:
                quasis.append(part)
        return N.TemplateLiteral(quasis, expressions)


def parse(source: str) -> N.Program:
    lexer = Lexer(source)
    tokens = lexer.tokenize()
    parser = Parser(tokens)
    return parser.parse()
