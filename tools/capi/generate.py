#!/usr/bin/env python3
"""Generates rune_capi.h from a rune-dotnet checkout.

It reads the generated Rust rather than rustdoc because that Rust is what gets linked, and because
it avoids maintaining a fork of rune-dotnet's own generator.
"""

import argparse
import sys
from pathlib import Path

from c_header import Header
from rust_abi import AbiError, callback_uses, functions, structs


def generate(checkout: Path) -> tuple[str, str]:
    """The header, and a one-line summary of what it declares."""
    source = checkout / "native" / "rune-capi" / "src"
    handwritten = (source / "lib.rs").read_text()
    generated = (source / "generated.rs").read_text()
    exports = functions(handwritten) + functions(generated)
    records = structs(handwritten) + structs(generated)
    uses = callback_uses(generated, exports)
    commit = (checkout / "RUNE_COMMIT").read_text().strip()
    summary = f"{len(exports)} functions, {len(records)} structs, {len(uses)} handler parameters"
    return Header(records).render(exports, uses, commit), summary


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path, help="root of the rune-dotnet checkout")
    parser.add_argument("output", type=Path, help="header to write")
    args = parser.parse_args()
    try:
        header, summary = generate(args.checkout)
    except AbiError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(header)
    print(f"{args.output}: {summary}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
