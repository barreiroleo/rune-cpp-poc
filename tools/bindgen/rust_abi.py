"""Reads the exported C ABI out of rune-dotnet's Rust sources.

It parses only the subset of Rust that rune-capi uses for its exports. Anything outside that
subset raises an error, because a guessed signature would link and then corrupt memory.
"""

import re
from dataclasses import dataclass, field


class AbiError(Exception):
    """The Rust source has a form this parser does not support."""


@dataclass(frozen=True)
class Function:
    name: str
    params: tuple[tuple[str, str], ...]
    result: str
    platform: str | None
    # The first line of the body. The generated exports, the only ones that take handlers, have one.
    body: str = field(repr=False)


@dataclass(frozen=True)
class Struct:
    name: str
    fields: tuple[tuple[str, str], ...]


EXPORT = "#[unsafe(no_mangle)]"
_EXPORT_FN = re.compile(r'\s*pub (?:unsafe )?extern "C" fn (rune_\w+)\(')
_PLATFORM = re.compile(r'#\[cfg\(target_os = "(\w+)"\)\]\s*$')
_STRUCT = re.compile(r"#\[repr\(C\)\]\s*(?:#\[derive\([^)]*\)\]\s*)?pub struct (\w+) \{([^}]*)\}")


def closing(text: str, start: int, pair: str) -> int:
    """Index of the bracket that closes the one at `start`."""
    depth = 0
    for i in range(start, len(text)):
        if text[i] == pair[0]:
            depth += 1
        elif text[i] == pair[1]:
            depth -= 1
            if depth == 0:
                return i
    raise AbiError(f"unbalanced {pair} at offset {start}")


def split_top(text: str, separator: str = ",", brackets: tuple[str, str] = ("(<[", ")>]")) -> list[str]:
    """Splits on the separators that are outside every bracket."""
    parts, depth, begin = [], 0, 0
    text = text.replace("->", "\0\0")  # Its `>` closes nothing.
    for i, char in enumerate(text):
        depth += (char in brackets[0]) - (char in brackets[1])
        if char == separator and depth == 0:
            parts.append(text[begin:i])
            begin = i + 1
    parts.append(text[begin:])
    return [p.replace("\0\0", "->").strip() for p in parts if p.strip()]


def _named(text: str) -> tuple[tuple[str, str], ...]:
    pairs = []
    for part in split_top(text):
        name, separator, kind = part.partition(":")
        if not separator:
            raise AbiError(f"expected `name: type`, found {part!r}")
        pairs.append((name.removeprefix("pub ").strip(), kind.strip()))
    return tuple(pairs)


def _function(source: str, attribute: int) -> Function:
    after = attribute + len(EXPORT)
    match = _EXPORT_FN.match(source, after)
    if not match:
        raise AbiError(f"unsupported export: {source[after:after + 120]!r}")
    end = closing(source, match.end() - 1, "()")
    brace = source.index("{", end)
    arrow = source[end + 1 : brace].strip()
    line_start = source.rfind("\n", 0, attribute) + 1
    platform = _PLATFORM.search(source[line_start:attribute])
    if "#[cfg" in source[line_start:attribute] and not platform:
        raise AbiError(f"unsupported cfg on {match[1]}")
    return Function(
        name=match[1],
        params=_named(source[match.end() : end]),
        result=arrow.removeprefix("->").strip() or "()",
        platform=platform[1] if platform else None,
        body=source[brace : source.find("\n", brace)],
    )


def functions(source: str) -> list[Function]:
    found = [_function(source, m.start()) for m in re.finditer(re.escape(EXPORT), source)]
    if len({f.name for f in found}) != len(found):
        raise AbiError("an export is defined twice")
    return found


def structs(source: str) -> list[Struct]:
    source = re.sub(r"^\s*//.*$", "", source, flags=re.MULTILINE)
    found = [Struct(m[1], _named(m[2])) for m in _STRUCT.finditer(source)]
    if len(found) != source.count("#[repr(C)]"):
        raise AbiError("a repr(C) type is not a plain struct")
    return found
