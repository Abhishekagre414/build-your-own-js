"""
JavaScript AST Nodes
All nodes are plain Python dataclasses for speed.
"""

from dataclasses import dataclass, field
from typing import Any, Optional


# ─────────────────────────── Statements ────────────────────────────

@dataclass
class Program:
    body: list

@dataclass
class BlockStatement:
    body: list

@dataclass
class ExpressionStatement:
    expression: Any

@dataclass
class VariableDeclaration:
    kind: str          # 'let' | 'const' | 'var'
    declarations: list # list of VariableDeclarator

@dataclass
class VariableDeclarator:
    id: Any            # Identifier | ArrayPattern | ObjectPattern
    init: Any          # expression or None

@dataclass
class FunctionDeclaration:
    name: str
    params: list
    body: Any          # BlockStatement
    is_arrow: bool = False

@dataclass
class ReturnStatement:
    argument: Any

@dataclass
class IfStatement:
    test: Any
    consequent: Any
    alternate: Any

@dataclass
class SwitchStatement:
    discriminant: Any
    cases: list

@dataclass
class SwitchCase:
    test: Any          # None = default
    consequent: list

@dataclass
class ForStatement:
    init: Any
    test: Any
    update: Any
    body: Any

@dataclass
class ForInStatement:
    left: Any
    right: Any
    body: Any
    of: bool = False   # True = for..of, False = for..in

@dataclass
class WhileStatement:
    test: Any
    body: Any

@dataclass
class DoWhileStatement:
    body: Any
    test: Any

@dataclass
class BreakStatement:
    label: str = None

@dataclass
class ContinueStatement:
    label: str = None

@dataclass
class ThrowStatement:
    argument: Any

@dataclass
class TryStatement:
    block: Any
    handler: Any       # CatchClause or None
    finalizer: Any     # BlockStatement or None

@dataclass
class CatchClause:
    param: Any
    body: Any

@dataclass
class ClassDeclaration:
    name: str
    superclass: Any
    methods: list

@dataclass
class MethodDefinition:
    key: Any
    value: Any
    kind: str          # 'constructor' | 'method' | 'get' | 'set'
    is_static: bool = False

@dataclass
class EmptyStatement:
    pass

# ─────────────────────────── Expressions ───────────────────────────

@dataclass
class Identifier:
    name: str

@dataclass
class Literal:
    value: Any         # int | float | str | bool | None

@dataclass
class TemplateLiteral:
    quasis: list       # string parts
    expressions: list  # interpolated expressions

@dataclass
class AssignmentExpression:
    operator: str
    left: Any
    right: Any

@dataclass
class BinaryExpression:
    operator: str
    left: Any
    right: Any

@dataclass
class LogicalExpression:
    operator: str      # && || ??
    left: Any
    right: Any

@dataclass
class UnaryExpression:
    operator: str
    argument: Any
    prefix: bool = True

@dataclass
class UpdateExpression:
    operator: str      # ++ or --
    argument: Any
    prefix: bool

@dataclass
class ConditionalExpression:
    test: Any
    consequent: Any
    alternate: Any

@dataclass
class CallExpression:
    callee: Any
    arguments: list

@dataclass
class NewExpression:
    callee: Any
    arguments: list

@dataclass
class MemberExpression:
    object: Any
    property: Any
    computed: bool     # true = obj[expr], false = obj.prop

@dataclass
class FunctionExpression:
    name: Optional[str]
    params: list
    body: Any
    is_arrow: bool = False

@dataclass
class ArrayExpression:
    elements: list

@dataclass
class ObjectExpression:
    properties: list

@dataclass
class Property:
    key: Any
    value: Any
    computed: bool = False
    shorthand: bool = False
    method: bool = False
    kind: str = 'init'  # 'init' | 'get' | 'set'

@dataclass
class SpreadElement:
    argument: Any

@dataclass
class RestElement:
    argument: Any

@dataclass
class SequenceExpression:
    expressions: list

@dataclass
class TaggedTemplateExpression:
    tag: Any
    quasi: Any

# ─────────────────────── Destructuring Patterns ─────────────────────

@dataclass
class ArrayPattern:
    elements: list     # may contain None for holes

@dataclass
class ObjectPattern:
    properties: list   # Property nodes

@dataclass
class AssignmentPattern:
    left: Any
    right: Any
