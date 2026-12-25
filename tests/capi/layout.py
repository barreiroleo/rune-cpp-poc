"""Asserts in C the struct layouts that rustc gives the same definitions."""

import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools" / "bindgen"))
from c_header import RESERVED, struct_name  # noqa: E402
from rust_abi import Struct, structs  # noqa: E402

RUST_PRELUDE = "#![allow(dead_code)]\nuse std::ffi::c_void;\nuse std::mem::{align_of, offset_of, size_of};\n"


def _rust_report(struct: Struct) -> str:
    """A Rust statement that prints the C assertions for one struct."""
    c, rust = struct_name(struct.name), struct.name
    lines = [
        f'println!("_Static_assert(sizeof({c}) == {{}}, \\"{c} size\\");", size_of::<{rust}>());',
        f'println!("_Static_assert(_Alignof({c}) == {{}}, \\"{c} alignment\\");", align_of::<{rust}>());',
    ]
    for name, _ in struct.fields:
        member = f"{name}_" if name in RESERVED else name
        text = f'_Static_assert(offsetof({c}, {member}) == {{}}, \\"{c}.{member}\\");'
        lines.append(f'println!("{text}", offset_of!({rust}, {name}));')
    return "\n".join(lines)


def _definition(struct: Struct) -> str:
    fields = ", ".join(f"{name}: {kind}" for name, kind in struct.fields)
    return f"#[repr(C)] struct {struct.name} {{ {fields} }}"


def write_assertions(checkout: Path, work: Path) -> tuple[Path, int]:
    """Runs a Rust program that prints the assertions, and returns the C file and the struct count."""
    source = checkout / "native" / "rune-capi" / "src"
    found = [s for name in ("lib.rs", "generated.rs") for s in structs((source / name).read_text())]
    body = "\n".join(map(_rust_report, found))
    program = work / "layout.rs"
    program.write_text(RUST_PRELUDE + "\n".join(map(_definition, found)) + f"\nfn main() {{\n{body}\n}}\n")
    subprocess.run(["rustc", "--edition=2024", "-o", work / "layout", program], check=True)
    printed = subprocess.run([work / "layout"], check=True, capture_output=True, text=True).stdout
    output = work / "layout.c"
    output.write_text(f'#include "rune_capi.h"\n{printed}')
    return output, len(found)
