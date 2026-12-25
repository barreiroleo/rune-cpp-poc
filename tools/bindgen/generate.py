#!/usr/bin/env python3
"""Generates the C header and the generated part of the C++ API from a rune-dotnet checkout.

It reads the generated Rust rather than rustdoc because that Rust is what gets linked, and because
it avoids maintaining a fork of rune-dotnet's own generator.
"""

import argparse
import re
import sys
from pathlib import Path

import cpp_api
import el_methods
from c_header import Header
from rust_abi import AbiError, callback_uses, functions, structs

ROOT = Path(__file__).resolve().parents[2]


def generate(checkout: Path) -> tuple[dict[str, str], str]:
    """The generated files by their path in the repository, and a summary."""
    source = checkout / "native" / "rune-capi" / "src"
    handwritten = (source / "lib.rs").read_text()
    generated = (source / "generated.rs").read_text()
    exports = functions(handwritten) + functions(generated)
    mirrors = structs(handwritten) + structs(generated)
    uses = callback_uses(generated, exports)
    commit = (checkout / "RUNE_COMMIT").read_text().strip()
    index = (checkout / "rune" / "docs" / "api-index.md").read_text()
    records = {path: name for name, path in re.findall(r"^impl From<(R_\w+)> for ([\w:]+) ", generated, re.MULTILINE)}
    el = el_methods.read(generated, index, exports)
    constants, methods = cpp_api.constants(exports, records), cpp_api.methods(el)
    files = {
        "include/rune/rune_capi.h": Header(mirrors).render(exports, uses, commit),
        "include/rune/types.hpp": cpp_api.types(el_methods.enums(generated), records, constants + methods),
        "include/rune/constants.hpp": constants,
        "include/rune/el_methods.inc": methods,
        "src/el_callbacks.cpp": cpp_api.callbacks(el),
        "docs/el-coverage.md": cpp_api.coverage(el),
    }
    summary = (f"{len(exports)} C functions, {len(mirrors)} structs, {len(el.methods)} El methods, "
               f"{len(el.skipped)} El functions skipped")
    return files, summary


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path, help="root of the rune-dotnet checkout, with Rune in rune/")
    args = parser.parse_args()
    try:
        files, summary = generate(args.checkout)
    except AbiError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    for name, content in files.items():
        path = ROOT / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
    print(summary)
    return 0


if __name__ == "__main__":
    sys.exit(main())
