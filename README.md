# PyJS — Build Your Own JavaScript Runtime 🚀

A fully featured **JavaScript runtime built in pure Python** — no Node.js, no V8, no JS transpiler. Every character of JavaScript is parsed, compiled to an AST, and evaluated by hand-written Python code.

Built for **Thunder Hackathon 2.0 — "Build Your Own JavaScript"**.

---

## 🏗️ Architecture

```
Source Code  ──►  Lexer  ──►  Token Stream  ──►  Parser  ──►  AST  ──►  Interpreter  ──►  Output
                (lexer.py)                    (parser.py)          (interpreter.py)
```

| File | Role |
|------|------|
| `lexer.py` | Tokenises raw JS source into a flat token stream |
| `ast_nodes.py` | Dataclass definitions for every AST node type |
| `parser.py` | Recursive-descent parser — produces a full AST |
| `runtime.py` | Runtime objects: `JSObject`, `JSArray`, `JSFunction`, `JSDate`, helpers |
| `interpreter.py` | Tree-walking evaluator — executes the AST |
| `jsruntime.py` | CLI entry point |
| `run_tests.py` | Automated test runner |

---

## ⚡ Quick Start

**Requirements:** Python 3.9+ (zero external dependencies — pure stdlib)

### Run a JavaScript file
```bash
python jsruntime.py path/to/script.js
```

### Run inline JavaScript
```bash
python jsruntime.py -e "console.log('Hello, World!')"
```

### Pipe JavaScript via stdin
```bash
echo "console.log(42)" | python jsruntime.py
```

### Interactive REPL
```bash
python jsruntime.py
# js> let x = 10
# js> console.log(x * 2)
# 20
```

### Run the hackathon test suite
```bash
python run_tests.py
```

---

## ✅ Test Results

All 5 hackathon test cases pass with 100/100 score:

| TC | Test Case | Expected | Status |
|----|-----------|----------|--------|
| TC-1 | Odd / Even Checker | `7 is Odd` | ✅ PASS |
| TC-2 | Triangle Pattern | `* ** *** **** *****` | ✅ PASS |
| TC-3 | Armstrong Number | `true` / `false` | ✅ PASS |
| TC-4 | Array Reverse | `Original: 1,2,3,4,5 / Reversed: 5,4,3,2,1` | ✅ PASS |
| TC-5 | String Palindrome | `racecar is a Palindrome` | ✅ PASS |

---

## 🔧 Supported JavaScript Features

### Variables & Types
- `let`, `const`, `var` declarations
- Primitive types: `number`, `string`, `boolean`, `null`, `undefined`
- Reference types: `object`, `array`, `function`
- Destructuring: array `[a, b] = ...` and object `{x, y} = ...`
- Default parameter values, rest `...args`, spread `...arr`

### Operators
- Arithmetic: `+  -  *  /  %  **`
- Comparison: `==  !=  ===  !==  <  <=  >  >=`
- Logical: `&&  ||  ??`  (short-circuit, nullish coalescing)
- Assignment: `=  +=  -=  *=  /=  %=  **=  &&=  ||=  ??=`
- Bitwise: `&  |  ^  ~  <<  >>  >>>`
- `typeof`, `instanceof`, `in`, `delete`, `void`
- Ternary `?:`, optional chaining `?.`

### Control Flow
- `if / else if / else`
- `switch / case / default` (with fall-through and break)
- `for`, `while`, `do...while`
- `for...of`, `for...in`
- `break`, `continue`
- `try / catch / finally`, `throw`

### Functions
- Function declarations (hoisted), function expressions
- Arrow functions `=>` (concise and block body)
- Closures, higher-order functions, callback functions
- `arguments` object

### Arrays
`push`, `pop`, `shift`, `unshift`, `splice`, `slice`, `concat`,
`join`, `reverse`, `sort`, `indexOf`, `lastIndexOf`, `includes`,
`find`, `findIndex`, `map`, `filter`, `reduce`, `reduceRight`,
`forEach`, `some`, `every`, `flat`, `flatMap`, `fill`, `at`, `entries`

### Strings
`length`, `charAt`, `charCodeAt`, `indexOf`, `lastIndexOf`, `includes`,
`startsWith`, `endsWith`, `slice`, `substring`, `substr`, `toUpperCase`,
`toLowerCase`, `trim`, `trimStart`, `trimEnd`, `split`, `replace`,
`replaceAll`, `repeat`, `padStart`, `padEnd`, `at`, `concat`, `match`

### Objects
- Object literals, shorthand properties, computed keys, method shorthand
- Spread `{...obj}`, `Object.keys/values/entries/assign/create/freeze/fromEntries`
- Class declarations with `constructor`, methods, `extends`, `super`

### Built-ins
- `Math` (full: `floor`, `ceil`, `round`, `sqrt`, `pow`, `random`, `abs`, `sin/cos/tan`, `log`, `max/min`, …)
- `Date` (`getFullYear`, `getMonth`, `getDate`, `getTime`, `toISOString`, …)
- `JSON.stringify` / `JSON.parse`
- `parseInt`, `parseFloat`, `isNaN`, `isFinite`
- `String()`, `Number()`, `Boolean()`, `Array.isArray()`, `Array.from()`
- Template literals with `${}` interpolation

---

## 🎯 Innovation Highlights

1. **Hand-rolled Lexer** — Zero regex for the core tokenisation loop; direct character-by-character scanning with look-ahead for multi-char operators.

2. **Pratt-style Recursive-Descent Parser** — 19 precedence levels, full left-to-right associativity, right-associativity for `**`, proper ASI (automatic semicolon insertion).

3. **Lexical Scoping with Closures** — Each function call creates a new `Environment` that chains to its closure, faithfully replicating JS's scope chain.

4. **Value Semantics** — Python `None` → JS `null`, custom `_Undefined` singleton → JS `undefined`, Python `bool` correctly subclasses before `int` in all type checks.

5. **Prototype-style Dispatch** — String/Array/Number method calls are dynamically dispatched without boxing values, keeping performance tight.

---

## 📄 License
MIT
