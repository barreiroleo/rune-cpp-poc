"""Compares the header's signatures with the C# declarations that rune-dotnet ships."""

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools" / "bindgen"))
from rust_abi import split_top  # noqa: E402

# Types that travel the same way in a call share a class.
C_KINDS = {
    "void": "void", "bool": "i8", "uint8_t": "i8", "int8_t": "i8", "uint16_t": "i16", "int16_t": "i16",
    "uint32_t": "i32", "int32_t": "i32", "uint64_t": "i64", "int64_t": "i64",
    "size_t": "word", "ptrdiff_t": "word", "float": "f32", "double": "f64",
}
CS_KINDS = {
    "void": "void", "bool": "i8", "byte": "i8", "sbyte": "i8", "ushort": "i16", "short": "i16", "char": "i16",
    "uint": "i32", "int": "i32", "ulong": "i64", "long": "i64", "nint": "word", "nuint": "word",
    "float": "f32", "double": "f64", "Utf8Ref": "utf8", "global::System.Text.Rune": "i32",
}
_C = re.compile(r"^(\S.*?[ *])(rune_\w+)\((.*)\);$", re.MULTILINE)
_CS = re.compile(r"\[DllImport\([^]]*\)\]([^;]*?)extern (?:unsafe )?([^;]+?) (rune_\w+?)(?:__)?\(([^;]*)\);")


def _c_kind(declaration: str) -> str:
    if "*" in declaration:
        return "word"
    name = declaration.split()[0]
    return C_KINDS.get(name) or name.removeprefix("rune_").removesuffix("_t")


def _cs_kind(declaration: str, enums: set[str]) -> str:
    if "*" in declaration:
        return "word"
    if declaration in CS_KINDS:
        return CS_KINDS[declaration]
    name = declaration.removeprefix("global::Rune.")
    return "i32" if name in enums else name.lower()


def _c_signatures(header: str) -> dict[str, list[str]]:
    found = {}
    for result, name, params in _C.findall(header):
        kinds = [] if params == "void" else [_c_kind(p) for p in split_top(params)]
        found[name] = [_c_kind(result), *kinds]
    return found


def _cs_signatures(source: str) -> dict[str, list[str]]:
    enums = set(re.findall(r"\benum (\w+)", source))
    found = {}
    for _, result, name, params in _CS.findall(source):
        kinds = [_cs_kind(p.rsplit(" ", 1)[0], enums) for p in split_top(params)]
        found[name] = [_cs_kind(result, enums), *kinds]
    return found


def differences(header: str, checkout: Path) -> tuple[int, list[str]]:
    """How many functions were compared, and the ones that disagree."""
    source = "\n".join(p.read_text() for p in sorted((checkout / "src" / "Rune").glob("*.cs")))
    ours, theirs = _c_signatures(header), _cs_signatures(source)
    names = ours.keys() | theirs.keys()
    wrong = [f"{n}: C {ours.get(n)}, C# {theirs.get(n)}" for n in sorted(names) if ours.get(n) != theirs.get(n)]
    return len(names), wrong
