#!/usr/bin/env python3
"""Checks that the generated files are up to date, and rune_capi.h against the Rust sources, the C# declarations and the built library."""

import argparse
import re
import subprocess
import sys
from pathlib import Path

from layout import write_assertions
from signatures import differences

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools" / "bindgen"))
from generate import generate  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
INCLUDE = ROOT / "include" / "rune"
WARNINGS = ["-Wall", "-Wextra", "-Wpedantic", "-Werror"]
COMPILERS = [
    ["gcc", "-std=c11"],
    ["clang", "-std=c11"],
    ["g++", "-std=c++23", "-x", "c++"],
    ["clang++", "-std=c++23", "-x", "c++"],
    ["clang++", "-std=c++23", "-stdlib=libc++", "-x", "c++"],
]


def compiles(command: list[str], source: Path) -> bool:
    arguments = [*command, *WARNINGS, f"-I{INCLUDE}", "-fsyntax-only", str(source)]
    return subprocess.run(arguments).returncode == 0


def missing_symbols(header: str, library: Path) -> set[str]:
    """Functions declared for Linux that the library does not define."""
    linux = re.sub(r"^#if defined\(__APPLE__\)\n.*?^#endif$", "", header, flags=re.MULTILINE | re.DOTALL)
    declared = set(re.findall(r"^\S.*?[ *](rune_\w+)\(.*\);$", linux, re.MULTILINE))
    table = subprocess.run(["nm", "--defined-only", library], capture_output=True, text=True).stdout
    return declared ^ set(re.findall(r" T (rune_\w+)$", table, re.MULTILINE))


def report(name: str, passed: bool, detail: str = "") -> bool:
    print(f"{'ok  ' if passed else 'FAIL'} {name}{': ' if detail else ''}{detail}")
    return passed


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path, help="root of the rune-dotnet checkout")
    parser.add_argument("library", type=Path, help="librune_capi.a built from that checkout on Linux")
    parser.add_argument("work", type=Path, help="directory for temporary files")
    args = parser.parse_args()
    args.work.mkdir(parents=True, exist_ok=True)

    header = (INCLUDE / "rune_capi.h").read_text()
    files, _ = generate(args.checkout)
    results = [report(f"{name} is up to date", (ROOT / name).read_text() == text) for name, text in files.items()]

    include_only = args.work / "include.c"
    include_only.write_text('#include "rune_capi.h"\n')
    results += [report(" ".join(c), compiles(c, include_only)) for c in COMPILERS]

    assertions, count = write_assertions(args.checkout, args.work)
    results.append(report("struct layouts match rustc", compiles(COMPILERS[0], assertions), f"{count} structs"))

    compared, wrong = differences(header, args.checkout)
    results.append(report("signatures match C#", not wrong, "\n".join([f"{compared} functions", *wrong[:20]])))

    missing = missing_symbols(header, args.library)
    results.append(report("symbols match the library", not missing, ", ".join(sorted(missing)[:20])))
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
