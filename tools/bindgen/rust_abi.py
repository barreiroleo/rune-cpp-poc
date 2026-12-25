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
    body: str = field(repr=False, default="")


@dataclass(frozen=True)
class Struct:
    name: str
    fields: tuple[tuple[str, str], ...]


@dataclass(frozen=True)
class CallbackUse:
    """A parameter that carries a handler, and the callback that Rust calls to run it."""

    function: str
    param: str
    callback: int
    slots: int | None


EXPORT = "#[unsafe(no_mangle)]"
_EXPORT_FN = re.compile(r'\s*pub (?:unsafe )?extern "C" fn (rune_\w+)\(')
_PLATFORM = re.compile(r'#\[cfg\(target_os = "(\w+)"\)\]\s*$')
_STRUCT = re.compile(r"#\[repr\(C\)\]\s*(?:#\[derive\([^)]*\)\]\s*)?pub struct (\w+) \{([^}]*)\}")
_HANDLER = re.compile(r'\(CB_(\d+)\.get\(\)\.expect\("callbacks registered"\)\)\((p_\w+)_h\.id\(\)')
_SLOT_CALL = re.compile(r"\bfp_(\d+)\((p_\w+)\)")
_SLOT_BODY = re.compile(r"fn fp_(\d+)_at<.*?\(CB_(\d+)\.get\(\)")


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


def split_top(text: str) -> list[str]:
    """Splits on the commas that are outside every bracket."""
    parts, depth, begin = [], 0, 0
    text = text.replace("->", "\0\0")  # Its `>` closes nothing.
    for i, char in enumerate(text):
        depth += (char in "(<[") - (char in ")>]")
        if char == "," and depth == 0:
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


def callback_uses(source: str, exports: list[Function]) -> list[CallbackUse]:
    """Links each handler parameter to its callback, directly or through a table of `fn` slots."""
    slot_callback = {int(m[1]): int(m[2]) for m in _SLOT_BODY.finditer(source)}
    uses = set()
    for export in exports:
        names = {name for name, _ in export.params}
        for callback, param in _HANDLER.findall(export.body):
            if param in names:
                uses.add(CallbackUse(export.name, param, int(callback), None))
        for table, param in _SLOT_CALL.findall(export.body):
            uses.add(CallbackUse(export.name, param, slot_callback[int(table)], int(table)))
    return sorted(uses, key=lambda u: (u.function, u.param, u.callback))
