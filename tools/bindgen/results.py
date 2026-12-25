"""Rules that map how rune-capi returns a value to the C++ type of that value.

As with parameters, each rule matches the complete Rust expression.
"""

import re
from dataclasses import dataclass

from c_header import SCALARS, struct_name
from conversions import NUMBERS, Unsupported, cpp_path


@dataclass(frozen=True)
class Result:
    """A C++ result. `value` builds it from `{}`, the value that the C function gives."""

    type: str
    value: str = "{}"
    # C type of the out parameter that carries the value, if it does not come as the C result.
    out: str | None = None
    # Number of out parameters, if the value is an array.
    count: int = 0
    optional: bool = False


VOID = Result("void")


class ResultReader:
    def __init__(self, enums: dict[str, str], records: dict[str, str]):
        self.enums = enums  # Conversion function to Rust path.
        self.records = records  # C mirror to Rust path.

    def single(self, expression: str, kind: str) -> Result:
        """A value that crosses as one C value of the Rust type `kind`."""
        if expression == "v" and kind in NUMBERS:
            return Result(NUMBERS[kind])
        if (match := re.fullmatch(r"from_(\w+)\(&v\)", expression)) and f"to_{match[1]}" in self.enums:
            path = cpp_path(self.enums[f"to_{match[1]}"])
            return Result(path, f"static_cast<{path}>({{}})")
        if (match := re.fullmatch(r"(R_\w+)::from\(&v\)", expression)) and match[1] == kind in self.records:
            return Result(cpp_path(self.records[kind]))
        if expression == "ret_str(&v)":
            return Result("std::string", "detail::string({})")
        raise Unsupported("a compound result")

    def outs(self, statements: list[str], kinds: dict[str, str]) -> Result:
        """A value that crosses through the out parameters `o0`, `o1`..."""
        outs = [k.removeprefix("*mut ") for name, k in kinds.items() if re.fullmatch(r"o\d+", name)]
        if len(outs) == 1 and (match := re.fullmatch(r"\*o0 = (.*)", statements[0])) and len(statements) == 1:
            single = self.single(match[1], outs[0])
            return Result(single.type, single.value, _c_type(outs[0]))
        for item in ("v[{}]", "v.{}"):
            if statements == [f"*o{i} = {item.format(i)}" for i in range(len(outs))] and len(set(outs)) == 1:
                if outs[0] in NUMBERS:
                    return Result(f"std::array<{NUMBERS[outs[0]]}, {len(outs)}>", out=NUMBERS[outs[0]], count=len(outs))
        raise Unsupported("a compound result")


def _c_type(rust: str) -> str:
    if rust in SCALARS:
        return SCALARS[rust]
    if rust.startswith("R_") or rust == "Utf8":
        return struct_name(rust)
    raise Unsupported("a compound result")
