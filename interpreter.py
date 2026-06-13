"""
JavaScript Interpreter
Tree-walking interpreter over the AST produced by parser.py.
"""

import math
import time
import sys
from typing import Any

import ast_nodes as N
from runtime import (
    JSObject, JSArray, JSFunction, JSClass, JSDate,
    JSError, JSThrow, JSReturn, JSBreak, JSContinue,
    Undefined, make_native,
    js_typeof, js_to_number, js_to_string, js_to_bool, js_repr,
    js_strict_eq, js_abstract_eq, _make_math,
)


# ─────────────────────────── Environment ─────────────────────────────────────

class Environment:
    def __init__(self, parent=None):
        self._vars: dict[str, Any] = {}
        self.parent = parent

    def define(self, name: str, value):
        self._vars[name] = value

    def get(self, name: str):
        if name in self._vars:
            return self._vars[name]
        if self.parent:
            return self.parent.get(name)
        return Undefined

    def set(self, name: str, value):
        if name in self._vars:
            self._vars[name] = value
            return
        if self.parent:
            self.parent.set(name, value)
            return
        # auto-create global (var)
        self._vars[name] = value

    def set_local(self, name: str, value):
        self._vars[name] = value

    def has(self, name: str) -> bool:
        if name in self._vars:
            return True
        if self.parent:
            return self.parent.has(name)
        return False


# ─────────────────────────── Interpreter ─────────────────────────────────────

class Interpreter:
    def __init__(self, output_fn=None):
        self._output = output_fn or (lambda s: print(s))
        self.global_env = Environment()
        self._setup_globals()

    # ─────────────────── global setup ──────────────────────────────────────

    def _setup_globals(self):
        g = self.global_env

        # console
        console = JSObject()
        console.set('log', make_native('log', self._console_log))
        console.set('error', make_native('error', self._console_log))
        console.set('warn', make_native('warn', self._console_log))
        g.define('console', console)

        # Math
        g.define('Math', _make_math())

        # JSON
        json_obj = JSObject()
        json_obj.set('stringify', make_native('stringify', self._json_stringify))
        json_obj.set('parse', make_native('parse', self._json_parse))
        g.define('JSON', json_obj)

        # globals
        g.define('undefined', Undefined)
        g.define('null', None)
        g.define('NaN', float('nan'))
        g.define('Infinity', float('inf'))
        g.define('true', True)
        g.define('false', False)

        g.define('parseInt',    make_native('parseInt',    self._native_parseint))
        g.define('parseFloat',  make_native('parseFloat',  self._native_parsefloat))
        g.define('isNaN',       make_native('isNaN',       lambda t, a: math.isnan(js_to_number(a[0])) if a else True))
        g.define('isFinite',    make_native('isFinite',    lambda t, a: math.isfinite(js_to_number(a[0])) if a else False))
        g.define('String',      make_native('String',      self._native_String))
        g.define('Number',      make_native('Number',      self._native_Number))
        g.define('Boolean',     make_native('Boolean',     self._native_Boolean))
        g.define('Array',       make_native('Array',       self._native_Array))
        g.define('Object',      make_native('Object',      self._native_Object))
        g.define('Date',        make_native('Date',        self._native_Date))
        g.define('Error',       make_native('Error',       self._native_Error))
        g.define('TypeError',   make_native('TypeError',   self._native_Error))
        g.define('RangeError',  make_native('RangeError',  self._native_Error))

        # Array static methods
        array_obj = JSObject()
        array_obj.set('isArray', make_native('isArray', lambda t, a: isinstance(a[0], JSArray) if a else False))
        array_obj.set('from',    make_native('from',    self._array_from))
        array_obj.set('of',      make_native('of',      lambda t, a: JSArray(a)))
        g.define('Array', array_obj)

        g.define('Object', self._make_object_constructor())

    # ─────────────────── native implementations ─────────────────────────────

    def _console_log(self, this, args):
        parts = []
        for a in args:
            parts.append(js_repr(a))
        self._output(' '.join(parts))
        return Undefined

    def _json_stringify(self, this, args):
        val = args[0] if args else Undefined
        return js_to_string(self._py_to_json(val))

    def _py_to_json(self, val):
        import json
        def convert(v):
            if v is Undefined or isinstance(v, JSFunction):
                return None
            if v is None:
                return None
            if isinstance(v, bool):
                return v
            if isinstance(v, (int, float)):
                return v
            if isinstance(v, str):
                return v
            if isinstance(v, JSArray):
                return [convert(e) for e in v._elements]
            if isinstance(v, JSObject):
                return {k: convert(val) for k, val in v._props.items()}
            return str(v)
        return json.dumps(convert(val))

    def _json_parse(self, this, args):
        import json
        s = js_to_string(args[0]) if args else ''
        def convert(v):
            if v is None:
                return None
            if isinstance(v, bool):
                return v
            if isinstance(v, (int, float)):
                return v
            if isinstance(v, str):
                return v
            if isinstance(v, list):
                return JSArray([convert(e) for e in v])
            if isinstance(v, dict):
                obj = JSObject()
                for k, val in v.items():
                    obj.set(k, convert(val))
                return obj
        try:
            return convert(json.loads(s))
        except Exception:
            raise JSThrow(JSObject())

    def _native_parseint(self, this, args):
        if not args:
            return float('nan')
        s = js_to_string(args[0]).strip()
        radix = int(js_to_number(args[1])) if len(args) > 1 and args[1] is not Undefined else 10
        if radix == 0:
            radix = 10
        try:
            return int(s, radix)
        except ValueError:
            # strip until invalid
            import re
            chars = '0123456789abcdefghijklmnopqrstuvwxyz'[:radix]
            m = re.match(f'[-+]?[{chars}]+', s.lower())
            if m:
                try:
                    return int(m.group(), radix)
                except Exception:
                    pass
            return float('nan')

    def _native_parsefloat(self, this, args):
        if not args:
            return float('nan')
        s = js_to_string(args[0]).strip()
        import re
        m = re.match(r'[-+]?(\d+\.?\d*|\.\d+)([eE][-+]?\d+)?', s)
        if m:
            try:
                return float(m.group())
            except Exception:
                pass
        return float('nan')

    def _native_String(self, this, args):
        return js_to_string(args[0]) if args else ''

    def _native_Number(self, this, args):
        return js_to_number(args[0]) if args else 0.0

    def _native_Boolean(self, this, args):
        return js_to_bool(args[0]) if args else False

    def _native_Array(self, this, args):
        if len(args) == 1 and isinstance(args[0], (int, float)):
            n = int(args[0])
            return JSArray([Undefined] * n)
        return JSArray(args)

    def _native_Object(self, this, args):
        if args and isinstance(args[0], JSObject):
            return args[0]
        return JSObject()

    def _array_from(self, this, args):
        if not args:
            return JSArray()
        src = args[0]
        mapper = args[1] if len(args) > 1 else None
        if isinstance(src, JSArray):
            elements = list(src._elements)
        elif isinstance(src, str):
            elements = list(src)
        else:
            elements = []
        if mapper and isinstance(mapper, JSFunction):
            elements = [mapper(Undefined, [e, i]) for i, e in enumerate(elements)]
        return JSArray(elements)

    def _make_object_constructor(self):
        obj_fn = make_native('Object', self._native_Object)
        obj_fn.set('keys',   make_native('keys',   lambda t, a: JSArray(list(a[0].keys())) if a and isinstance(a[0], JSObject) else JSArray()))
        obj_fn.set('values', make_native('values', lambda t, a: JSArray(list(a[0]._props.values())) if a and isinstance(a[0], JSObject) else JSArray()))
        obj_fn.set('entries', make_native('entries', lambda t, a: JSArray([JSArray([k, v]) for k, v in a[0]._props.items()]) if a and isinstance(a[0], JSObject) else JSArray()))
        obj_fn.set('assign', make_native('assign', self._object_assign))
        obj_fn.set('create', make_native('create', lambda t, a: JSObject(proto=a[0] if a else None)))
        obj_fn.set('freeze', make_native('freeze', lambda t, a: a[0] if a else Undefined))
        obj_fn.set('fromEntries', make_native('fromEntries', self._object_from_entries))
        return obj_fn

    def _object_assign(self, this, args):
        if not args:
            return Undefined
        target = args[0]
        for src in args[1:]:
            if isinstance(src, JSObject):
                for k, v in src._props.items():
                    target.set(k, v)
        return target

    def _object_from_entries(self, this, args):
        obj = JSObject()
        if args and isinstance(args[0], JSArray):
            for entry in args[0]._elements:
                if isinstance(entry, JSArray) and len(entry._elements) >= 2:
                    obj.set(js_to_string(entry._elements[0]), entry._elements[1])
        return obj

    def _native_Date(self, this, args):
        if not args:
            return JSDate()
        if len(args) == 1:
            return JSDate(js_to_number(args[0]))
        # year, month, day, ...
        import datetime
        year = int(js_to_number(args[0]))
        month = int(js_to_number(args[1])) + 1 if len(args) > 1 else 1
        day = int(js_to_number(args[2])) if len(args) > 2 else 1
        try:
            dt = datetime.datetime(year, month, day)
            return JSDate(dt.timestamp() * 1000)
        except Exception:
            return JSDate()

    def _native_Error(self, this, args):
        msg = js_to_string(args[0]) if args else ''
        obj = JSObject()
        obj.set('message', msg)
        obj.set('name', 'Error')
        return obj

    # ─────────────────── string methods ────────────────────────────────────

    def _string_method(self, s: str, method: str, args: list):
        if method == 'length':
            return len(s)
        if method == 'charAt':
            idx = int(js_to_number(args[0])) if args else 0
            return s[idx] if 0 <= idx < len(s) else ''
        if method == 'charCodeAt':
            idx = int(js_to_number(args[0])) if args else 0
            return ord(s[idx]) if 0 <= idx < len(s) else float('nan')
        if method == 'codePointAt':
            idx = int(js_to_number(args[0])) if args else 0
            return ord(s[idx]) if 0 <= idx < len(s) else Undefined
        if method == 'indexOf':
            sub = js_to_string(args[0]) if args else ''
            start = int(js_to_number(args[1])) if len(args) > 1 else 0
            return s.find(sub, start)
        if method == 'lastIndexOf':
            sub = js_to_string(args[0]) if args else ''
            return s.rfind(sub)
        if method == 'includes':
            sub = js_to_string(args[0]) if args else ''
            return sub in s
        if method == 'startsWith':
            sub = js_to_string(args[0]) if args else ''
            pos = int(js_to_number(args[1])) if len(args) > 1 else 0
            return s[pos:].startswith(sub)
        if method == 'endsWith':
            sub = js_to_string(args[0]) if args else ''
            return s.endswith(sub)
        if method == 'slice':
            start = int(js_to_number(args[0])) if args else 0
            end = int(js_to_number(args[1])) if len(args) > 1 else len(s)
            return s[start:end]
        if method == 'substring':
            start = int(js_to_number(args[0])) if args else 0
            end = int(js_to_number(args[1])) if len(args) > 1 else len(s)
            start, end = max(0, start), max(0, end)
            if start > end:
                start, end = end, start
            return s[start:end]
        if method == 'substr':
            start = int(js_to_number(args[0])) if args else 0
            length = int(js_to_number(args[1])) if len(args) > 1 else len(s)
            if start < 0:
                start = max(0, len(s) + start)
            return s[start:start + length]
        if method == 'toUpperCase' or method == 'toLocaleUpperCase':
            return s.upper()
        if method == 'toLowerCase' or method == 'toLocaleLowerCase':
            return s.lower()
        if method == 'trim':
            return s.strip()
        if method == 'trimStart' or method == 'trimLeft':
            return s.lstrip()
        if method == 'trimEnd' or method == 'trimRight':
            return s.rstrip()
        if method == 'split':
            sep = args[0] if args else Undefined
            limit = int(js_to_number(args[1])) if len(args) > 1 and args[1] is not Undefined else None
            if sep is Undefined:
                return JSArray([s])
            sep_str = js_to_string(sep)
            if sep_str == '':
                parts = list(s)
            else:
                parts = s.split(sep_str)
            if limit is not None:
                parts = parts[:limit]
            return JSArray(parts)
        if method == 'replace':
            pattern = js_to_string(args[0]) if args else ''
            replacement = js_to_string(args[1]) if len(args) > 1 else ''
            return s.replace(pattern, replacement, 1)
        if method == 'replaceAll':
            pattern = js_to_string(args[0]) if args else ''
            replacement = js_to_string(args[1]) if len(args) > 1 else ''
            return s.replace(pattern, replacement)
        if method == 'repeat':
            n = int(js_to_number(args[0])) if args else 0
            return s * max(0, n)
        if method == 'padStart':
            target_len = int(js_to_number(args[0])) if args else 0
            pad = js_to_string(args[1]) if len(args) > 1 else ' '
            return s.rjust(target_len, pad[0] if pad else ' ')
        if method == 'padEnd':
            target_len = int(js_to_number(args[0])) if args else 0
            pad = js_to_string(args[1]) if len(args) > 1 else ' '
            return s.ljust(target_len, pad[0] if pad else ' ')
        if method == 'at':
            idx = int(js_to_number(args[0])) if args else 0
            if idx < 0:
                idx = len(s) + idx
            return s[idx] if 0 <= idx < len(s) else Undefined
        if method == 'concat':
            return s + ''.join(js_to_string(a) for a in args)
        if method == 'match':
            import re
            pattern = js_to_string(args[0]) if args else ''
            m = re.search(pattern, s)
            if m:
                arr = JSArray([m.group()])
                arr.set('index', m.start())
                return arr
            return None
        if method == 'search':
            import re
            pattern = js_to_string(args[0]) if args else ''
            m = re.search(pattern, s)
            return m.start() if m else -1
        if method == 'toString' or method == 'valueOf':
            return s
        return Undefined

    # ─────────────────── array methods ─────────────────────────────────────

    def _array_method(self, arr: JSArray, method: str, args: list, this):
        elems = arr._elements

        if method == 'push':
            for a in args:
                elems.append(a)
            return len(elems)
        if method == 'pop':
            return elems.pop() if elems else Undefined
        if method == 'shift':
            return elems.pop(0) if elems else Undefined
        if method == 'unshift':
            for i, a in enumerate(args):
                elems.insert(i, a)
            return len(elems)
        if method == 'splice':
            start = int(js_to_number(args[0])) if args else 0
            if start < 0:
                start = max(0, len(elems) + start)
            delete_count = int(js_to_number(args[1])) if len(args) > 1 else len(elems) - start
            delete_count = max(0, min(delete_count, len(elems) - start))
            removed = elems[start:start + delete_count]
            elems[start:start + delete_count] = args[2:]
            return JSArray(removed)
        if method == 'slice':
            start = int(js_to_number(args[0])) if args else 0
            end = int(js_to_number(args[1])) if len(args) > 1 else len(elems)
            if start < 0: start = max(0, len(elems) + start)
            if end < 0:   end = max(0, len(elems) + end)
            return JSArray(elems[start:end])
        if method == 'concat':
            result = list(elems)
            for a in args:
                if isinstance(a, JSArray):
                    result.extend(a._elements)
                else:
                    result.append(a)
            return JSArray(result)
        if method == 'join':
            sep = js_to_string(args[0]) if args else ','
            return sep.join(js_to_string(e) for e in elems)
        if method == 'reverse':
            elems.reverse()
            return arr
        if method == 'sort':
            comparator = args[0] if args else None
            if comparator and isinstance(comparator, JSFunction):
                import functools
                def cmp(a, b):
                    r = comparator(Undefined, [a, b])
                    n = js_to_number(r)
                    return -1 if n < 0 else (1 if n > 0 else 0)
                arr._elements = sorted(elems, key=functools.cmp_to_key(cmp))
            else:
                arr._elements = sorted(elems, key=lambda x: js_to_string(x))
            return arr
        if method == 'indexOf':
            target = args[0] if args else Undefined
            for i, e in enumerate(elems):
                if js_strict_eq(e, target):
                    return i
            return -1
        if method == 'lastIndexOf':
            target = args[0] if args else Undefined
            for i in range(len(elems) - 1, -1, -1):
                if js_strict_eq(elems[i], target):
                    return i
            return -1
        if method == 'includes':
            target = args[0] if args else Undefined
            return any(js_strict_eq(e, target) or (
                isinstance(e, float) and math.isnan(e) and
                isinstance(target, float) and math.isnan(target)
            ) for e in elems)
        if method == 'find':
            cb = args[0] if args else None
            if cb and isinstance(cb, JSFunction):
                for i, e in enumerate(elems):
                    if js_to_bool(cb(Undefined, [e, i, arr])):
                        return e
            return Undefined
        if method == 'findIndex':
            cb = args[0] if args else None
            if cb and isinstance(cb, JSFunction):
                for i, e in enumerate(elems):
                    if js_to_bool(cb(Undefined, [e, i, arr])):
                        return i
            return -1
        if method == 'map':
            cb = args[0] if args else None
            if cb and isinstance(cb, JSFunction):
                return JSArray([cb(Undefined, [e, i, arr]) for i, e in enumerate(elems)])
            return JSArray(list(elems))
        if method == 'filter':
            cb = args[0] if args else None
            if cb and isinstance(cb, JSFunction):
                return JSArray([e for i, e in enumerate(elems) if js_to_bool(cb(Undefined, [e, i, arr]))])
            return JSArray()
        if method == 'reduce':
            cb = args[0] if args else None
            acc = args[1] if len(args) > 1 else (elems[0] if elems else Undefined)
            start = 0 if len(args) > 1 else 1
            if cb and isinstance(cb, JSFunction):
                for i in range(start, len(elems)):
                    acc = cb(Undefined, [acc, elems[i], i, arr])
            return acc
        if method == 'reduceRight':
            cb = args[0] if args else None
            acc = args[1] if len(args) > 1 else (elems[-1] if elems else Undefined)
            start = len(elems) - 1 if len(args) > 1 else len(elems) - 2
            if cb and isinstance(cb, JSFunction):
                for i in range(start, -1, -1):
                    acc = cb(Undefined, [acc, elems[i], i, arr])
            return acc
        if method == 'forEach':
            cb = args[0] if args else None
            if cb and isinstance(cb, JSFunction):
                for i, e in enumerate(list(elems)):
                    cb(Undefined, [e, i, arr])
            return Undefined
        if method == 'some':
            cb = args[0] if args else None
            if cb and isinstance(cb, JSFunction):
                return any(js_to_bool(cb(Undefined, [e, i, arr])) for i, e in enumerate(elems))
            return False
        if method == 'every':
            cb = args[0] if args else None
            if cb and isinstance(cb, JSFunction):
                return all(js_to_bool(cb(Undefined, [e, i, arr])) for i, e in enumerate(elems))
            return True
        if method == 'flat':
            depth = int(js_to_number(args[0])) if args else 1
            def flatten(lst, d):
                result = []
                for e in lst:
                    if isinstance(e, JSArray) and d > 0:
                        result.extend(flatten(e._elements, d - 1))
                    else:
                        result.append(e)
                return result
            return JSArray(flatten(elems, depth))
        if method == 'flatMap':
            cb = args[0] if args else None
            result = []
            if cb and isinstance(cb, JSFunction):
                for i, e in enumerate(elems):
                    r = cb(Undefined, [e, i, arr])
                    if isinstance(r, JSArray):
                        result.extend(r._elements)
                    else:
                        result.append(r)
            return JSArray(result)
        if method == 'fill':
            val = args[0] if args else Undefined
            start = int(js_to_number(args[1])) if len(args) > 1 else 0
            end = int(js_to_number(args[2])) if len(args) > 2 else len(elems)
            for i in range(start, end):
                if 0 <= i < len(elems):
                    elems[i] = val
            return arr
        if method == 'copyWithin':
            target_idx = int(js_to_number(args[0])) if args else 0
            start = int(js_to_number(args[1])) if len(args) > 1 else 0
            end = int(js_to_number(args[2])) if len(args) > 2 else len(elems)
            copied = elems[start:end]
            for i, v in enumerate(copied):
                if 0 <= target_idx + i < len(elems):
                    elems[target_idx + i] = v
            return arr
        if method == 'at':
            idx = int(js_to_number(args[0])) if args else 0
            if idx < 0: idx = len(elems) + idx
            return elems[idx] if 0 <= idx < len(elems) else Undefined
        if method == 'toString':
            return ','.join(js_to_string(e) for e in elems)
        if method == 'entries':
            return JSArray([JSArray([i, e]) for i, e in enumerate(elems)])
        if method == 'keys':
            return JSArray(list(range(len(elems))))
        if method == 'values':
            return JSArray(list(elems))
        return Undefined

    # ─────────────────── number methods ────────────────────────────────────

    def _number_method(self, n, method: str, args: list):
        if method == 'toFixed':
            digits = int(js_to_number(args[0])) if args else 0
            return f'{n:.{digits}f}'
        if method == 'toPrecision':
            digits = int(js_to_number(args[0])) if args else None
            if digits is None:
                return js_to_string(n)
            return f'{n:.{digits}g}'
        if method == 'toExponential':
            digits = int(js_to_number(args[0])) if args else None
            if digits is None:
                return f'{n:e}'
            return f'{n:.{digits}e}'
        if method == 'toString':
            radix = int(js_to_number(args[0])) if args else 10
            n_int = int(n)
            if radix == 10:
                return js_to_string(n)
            import math as m
            if radix == 16:
                return hex(n_int)[2:]
            if radix == 2:
                return bin(n_int)[2:]
            if radix == 8:
                return oct(n_int)[2:]
            return str(n_int)
        if method == 'valueOf':
            return n
        return Undefined

    # ─────────────────── execute ────────────────────────────────────────────

    def execute(self, source: str):
        from parser import parse
        ast = parse(source)
        env = self.global_env
        # first pass: hoist function declarations
        self._hoist(ast.body, env)
        for node in ast.body:
            self._exec(node, env)

    def _hoist(self, stmts, env):
        for stmt in stmts:
            if isinstance(stmt, N.FunctionDeclaration):
                fn = self._make_function(stmt.name, stmt.params, stmt.body, env)
                env.define(stmt.name, fn)

    def _exec(self, node, env):
        t = type(node)

        if t == N.Program:
            self._hoist(node.body, env)
            for s in node.body:
                self._exec(s, env)

        elif t == N.BlockStatement:
            block_env = Environment(env)
            self._hoist(node.body, block_env)
            for s in node.body:
                self._exec(s, block_env)

        elif t == N.EmptyStatement:
            pass

        elif t == N.ExpressionStatement:
            self._eval(node.expression, env)

        elif t == N.VariableDeclaration:
            for decl in node.declarations:
                val = self._eval(decl.init, env) if decl.init is not None else Undefined
                self._bind_pattern(decl.id, val, env)

        elif t == N.FunctionDeclaration:
            # already hoisted, skip
            pass

        elif t == N.ClassDeclaration:
            cls = self._make_class(node, env)
            env.define(node.name, cls)

        elif t == N.ReturnStatement:
            val = self._eval(node.argument, env) if node.argument else Undefined
            raise JSReturn(val)

        elif t == N.IfStatement:
            cond = js_to_bool(self._eval(node.test, env))
            if cond:
                self._exec(node.consequent, env)
            elif node.alternate:
                self._exec(node.alternate, env)

        elif t == N.SwitchStatement:
            disc = self._eval(node.discriminant, env)
            matched = False
            try:
                for case in node.cases:
                    if not matched:
                        if case.test is None:
                            matched = True
                        else:
                            val = self._eval(case.test, env)
                            if js_strict_eq(disc, val):
                                matched = True
                    if matched:
                        for s in case.consequent:
                            self._exec(s, env)
            except JSBreak:
                pass

        elif t == N.ForStatement:
            loop_env = Environment(env)
            if node.init:
                if isinstance(node.init, N.VariableDeclaration):
                    self._exec(node.init, loop_env)
                else:
                    self._eval(node.init.expression, loop_env)
            try:
                while True:
                    if node.test is not None:
                        cond = js_to_bool(self._eval(node.test, loop_env))
                        if not cond:
                            break
                    try:
                        body_env = Environment(loop_env)
                        self._exec(node.body, body_env)
                    except JSContinue:
                        pass
                    if node.update:
                        self._eval(node.update, loop_env)
            except JSBreak:
                pass

        elif t == N.ForInStatement:
            iterable = self._eval(node.right, env)
            loop_env = Environment(env)
            try:
                if node.of:
                    # for..of
                    items = []
                    if isinstance(iterable, JSArray):
                        items = list(iterable._elements)
                    elif isinstance(iterable, str):
                        items = list(iterable)
                    elif isinstance(iterable, JSObject):
                        items = list(iterable._props.values())
                    for item in items:
                        self._bind_for_var(node.left, item, loop_env)
                        try:
                            self._exec(node.body, Environment(loop_env))
                        except JSContinue:
                            pass
                else:
                    # for..in
                    keys = []
                    if isinstance(iterable, JSObject):
                        keys = iterable.keys()
                    for key in keys:
                        self._bind_for_var(node.left, key, loop_env)
                        try:
                            self._exec(node.body, Environment(loop_env))
                        except JSContinue:
                            pass
            except JSBreak:
                pass

        elif t == N.WhileStatement:
            try:
                while js_to_bool(self._eval(node.test, env)):
                    try:
                        self._exec(node.body, Environment(env))
                    except JSContinue:
                        pass
            except JSBreak:
                pass

        elif t == N.DoWhileStatement:
            try:
                while True:
                    try:
                        self._exec(node.body, Environment(env))
                    except JSContinue:
                        pass
                    if not js_to_bool(self._eval(node.test, env)):
                        break
            except JSBreak:
                pass

        elif t == N.BreakStatement:
            raise JSBreak(node.label)

        elif t == N.ContinueStatement:
            raise JSContinue(node.label)

        elif t == N.ThrowStatement:
            val = self._eval(node.argument, env)
            raise JSThrow(val)

        elif t == N.TryStatement:
            try:
                self._exec(node.block, env)
            except JSThrow as e:
                if node.handler:
                    catch_env = Environment(env)
                    if node.handler.param:
                        self._bind_pattern(node.handler.param, e.value, catch_env)
                    self._exec(node.handler.body, catch_env)
                elif not node.finalizer:
                    raise
            except JSReturn:
                if node.finalizer:
                    self._exec(node.finalizer, env)
                raise
            finally:
                if node.finalizer:
                    self._exec(node.finalizer, env)

    def _bind_for_var(self, left, value, env):
        if isinstance(left, N.VariableDeclaration):
            decl = left.declarations[0]
            self._bind_pattern(decl.id, value, env)
        elif isinstance(left, N.Identifier):
            env.set(left.name, value)

    # ─────────────────── evaluate expressions ───────────────────────────────

    def _eval(self, node, env):
        if node is None:
            return Undefined

        t = type(node)

        if t == N.Literal:
            return node.value

        if t == N.Identifier:
            return env.get(node.name)

        if t == N.TemplateLiteral:
            parts = []
            qi = 0
            for i, expr in enumerate(node.expressions):
                if qi < len(node.quasis):
                    parts.append(node.quasis[qi]); qi += 1
                parts.append(js_to_string(self._eval(expr, env)))
            while qi < len(node.quasis):
                parts.append(node.quasis[qi]); qi += 1
            return ''.join(parts)

        if t == N.ArrayExpression:
            elements = []
            for el in node.elements:
                if el is None:
                    elements.append(Undefined)
                elif isinstance(el, N.SpreadElement):
                    val = self._eval(el.argument, env)
                    if isinstance(val, JSArray):
                        elements.extend(val._elements)
                    elif isinstance(val, str):
                        elements.extend(list(val))
                else:
                    elements.append(self._eval(el, env))
            return JSArray(elements)

        if t == N.ObjectExpression:
            obj = JSObject()
            for prop in node.properties:
                if isinstance(prop, N.SpreadElement):
                    val = self._eval(prop.argument, env)
                    if isinstance(val, JSObject):
                        for k, v in val._props.items():
                            obj.set(k, v)
                    continue
                key = self._eval_prop_key(prop.key, prop.computed, env)
                val = self._eval(prop.value, env)
                obj.set(key, val)
            return obj

        if t == N.FunctionExpression:
            fn = self._make_function(node.name, node.params, node.body, env,
                                     is_arrow=node.is_arrow)
            return fn

        if t == N.UnaryExpression:
            return self._eval_unary(node, env)

        if t == N.UpdateExpression:
            return self._eval_update(node, env)

        if t == N.BinaryExpression:
            return self._eval_binary(node, env)

        if t == N.LogicalExpression:
            return self._eval_logical(node, env)

        if t == N.AssignmentExpression:
            return self._eval_assign(node, env)

        if t == N.ConditionalExpression:
            cond = js_to_bool(self._eval(node.test, env))
            return self._eval(node.consequent if cond else node.alternate, env)

        if t == N.SequenceExpression:
            result = Undefined
            for e in node.expressions:
                result = self._eval(e, env)
            return result

        if t == N.MemberExpression:
            return self._eval_member(node, env)[2]  # (obj, key, value)

        if t == N.CallExpression:
            return self._eval_call(node, env)

        if t == N.NewExpression:
            return self._eval_new(node, env)

        return Undefined

    def _eval_prop_key(self, key, computed, env):
        if computed:
            return js_to_string(self._eval(key, env))
        if isinstance(key, N.Identifier):
            return key.name
        if isinstance(key, N.Literal):
            return js_to_string(key.value)
        return js_to_string(self._eval(key, env))

    def _eval_member(self, node: N.MemberExpression, env):
        """Returns (obj, key_str, value)."""
        obj = self._eval(node.object, env)
        if node.computed:
            key = js_to_string(self._eval(node.property, env))
        else:
            key = node.property.name

        value = self._get_property(obj, key)
        return obj, key, value

    def _get_property(self, obj, key: str):
        if obj is Undefined or obj is None:
            raise JSThrow(f"Cannot read properties of {js_to_string(obj)} (reading '{key}')")

        # String methods
        if isinstance(obj, str):
            if key == 'length':
                return len(obj)
            # return a bound native
            s = obj
            return make_native(key, lambda this, args, s=s, k=key: self._string_method(s, k, args))

        # Number methods
        if isinstance(obj, (int, float)):
            n = obj
            return make_native(key, lambda this, args, n=n, k=key: self._number_method(n, k, args))

        # Bool
        if isinstance(obj, bool):
            return Undefined

        # JSArray
        if isinstance(obj, JSArray):
            if key == 'length':
                return obj.length
            val = obj.get(key)
            if val is Undefined:
                arr = obj
                return make_native(key, lambda this, args, a=arr, k=key: self._array_method(a, k, args, this))
            return val

        # JSObject / JSFunction / JSClass
        if isinstance(obj, JSObject):
            return obj.get(key)

        return Undefined

    def _set_property(self, obj, key: str, value):
        if isinstance(obj, (JSArray, JSObject)):
            obj.set(key, value)

    def _eval_unary(self, node: N.UnaryExpression, env):
        if node.operator == 'typeof':
            # special: don't throw for undefined identifiers
            if isinstance(node.argument, N.Identifier):
                val = env.get(node.argument.name)
            else:
                val = self._eval(node.argument, env)
            return js_typeof(val)

        val = self._eval(node.argument, env)
        op = node.operator
        if op == '!':
            return not js_to_bool(val)
        if op == '-':
            n = js_to_number(val)
            return -n
        if op == '+':
            return js_to_number(val)
        if op == '~':
            return ~int(js_to_number(val))
        if op == 'void':
            return Undefined
        if op == 'delete':
            if isinstance(node.argument, N.MemberExpression):
                obj = self._eval(node.argument.object, env)
                if node.argument.computed:
                    key = js_to_string(self._eval(node.argument.property, env))
                else:
                    key = node.argument.property.name
                if isinstance(obj, JSObject):
                    obj.delete(key)
            return True
        return Undefined

    def _eval_update(self, node: N.UpdateExpression, env):
        arg = node.argument
        old = js_to_number(self._eval(arg, env))
        new = old + 1 if node.operator == '++' else old - 1

        if isinstance(arg, N.Identifier):
            env.set(arg.name, new)
        elif isinstance(arg, N.MemberExpression):
            obj = self._eval(arg.object, env)
            key = (js_to_string(self._eval(arg.property, env)) if arg.computed
                   else arg.property.name)
            self._set_property(obj, key, new)

        return new if node.prefix else old

    def _eval_binary(self, node: N.BinaryExpression, env):
        op = node.operator
        left = self._eval(node.left, env)
        right = self._eval(node.right, env)

        if op == '+':
            if isinstance(left, str) or isinstance(right, str):
                return js_to_string(left) + js_to_string(right)
            return js_to_number(left) + js_to_number(right)
        if op == '-':  return js_to_number(left) - js_to_number(right)
        if op == '*':  return js_to_number(left) * js_to_number(right)
        if op == '/':
            r = js_to_number(right)
            l = js_to_number(left)
            return float('nan') if r == 0 and l == 0 else (
                float('inf') if l > 0 and r == 0 else
                float('-inf') if l < 0 and r == 0 else l / r)
        if op == '%':
            r = js_to_number(right)
            return float('nan') if r == 0 else math.fmod(js_to_number(left), r)
        if op == '**': return js_to_number(left) ** js_to_number(right)
        if op == '===': return js_strict_eq(left, right)
        if op == '!==': return not js_strict_eq(left, right)
        if op == '==':  return js_abstract_eq(left, right)
        if op == '!=':  return not js_abstract_eq(left, right)
        if op == '<':
            if isinstance(left, str) and isinstance(right, str):
                return left < right
            return js_to_number(left) < js_to_number(right)
        if op == '<=':
            if isinstance(left, str) and isinstance(right, str):
                return left <= right
            return js_to_number(left) <= js_to_number(right)
        if op == '>':
            if isinstance(left, str) and isinstance(right, str):
                return left > right
            return js_to_number(left) > js_to_number(right)
        if op == '>=':
            if isinstance(left, str) and isinstance(right, str):
                return left >= right
            return js_to_number(left) >= js_to_number(right)
        if op == 'instanceof':
            if isinstance(right, JSClass):
                return isinstance(left, JSObject) and left.get('__class__') == right
            if isinstance(right, JSFunction):
                return isinstance(left, JSObject)
            return False
        if op == 'in':
            if isinstance(right, JSObject):
                return right.has_own(js_to_string(left))
            return False
        if op == '<<':  return int(js_to_number(left)) << (int(js_to_number(right)) & 31)
        if op == '>>':  return int(js_to_number(left)) >> (int(js_to_number(right)) & 31)
        if op == '>>>':
            l = int(js_to_number(left)) & 0xFFFFFFFF
            r = int(js_to_number(right)) & 31
            return l >> r
        if op == '&':  return int(js_to_number(left)) & int(js_to_number(right))
        if op == '|':  return int(js_to_number(left)) | int(js_to_number(right))
        if op == '^':  return int(js_to_number(left)) ^ int(js_to_number(right))
        return Undefined

    def _eval_logical(self, node: N.LogicalExpression, env):
        left = self._eval(node.left, env)
        if node.operator == '&&':
            return left if not js_to_bool(left) else self._eval(node.right, env)
        if node.operator == '||':
            return left if js_to_bool(left) else self._eval(node.right, env)
        if node.operator == '??':
            return left if (left is not None and left is not Undefined) else self._eval(node.right, env)
        return Undefined

    def _eval_assign(self, node: N.AssignmentExpression, env):
        if isinstance(node.left, N.Identifier):
            name = node.left.name
            old = env.get(name)
            val = self._compute_assign(node.operator, old, node.right, env)
            env.set(name, val)
            return val

        if isinstance(node.left, N.MemberExpression):
            obj = self._eval(node.left.object, env)
            key = (js_to_string(self._eval(node.left.property, env))
                   if node.left.computed else node.left.property.name)
            old = self._get_property(obj, key)
            val = self._compute_assign(node.operator, old, node.right, env)
            self._set_property(obj, key, val)
            return val

        # destructuring assignment
        rval = self._eval(node.right, env)
        self._bind_pattern(node.left, rval, env)
        return rval

    def _compute_assign(self, op: str, old, right_node, env):
        if op == '=':
            return self._eval(right_node, env)
        right = self._eval(right_node, env)
        ops = {
            '+=': lambda a, b: (js_to_string(a) + js_to_string(b)) if isinstance(a, str) or isinstance(b, str) else js_to_number(a) + js_to_number(b),
            '-=': lambda a, b: js_to_number(a) - js_to_number(b),
            '*=': lambda a, b: js_to_number(a) * js_to_number(b),
            '/=': lambda a, b: js_to_number(a) / js_to_number(b) if b else float('nan'),
            '%=': lambda a, b: math.fmod(js_to_number(a), js_to_number(b)),
            '**=': lambda a, b: js_to_number(a) ** js_to_number(b),
            '&&=': lambda a, b: b if js_to_bool(a) else a,
            '||=': lambda a, b: a if js_to_bool(a) else b,
            '??=': lambda a, b: a if (a is not None and a is not Undefined) else b,
        }
        return ops.get(op, lambda a, b: b)(old, right)

    def _eval_call(self, node: N.CallExpression, env):
        # resolve callee and 'this'
        this = Undefined
        callee = None

        if isinstance(node.callee, N.MemberExpression):
            obj = self._eval(node.callee.object, env)
            key = (js_to_string(self._eval(node.callee.property, env))
                   if node.callee.computed else node.callee.property.name)
            callee = self._get_property(obj, key)
            this = obj
        elif isinstance(node.callee, N.Identifier) and node.callee.name == 'super':
            this = env.get('this')
            cls = env.get('__class__')
            if isinstance(cls, JSClass) and cls.superclass:
                callee = cls.superclass
        else:
            callee = self._eval(node.callee, env)

        # build args (handle spread)
        args = []
        for a in node.arguments:
            if isinstance(a, N.SpreadElement):
                val = self._eval(a.argument, env)
                if isinstance(val, JSArray):
                    args.extend(val._elements)
                else:
                    args.append(val)
            else:
                args.append(self._eval(a, env))

        if callee is Undefined or callee is None:
            name = node.callee.name if isinstance(node.callee, N.Identifier) else '?'
            raise JSThrow(f'{name} is not a function')

        return self._call(callee, this, args)

    def _eval_new(self, node: N.NewExpression, env):
        callee = self._eval(node.callee, env)
        args = [self._eval(a, env) for a in node.arguments]

        if isinstance(callee, JSClass):
            return self._new_class(callee, args)

        if isinstance(callee, JSFunction):
            obj = JSObject()
            result = self._call(callee, obj, args)
            return result if isinstance(result, JSObject) else obj

        # native Date
        if callee is Undefined:
            return JSObject()
        # try calling as native
        if hasattr(callee, 'native_fn') and callee.native_fn:
            return callee.native_fn(Undefined, args)

        return JSObject()

    def _call(self, callee, this, args):
        if isinstance(callee, JSFunction):
            if callee.is_native:
                return callee.native_fn(this, args)
            return self.call_function(callee, this, args)
        if callable(callee):
            return callee(this, args)
        raise JSThrow(f'{js_to_string(callee)} is not a function')

    def call_function(self, fn: JSFunction, this, args):
        fn_env = Environment(fn.closure)
        # bind 'this' only for non-arrow
        if not fn.is_arrow:
            fn_env.define('this', this)
        fn_env.define('arguments', JSArray(args))

        # bind params
        param_nodes = fn.params
        for i, param in enumerate(param_nodes):
            val = args[i] if i < len(args) else Undefined
            if isinstance(param, N.Identifier):
                fn_env.define(param.name, val)
            elif isinstance(param, N.AssignmentPattern):
                if val is Undefined:
                    val = self._eval(param.right, fn_env)
                self._bind_pattern(param.left, val, fn_env)
            elif isinstance(param, N.RestElement):
                rest = JSArray(args[i:])
                self._bind_pattern(param.argument, rest, fn_env)
            elif isinstance(param, (N.ArrayPattern, N.ObjectPattern)):
                self._bind_pattern(param, val, fn_env)
            else:
                fn_env.define(str(param), val)

        # hoist inner function declarations
        if isinstance(fn.body, N.BlockStatement):
            self._hoist(fn.body.body, fn_env)

        try:
            self._exec(fn.body, fn_env)
        except JSReturn as r:
            return r.value
        return Undefined

    def _make_function(self, name, params, body, env, is_arrow=False) -> JSFunction:
        return JSFunction(name, params, body, env, self, is_arrow=is_arrow)

    def _make_class(self, node: N.ClassDeclaration, env) -> JSClass:
        superclass = None
        if node.superclass:
            superclass = self._eval(node.superclass, env)

        constructor = None
        methods: dict = {}
        for m in node.methods:
            key = self._eval_prop_key(m.key, False, env)
            fn = self._make_function(key, m.value.params, m.value.body, env)
            if m.kind == 'constructor':
                constructor = fn
            else:
                methods[key] = fn

        cls = JSClass(node.name, superclass, constructor, methods)

        # also put methods on prototype
        proto = JSObject()
        for k, v in methods.items():
            proto.set(k, v)
        cls.set('prototype', proto)

        return cls

    def _new_class(self, cls: JSClass, args) -> JSObject:
        obj = JSObject()
        obj.set('__class__', cls)

        # attach methods
        if isinstance(cls.superclass, JSClass):
            super_obj_prototype = cls.superclass.get('prototype')
            if isinstance(super_obj_prototype, JSObject):
                for k, v in super_obj_prototype._props.items():
                    obj.set(k, v)

        proto = cls.get('prototype')
        if isinstance(proto, JSObject):
            for k, v in proto._props.items():
                obj.set(k, v)

        if cls.constructor:
            self.call_function(cls.constructor, obj, args)
        return obj

    def _bind_pattern(self, pattern, value, env):
        if isinstance(pattern, N.Identifier):
            if env.has(pattern.name) and pattern.name in env._vars:
                env.set_local(pattern.name, value)
            else:
                env.define(pattern.name, value)
            return

        if isinstance(pattern, N.ArrayPattern):
            for i, el in enumerate(pattern.elements):
                if el is None:
                    continue
                if isinstance(el, N.RestElement):
                    rest = Undefined
                    if isinstance(value, JSArray):
                        rest = JSArray(value._elements[i:])
                    self._bind_pattern(el.argument, rest, env)
                    break
                v = Undefined
                if isinstance(value, JSArray):
                    v = value._elements[i] if i < len(value._elements) else Undefined
                elif isinstance(value, str):
                    v = value[i] if i < len(value) else Undefined
                if isinstance(el, N.AssignmentPattern):
                    if v is Undefined:
                        v = self._eval(el.right, env)
                    self._bind_pattern(el.left, v, env)
                else:
                    self._bind_pattern(el, v, env)
            return

        if isinstance(pattern, N.ObjectPattern):
            consumed = set()
            for prop in pattern.properties:
                if isinstance(prop, N.RestElement):
                    rest_obj = JSObject()
                    if isinstance(value, JSObject):
                        for k, v in value._props.items():
                            if k not in consumed:
                                rest_obj.set(k, v)
                    self._bind_pattern(prop.argument, rest_obj, env)
                    continue
                key = self._eval_prop_key(prop.key, prop.computed, env)
                consumed.add(key)
                v = Undefined
                if isinstance(value, JSObject):
                    v = value.get(key)
                if isinstance(prop.value, N.AssignmentPattern):
                    if v is Undefined:
                        v = self._eval(prop.value.right, env)
                    self._bind_pattern(prop.value.left, v, env)
                else:
                    self._bind_pattern(prop.value, v, env)
            return

        if isinstance(pattern, N.AssignmentPattern):
            v = value if value is not Undefined else self._eval(pattern.right, env)
            self._bind_pattern(pattern.left, v, env)
            return
