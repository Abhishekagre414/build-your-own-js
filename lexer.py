"""
JavaScript Lexer / Tokenizer
Converts raw JS source code into a flat stream of tokens.
"""

import re
from enum import Enum, auto


class TT(Enum):
    """Token Types"""
    # Literals
    NUMBER   = auto()
    STRING   = auto()
    BOOLEAN  = auto()
    NULL     = auto()
    UNDEFINED = auto()
    REGEX    = auto()

    # Identifiers / keywords
    IDENT    = auto()

    # Keywords
    LET      = auto()
    CONST    = auto()
    VAR      = auto()
    FUNCTION = auto()
    RETURN   = auto()
    IF       = auto()
    ELSE     = auto()
    FOR      = auto()
    WHILE    = auto()
    DO       = auto()
    BREAK    = auto()
    CONTINUE = auto()
    NEW      = auto()
    THIS     = auto()
    TYPEOF   = auto()
    INSTANCEOF = auto()
    IN       = auto()
    OF       = auto()
    SWITCH   = auto()
    CASE     = auto()
    DEFAULT  = auto()
    THROW    = auto()
    TRY      = auto()
    CATCH    = auto()
    FINALLY  = auto()
    DELETE   = auto()
    VOID     = auto()
    CLASS    = auto()
    EXTENDS  = auto()
    SUPER    = auto()
    IMPORT   = auto()
    EXPORT   = auto()

    # Punctuation
    LPAREN   = auto()
    RPAREN   = auto()
    LBRACE   = auto()
    RBRACE   = auto()
    LBRACKET = auto()
    RBRACKET = auto()
    SEMICOLON = auto()
    COLON    = auto()
    COMMA    = auto()
    DOT      = auto()
    ELLIPSIS = auto()
    QUESTION = auto()
    ARROW    = auto()   # =>

    # Operators
    ASSIGN   = auto()   # =
    PLUS_ASSIGN = auto()   # +=
    MINUS_ASSIGN = auto()  # -=
    STAR_ASSIGN = auto()   # *=
    SLASH_ASSIGN = auto()  # /=
    MOD_ASSIGN = auto()    # %=
    STARSTAR_ASSIGN = auto() # **=
    AND_ASSIGN = auto()    # &&=
    OR_ASSIGN  = auto()    # ||=
    NULLCOAL_ASSIGN = auto() # ??=

    PLUS     = auto()   # +
    MINUS    = auto()   # -
    STAR     = auto()   # *
    STARSTAR = auto()   # **
    SLASH    = auto()   # /
    MOD      = auto()   # %
    INC      = auto()   # ++
    DEC      = auto()   # --

    EQ       = auto()   # ===
    NEQ      = auto()   # !==
    EQ2      = auto()   # ==
    NEQ2     = auto()   # !=
    LT       = auto()   # <
    LTE      = auto()   # <=
    GT       = auto()   # >
    GTE      = auto()   # >=

    AND      = auto()   # &&
    OR       = auto()   # ||
    NOT      = auto()   # !
    NULLCOAL = auto()   # ??

    BITAND   = auto()   # &
    BITOR    = auto()   # |
    BITXOR   = auto()   # ^
    BITNOT   = auto()   # ~
    LSHIFT   = auto()   # <<
    RSHIFT   = auto()   # >>
    URSHIFT  = auto()   # >>>

    EOF      = auto()


KEYWORDS = {
    'let': TT.LET,
    'const': TT.CONST,
    'var': TT.VAR,
    'function': TT.FUNCTION,
    'return': TT.RETURN,
    'if': TT.IF,
    'else': TT.ELSE,
    'for': TT.FOR,
    'while': TT.WHILE,
    'do': TT.DO,
    'break': TT.BREAK,
    'continue': TT.CONTINUE,
    'new': TT.NEW,
    'this': TT.THIS,
    'typeof': TT.TYPEOF,
    'instanceof': TT.INSTANCEOF,
    'in': TT.IN,
    'of': TT.OF,
    'switch': TT.SWITCH,
    'case': TT.CASE,
    'default': TT.DEFAULT,
    'throw': TT.THROW,
    'try': TT.TRY,
    'catch': TT.CATCH,
    'finally': TT.FINALLY,
    'delete': TT.DELETE,
    'void': TT.VOID,
    'class': TT.CLASS,
    'extends': TT.EXTENDS,
    'super': TT.SUPER,
    'import': TT.IMPORT,
    'export': TT.EXPORT,
    'true': TT.BOOLEAN,
    'false': TT.BOOLEAN,
    'null': TT.NULL,
    'undefined': TT.UNDEFINED,
}


class Token:
    __slots__ = ('type', 'value', 'line')

    def __init__(self, type_: TT, value, line: int = 0):
        self.type = type_
        self.value = value
        self.line = line

    def __repr__(self):
        return f'Token({self.type}, {self.value!r})'


class LexerError(Exception):
    pass


class Lexer:
    def __init__(self, source: str):
        self.src = source
        self.pos = 0
        self.line = 1
        self.tokens: list[Token] = []

    # ------------------------------------------------------------------ helpers
    def _cur(self):
        return self.src[self.pos] if self.pos < len(self.src) else ''

    def _peek(self, offset=1):
        p = self.pos + offset
        return self.src[p] if p < len(self.src) else ''

    def _advance(self):
        ch = self.src[self.pos]
        self.pos += 1
        if ch == '\n':
            self.line += 1
        return ch

    def _skip_whitespace_and_comments(self):
        while self.pos < len(self.src):
            ch = self._cur()
            if ch in ' \t\r\n':
                self._advance()
            elif ch == '/' and self._peek() == '/':
                # line comment
                while self.pos < len(self.src) and self._cur() != '\n':
                    self.pos += 1
            elif ch == '/' and self._peek() == '*':
                self.pos += 2
                while self.pos < len(self.src) - 1:
                    if self.src[self.pos] == '*' and self.src[self.pos+1] == '/':
                        self.pos += 2
                        break
                    if self.src[self.pos] == '\n':
                        self.line += 1
                    self.pos += 1
            else:
                break

    # ------------------------------------------------------------------ readers
    def _read_string(self, quote):
        self._advance()  # consume opening quote
        buf = []
        while self.pos < len(self.src):
            ch = self._cur()
            if ch == '\\':
                self._advance()
                esc = self._advance()
                escapes = {'n': '\n', 't': '\t', 'r': '\r', '\\': '\\',
                           "'": "'", '"': '"', '`': '`', 'b': '\b',
                           'f': '\f', 'v': '\v', '0': '\0'}
                if esc == 'u':
                    # unicode escape \uXXXX
                    hex4 = self.src[self.pos:self.pos+4]
                    self.pos += 4
                    buf.append(chr(int(hex4, 16)))
                elif esc in escapes:
                    buf.append(escapes[esc])
                else:
                    buf.append(esc)
            elif ch == quote:
                self._advance()
                break
            elif ch == '\n' and quote != '`':
                raise LexerError(f"Unterminated string literal at line {self.line}")
            else:
                if ch == '\n':
                    self.line += 1
                buf.append(ch)
                self.pos += 1
        return ''.join(buf)

    def _read_template_string(self):
        """Read template literal, returning segments."""
        self._advance()  # consume `
        raw = []
        while self.pos < len(self.src):
            ch = self._cur()
            if ch == '`':
                self._advance()
                break
            elif ch == '\\':
                self._advance()
                esc = self._advance()
                escapes = {'n': '\n', 't': '\t', 'r': '\r', '\\': '\\', '`': '`'}
                raw.append(escapes.get(esc, esc))
            elif ch == '$' and self._peek() == '{':
                # template expression — for simplicity, store as special marker
                raw.append('${')
                self.pos += 2
                depth = 1
                expr = []
                while self.pos < len(self.src) and depth:
                    c = self.src[self.pos]
                    if c == '{':
                        depth += 1
                    elif c == '}':
                        depth -= 1
                        if depth == 0:
                            self.pos += 1
                            break
                    if depth:
                        expr.append(c)
                    self.pos += 1
                raw.append(''.join(expr))
                raw.append('}')
            else:
                if ch == '\n':
                    self.line += 1
                raw.append(ch)
                self.pos += 1
        return ''.join(raw)

    def _read_number(self):
        start = self.pos
        is_float = False
        # hex / octal / binary
        if self._cur() == '0':
            if self._peek() in ('x', 'X'):
                self.pos += 2
                while self.pos < len(self.src) and self.src[self.pos] in '0123456789abcdefABCDEF_':
                    self.pos += 1
                return int(self.src[start:self.pos].replace('_', ''), 16)
            if self._peek() in ('o', 'O'):
                self.pos += 2
                while self.pos < len(self.src) and self.src[self.pos] in '01234567_':
                    self.pos += 1
                return int(self.src[start:self.pos].replace('_', ''), 8)
            if self._peek() in ('b', 'B'):
                self.pos += 2
                while self.pos < len(self.src) and self.src[self.pos] in '01_':
                    self.pos += 1
                return int(self.src[start:self.pos].replace('_', ''), 2)

        while self.pos < len(self.src) and (self.src[self.pos].isdigit() or self.src[self.pos] == '_'):
            self.pos += 1
        if self.pos < len(self.src) and self.src[self.pos] == '.' and self._peek() != '.':
            is_float = True
            self.pos += 1
            while self.pos < len(self.src) and (self.src[self.pos].isdigit() or self.src[self.pos] == '_'):
                self.pos += 1
        if self.pos < len(self.src) and self.src[self.pos] in ('e', 'E'):
            is_float = True
            self.pos += 1
            if self.pos < len(self.src) and self.src[self.pos] in ('+', '-'):
                self.pos += 1
            while self.pos < len(self.src) and self.src[self.pos].isdigit():
                self.pos += 1
        raw = self.src[start:self.pos].replace('_', '')
        return float(raw) if is_float else (float(raw) if '.' in raw else int(raw))

    # ------------------------------------------------------------------ tokenise
    def tokenize(self) -> list[Token]:
        while True:
            self._skip_whitespace_and_comments()
            if self.pos >= len(self.src):
                self.tokens.append(Token(TT.EOF, None, self.line))
                break

            line = self.line
            ch = self._cur()

            # Numbers
            if ch.isdigit() or (ch == '.' and self._peek().isdigit()):
                val = self._read_number()
                self.tokens.append(Token(TT.NUMBER, val, line))
                continue

            # Strings
            if ch in ('"', "'"):
                val = self._read_string(ch)
                self.tokens.append(Token(TT.STRING, val, line))
                continue

            if ch == '`':
                val = self._read_template_string()
                self.tokens.append(Token(TT.STRING, val, line))
                continue

            # Identifiers / keywords
            if ch.isalpha() or ch in ('_', '$'):
                start = self.pos
                while self.pos < len(self.src) and (self.src[self.pos].isalnum() or self.src[self.pos] in ('_', '$')):
                    self.pos += 1
                word = self.src[start:self.pos]
                tt = KEYWORDS.get(word)
                if tt == TT.BOOLEAN:
                    self.tokens.append(Token(TT.BOOLEAN, word == 'true', line))
                elif tt == TT.NULL:
                    self.tokens.append(Token(TT.NULL, None, line))
                elif tt == TT.UNDEFINED:
                    self.tokens.append(Token(TT.UNDEFINED, None, line))
                elif tt:
                    self.tokens.append(Token(tt, word, line))
                else:
                    self.tokens.append(Token(TT.IDENT, word, line))
                continue

            # Multi-char operators  (order matters!)
            two = self.src[self.pos:self.pos+3]
            three = self.src[self.pos:self.pos+4]

            # 4-char
            if self.src[self.pos:self.pos+4] == '>>>=':
                self.tokens.append(Token(TT.URSHIFT, '>>>=', line)); self.pos += 4; continue
            # 3-char
            table3 = {
                '===': TT.EQ, '!==': TT.NEQ, '>>>': TT.URSHIFT,
                '**=': TT.STARSTAR_ASSIGN, '&&=': TT.AND_ASSIGN,
                '||=': TT.OR_ASSIGN, '??=': TT.NULLCOAL_ASSIGN,
                '...': TT.ELLIPSIS,
            }
            tok3 = self.src[self.pos:self.pos+3]
            if tok3 in table3:
                self.tokens.append(Token(table3[tok3], tok3, line)); self.pos += 3; continue

            # 2-char
            table2 = {
                '==': TT.EQ2, '!=': TT.NEQ2, '<=': TT.LTE, '>=': TT.GTE,
                '&&': TT.AND, '||': TT.OR, '??': TT.NULLCOAL,
                '++': TT.INC, '--': TT.DEC, '**': TT.STARSTAR,
                '+=': TT.PLUS_ASSIGN, '-=': TT.MINUS_ASSIGN,
                '*=': TT.STAR_ASSIGN, '/=': TT.SLASH_ASSIGN,
                '%=': TT.MOD_ASSIGN, '=>': TT.ARROW,
                '<<': TT.LSHIFT, '>>': TT.RSHIFT,
            }
            tok2 = self.src[self.pos:self.pos+2]
            if tok2 in table2:
                self.tokens.append(Token(table2[tok2], tok2, line)); self.pos += 2; continue

            # 1-char
            table1 = {
                '+': TT.PLUS, '-': TT.MINUS, '*': TT.STAR, '/': TT.SLASH,
                '%': TT.MOD, '=': TT.ASSIGN, '<': TT.LT, '>': TT.GT,
                '!': TT.NOT, '(': TT.LPAREN, ')': TT.RPAREN,
                '{': TT.LBRACE, '}': TT.RBRACE, '[': TT.LBRACKET, ']': TT.RBRACKET,
                ';': TT.SEMICOLON, ':': TT.COLON, ',': TT.COMMA, '.': TT.DOT,
                '?': TT.QUESTION, '&': TT.BITAND, '|': TT.BITOR,
                '^': TT.BITXOR, '~': TT.BITNOT,
            }
            if ch in table1:
                self.tokens.append(Token(table1[ch], ch, line))
                self.pos += 1
                continue

            # skip unknown character
            self.pos += 1

        return self.tokens
