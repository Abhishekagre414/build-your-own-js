#!/usr/bin/env python3
"""
run_tests.py – Automated test runner for PyJS
Runs all 5 hackathon test cases and reports pass/fail.
"""
import io
sys_stdout_original = None  # set below after sys import

import subprocess
import sys
# Reconfigure stdout to UTF-8 on Windows to handle Unicode symbols
if hasattr(sys.stdout, 'reconfigure'):
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass
import os

TESTS = [
    {
        "id": "TC1",
        "name": "Odd / Even Checker",
        "file": "tests/tc1.js",
        "expected": "7 is Odd",
    },
    {
        "id": "TC2",
        "name": "Triangle Pattern",
        "file": "tests/tc2.js",
        "expected": "*\n**\n***\n****\n*****",
    },
    {
        "id": "TC3",
        "name": "Armstrong Number",
        "file": "tests/tc3.js",
        "expected": "true\nfalse",
    },
    {
        "id": "TC4",
        "name": "Array Reverse",
        "file": "tests/tc4.js",
        "expected": "Original: 1, 2, 3, 4, 5\nReversed: 5, 4, 3, 2, 1",
    },
    {
        "id": "TC5",
        "name": "String Palindrome Check",
        "file": "tests/tc5.js",
        "expected": "racecar is a Palindrome",
    },
]

RESET  = "\033[0m"
GREEN  = "\033[92m"
RED    = "\033[91m"
YELLOW = "\033[93m"
BOLD   = "\033[1m"
CYAN   = "\033[96m"

def run_test(test: dict) -> tuple[bool, str]:
    here = os.path.dirname(os.path.abspath(__file__))
    result = subprocess.run(
        [sys.executable, "jsruntime.py", test["file"]],
        capture_output=True,
        text=True,
        cwd=here,
    )
    actual = result.stdout.rstrip("\r\n")
    expected = test["expected"].rstrip("\r\n")
    return actual == expected, actual


def main():
    print(f"\n{BOLD}{CYAN}{'='*55}")
    print("   PyJS Runtime — Test Suite")
    print(f"{'='*55}{RESET}\n")

    passed = 0
    total = len(TESTS)

    for test in TESTS:
        ok, actual = run_test(test)
        status = f"{GREEN}PASS{RESET}" if ok else f"{RED}FAIL{RESET}"
        mark = "[OK]" if ok else "[!!]"
        print(f"  {BOLD}[{test['id']}]{RESET} {test['name']:<30} {mark} {status}")
        if not ok:
            print(f"        {YELLOW}Expected:{RESET}  {test['expected']!r}")
            print(f"        {RED}Got:     {RESET}  {actual!r}")
        if ok:
            passed += 1

    score = passed * 20
    print(f"\n{BOLD}{CYAN}{'='*55}{RESET}")
    print(f"  Results: {passed}/{total} tests passed  |  Score: {score}/100")
    print(f"{BOLD}{CYAN}{'='*55}{RESET}\n")

    sys.exit(0 if passed == total else 1)


if __name__ == "__main__":
    main()
