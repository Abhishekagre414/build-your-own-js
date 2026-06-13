"""
JavaScript Runtime Objects
JSObject, JSArray, JSFunction, JSError and built-in globals.
"""

import math
import time
import random
from typing import Any, Callable


# ─────────────────────────── Sentinel values ─────────────────────────────────

class _Undefined:
    _instance = None
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    def __repr__(self): return 'undefined'
    def __bool__(self): return False
    def __str__(self): return 'undefined'

Undefined = _Undefined()


# ─────────────────────────── JS Object ───────────────────────────────────────

class JSObject:
    def __init__(self, proto=None):
        self.__dict__['_props'] = {}
        self.__dict__['_proto'] = proto

    def get(self, key: str):
        key = str(key)
        if key in self._props:
            return self._props[key]
        if self._proto is not None:
            return self._proto.get(key)
        return Undefined

    def set(self, key: str, value):
        self._props[str(key)] = value

    def has_own(self, key: str):
        return str(key) in self._props

    def delete(self, key: str):
        self._props.pop(str(key), None)

    def keys(self):
        return list(self._props.keys())

    def __repr__(self):
        items = ', '.join(f'{k}: {js_repr(v)}' for k, v in self._props.items())
        return '{' + items + '}'


# ─────────────────────────── JS Array ────────────────────────────────────────

class JSArray(JSObject):
    def __init__(self, elements=None):
        super().__init__()
        self.__dict__['_elements'] = list(elements) if elements else []

    @property
    def length(self):
        return len(self._elements)

    def get(self, key):
        if key == 'length':
            return self.length
        try:
            idx = int(key)
            if 0 <= idx < len(self._elements):
                return self._elements[idx]
            return Undefined
        except (ValueError, TypeError):
            pass
        return super().get(key)

    def set(self, key, value):
        if key == 'length':
            n = int(value)
            if n < len(self._elements):
                self._elements[n:] = []
            else:
                self._elements.extend([Undefined] * (n - len(self._elements)))
            return
        try:
            idx = int(key)
            if idx >= 0:
                while idx >= len(self._elements):
                    self._elements.append(Undefined)
                self._elements[idx] = value
                return
        except (ValueError, TypeError):
            pass
        super().set(key, value)

    def __repr__(self):
        return '[' + ', '.join(js_repr(e) for e in self._elements) + ']'


# ─────────────────────────── JS Function ─────────────────────────────────────

class JSFunction(JSObject):
    def __init__(self, name, params, body, closure, interpreter,
                 is_arrow=False, is_native=False, native_fn=None):
        super().__init__()
        self.name = name or ''
        self.params = params
        self.body = body
        self.closure = closure
        self.interpreter = interpreter
        self.is_arrow = is_arrow
        self.is_native = is_native
        self.native_fn = native_fn
        self._props['prototype'] = JSObject()

    def __repr__(self):
        return f'[Function: {self.name or "anonymous"}]'

    def __call__(self, this, args):
        if self.is_native:
            return self.native_fn(this, args)
        return self.interpreter.call_function(self, this, args)


# ─────────────────────────── JS Class ────────────────────────────────────────

class JSClass(JSObject):
    def __init__(self, name, superclass, constructor, methods):
        super().__init__()
        self.class_name = name
        self.superclass = superclass
        self.constructor = constructor
        self.methods = methods  # dict name -> JSFunction

    def __repr__(self):
        return f'[class {self.class_name}]'


# ─────────────────────────── JS Error ────────────────────────────────────────

class JSError(Exception):
    def __init__(self, value):
        self.value = value
        super().__init__(str(value))


class JSThrow(Exception):
    """Signal: throw statement."""
    def __init__(self, value):
        self.value = value


class JSReturn(Exception):
    def __init__(self, value):
        self.value = value


class JSBreak(Exception):
    def __init__(self, label=None):
        self.label = label


class JSContinue(Exception):
    def __init__(self, label=None):
        self.label = label


# ─────────────────────────── Helpers ─────────────────────────────────────────

def js_typeof(val):
    if val is Undefined or val is None:
        return 'undefined' if val is Undefined else 'object'
    if isinstance(val, bool):
        return 'boolean'
    if isinstance(val, (int, float)):
        return 'number'
    if isinstance(val, str):
        return 'string'
    if isinstance(val, JSFunction):
        return 'function'
    return 'object'


def js_to_number(val) -> float:
    if val is Undefined:
        return float('nan')
    if val is None:
        return 0.0
    if isinstance(val, bool):
        return 1.0 if val else 0.0
    if isinstance(val, (int, float)):
        return float(val)
    if isinstance(val, str):
        s = val.strip()
        if s == '':
            return 0.0
        try:
            if s.startswith('0x') or s.startswith('0X'):
                return float(int(s, 16))
            return float(s)
        except ValueError:
            return float('nan')
    return float('nan')


def js_to_string(val) -> str:
    if val is Undefined:
        return 'undefined'
    if val is None:
        return 'null'
    if isinstance(val, bool):
        return 'true' if val else 'false'
    if isinstance(val, float):
        if math.isnan(val):
            return 'NaN'
        if math.isinf(val):
            return 'Infinity' if val > 0 else '-Infinity'
        if val == int(val) and not math.isnan(val):
            return str(int(val))
        return repr(val)
    if isinstance(val, int):
        return str(val)
    if isinstance(val, str):
        return val
    if isinstance(val, JSArray):
        return ','.join(js_to_string(e) for e in val._elements)
    if isinstance(val, JSObject):
        return '[object Object]'
    return str(val)


def js_to_bool(val) -> bool:
    if val is Undefined or val is None:
        return False
    if isinstance(val, bool):
        return val
    if isinstance(val, (int, float)):
        return val != 0 and not math.isnan(val)
    if isinstance(val, str):
        return val != ''
    return True  # objects/arrays are truthy


def js_repr(val) -> str:
    """Representation for console.log."""
    if val is Undefined:
        return 'undefined'
    if val is None:
        return 'null'
    if isinstance(val, bool):
        return 'true' if val else 'false'
    if isinstance(val, float):
        if math.isnan(val):
            return 'NaN'
        if math.isinf(val):
            return 'Infinity' if val > 0 else '-Infinity'
        if val == int(val):
            return str(int(val))
        return repr(val)
    if isinstance(val, int):
        return str(val)
    if isinstance(val, str):
        return val
    if isinstance(val, JSArray):
        return '[ ' + ', '.join(js_repr(e) for e in val._elements) + ' ]'
    if isinstance(val, JSObject):
        items = ', '.join(f'{k}: {js_repr(v)}' for k, v in val._props.items()
                         if not isinstance(v, JSFunction))
        return '{ ' + items + ' }'
    return str(val)


def js_strict_eq(a, b) -> bool:
    """==="""
    if type(a) != type(b):
        # int/float interop
        if isinstance(a, (int, float)) and isinstance(b, (int, float)):
            return float(a) == float(b)
        return False
    if isinstance(a, float) and math.isnan(a):
        return False
    return a == b


def js_abstract_eq(a, b) -> bool:
    """=="""
    if js_strict_eq(a, b):
        return True
    # null == undefined
    if (a is None and b is Undefined) or (a is Undefined and b is None):
        return True
    # number coercion
    if isinstance(a, (int, float)) and isinstance(b, str):
        return float(a) == js_to_number(b)
    if isinstance(b, (int, float)) and isinstance(a, str):
        return js_to_number(a) == float(b)
    if isinstance(a, bool):
        return js_abstract_eq(1 if a else 0, b)
    if isinstance(b, bool):
        return js_abstract_eq(a, 1 if b else 0)
    return False


def make_native(name, fn) -> JSFunction:
    f = JSFunction(name, [], None, None, None, is_native=True, native_fn=fn)
    return f


# ─────────────────────────── Math Object ─────────────────────────────────────

def _make_math() -> JSObject:
    m = JSObject()
    m.set('PI', math.pi)
    m.set('E', math.e)
    m.set('LN2', math.log(2))
    m.set('LN10', math.log(10))
    m.set('LOG2E', math.log2(math.e))
    m.set('LOG10E', math.log10(math.e))
    m.set('SQRT2', math.sqrt(2))
    m.set('SQRT1_2', math.sqrt(0.5))
    m.set('Infinity', float('inf'))
    m.set('NaN', float('nan'))

    def _n(name, fn):
        m.set(name, make_native(name, lambda this, args: fn(args)))

    _n('abs',   lambda a: abs(js_to_number(a[0])) if a else float('nan'))
    _n('ceil',  lambda a: float(math.ceil(js_to_number(a[0]))) if a else float('nan'))
    _n('floor', lambda a: float(math.floor(js_to_number(a[0]))) if a else float('nan'))
    _n('round', lambda a: float(round(js_to_number(a[0]))) if a else float('nan'))
    _n('sqrt',  lambda a: math.sqrt(js_to_number(a[0])) if a else float('nan'))
    _n('cbrt',  lambda a: js_to_number(a[0]) ** (1/3) if a else float('nan'))
    _n('pow',   lambda a: js_to_number(a[0]) ** js_to_number(a[1]) if len(a) >= 2 else float('nan'))
    _n('log',   lambda a: math.log(js_to_number(a[0])) if a else float('nan'))
    _n('log2',  lambda a: math.log2(js_to_number(a[0])) if a else float('nan'))
    _n('log10', lambda a: math.log10(js_to_number(a[0])) if a else float('nan'))
    _n('exp',   lambda a: math.exp(js_to_number(a[0])) if a else float('nan'))
    _n('sin',   lambda a: math.sin(js_to_number(a[0])) if a else float('nan'))
    _n('cos',   lambda a: math.cos(js_to_number(a[0])) if a else float('nan'))
    _n('tan',   lambda a: math.tan(js_to_number(a[0])) if a else float('nan'))
    _n('asin',  lambda a: math.asin(js_to_number(a[0])) if a else float('nan'))
    _n('acos',  lambda a: math.acos(js_to_number(a[0])) if a else float('nan'))
    _n('atan',  lambda a: math.atan(js_to_number(a[0])) if a else float('nan'))
    _n('atan2', lambda a: math.atan2(js_to_number(a[0]), js_to_number(a[1])) if len(a) >= 2 else float('nan'))
    _n('hypot', lambda a: math.hypot(*(js_to_number(x) for x in a)))
    _n('trunc', lambda a: math.trunc(js_to_number(a[0])) if a else float('nan'))
    _n('sign',  lambda a: (1 if js_to_number(a[0]) > 0 else (-1 if js_to_number(a[0]) < 0 else 0)) if a else float('nan'))
    _n('random', lambda a: random.random())
    _n('max',   lambda a: (max(js_to_number(x) for x in a) if a else float('-inf')))
    _n('min',   lambda a: (min(js_to_number(x) for x in a) if a else float('inf')))
    _n('clz32', lambda a: (32 - int(js_to_number(a[0])).bit_length()) if a else 32)
    _n('imul',  lambda a: int(js_to_number(a[0])) * int(js_to_number(a[1])) if len(a) >= 2 else 0)
    return m


# ─────────────────────────── Date Object ─────────────────────────────────────

class JSDate(JSObject):
    def __init__(self, ts_ms=None):
        super().__init__()
        if ts_ms is None:
            self._ts = time.time() * 1000
        else:
            self._ts = ts_ms

    def _dt(self):
        import datetime
        return datetime.datetime.fromtimestamp(self._ts / 1000)

    def get(self, key):
        import datetime
        dt = self._dt()
        methods = {
            'getFullYear': make_native('getFullYear', lambda t, a: dt.year),
            'getMonth': make_native('getMonth', lambda t, a: dt.month - 1),
            'getDate': make_native('getDate', lambda t, a: dt.day),
            'getDay': make_native('getDay', lambda t, a: dt.weekday()),
            'getHours': make_native('getHours', lambda t, a: dt.hour),
            'getMinutes': make_native('getMinutes', lambda t, a: dt.minute),
            'getSeconds': make_native('getSeconds', lambda t, a: dt.second),
            'getMilliseconds': make_native('getMilliseconds', lambda t, a: dt.microsecond // 1000),
            'getTime': make_native('getTime', lambda t, a: self._ts),
            'toISOString': make_native('toISOString', lambda t, a: dt.isoformat() + 'Z'),
            'toLocaleDateString': make_native('toLocaleDateString', lambda t, a: dt.strftime('%m/%d/%Y')),
            'toLocaleString': make_native('toLocaleString', lambda t, a: str(dt)),
            'toString': make_native('toString', lambda t, a: str(dt)),
            'valueOf': make_native('valueOf', lambda t, a: self._ts),
        }
        return methods.get(key, Undefined)
