#!/usr/bin/env python3
"""
jsruntime.py – Entry point for the PyJS JavaScript Runtime
============================================================
Usage:
    python jsruntime.py <file.js>          # run a .js file
    python jsruntime.py -e "console.log(1)"  # run inline JS
    echo "console.log(1)" | python jsruntime.py  # read from stdin
    python jsruntime.py                    # REPL mode
"""

import sys
import os

# Ensure our packages are importable when called from any directory
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from interpreter import Interpreter
from runtime import JSThrow, js_to_string


def run(source: str, filename: str = '<input>'):
    """Execute JS source and print output to stdout."""
    interp = Interpreter()
    try:
        interp.execute(source)
    except JSThrow as e:
        print(f"Uncaught: {js_to_string(e.value)}", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"Runtime error: {e}", file=sys.stderr)
        sys.exit(1)


def repl():
    """Interactive Read-Eval-Print Loop."""
    interp = Interpreter()
    print("PyJS Runtime v1.0  (type .exit to quit)")
    while True:
        try:
            line = input("js> ")
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if line.strip() in ('.exit', '.quit', 'exit', 'quit'):
            break
        if not line.strip():
            continue
        try:
            interp.execute(line)
        except JSThrow as e:
            print(f"Uncaught: {js_to_string(e.value)}")
        except Exception as e:
            print(f"Error: {e}")


def main():
    args = sys.argv[1:]

    # -e / --eval flag
    if args and args[0] in ('-e', '--eval'):
        if len(args) < 2:
            print("Error: -e requires a JavaScript expression", file=sys.stderr)
            sys.exit(1)
        run(' '.join(args[1:]), '<cmdline>')
        return

    # file argument
    if args:
        filepath = args[0]
        if not os.path.isfile(filepath):
            print(f"Error: file not found: {filepath}", file=sys.stderr)
            sys.exit(1)
        with open(filepath, 'r', encoding='utf-8') as f:
            source = f.read()
        run(source, filepath)
        return

    # stdin (piped input)
    if not sys.stdin.isatty():
        source = sys.stdin.read()
        run(source, '<stdin>')
        return

    # interactive REPL
    repl()


if __name__ == '__main__':
    main()
