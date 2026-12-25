"""Rules that map how rune-capi reads a parameter to the C++ type of that parameter.

Each rule matches the complete Rust expression, so a parameter with an unknown conversion is
reported as unsupported instead of being given a plausible type.
"""

import re
from dataclasses import dataclass, field

from c_header import RESERVED, SCALARS

NUMBERS = {k: v for k, v in SCALARS.items() if k[0] in "iuf" or k == "bool"}


class Unsupported(Exception):
    """A form that has no C++ equivalent yet. The message is the reason."""


@dataclass
class Param:
    """A C++ parameter, and how to pass it to the C function."""

    name: str
    type: str
    setup: list[str] = field(default_factory=list)
    # C parameter name to C++ expression.
    arguments: dict[str, str] = field(default_factory=dict)
    signature: str | None = None
    callback: int | None = None


@dataclass(frozen=True)
class Callback:
    """The C++ view of a numbered callback: its C arguments after the state, and its result."""

    number: int
    result: str
    c_params: tuple[str, ...]
    cpp_params: tuple[str, ...]
    arguments: tuple[str, ...]

    @property
    def signature(self) -> str:
        return f"{self.result}({', '.join(self.cpp_params)})"


def cpp_path(rust: str) -> str:
    """`rune::a11y::HasPopup` as seen from C++ code in namespace rune."""
    crate, _, rest = rust.partition("::")
    if crate != "rune" or not rest:
        raise Unsupported(f"type outside the rune crate: `{rust}`")
    return rest


def _scalar(name, expression, kinds):
    if expression == f"p_{name}" and kinds[expression] in NUMBERS:
        return Param(name, NUMBERS[kinds[expression]], arguments={expression: name})


def _text(name, expression, kinds):
    if re.fullmatch(rf"(intern\()?utf8\(p_{name}_p, p_{name}_l\)\)?(\.to_owned\(\))?", expression):
        borrowed = f"{name}_text"
        return Param(name, "std::string_view", [f"const auto {borrowed} = detail::utf8({name});"],
                     {f"p_{name}_p": f"{borrowed}.ptr", f"p_{name}_l": f"{borrowed}.len"})


def _record(name, expression, kinds):
    match = re.fullmatch(rf"(rune::[\w:]+)::from\(p_{name}\)", expression)
    if match and kinds[f"p_{name}"].startswith("R_"):
        return Param(name, cpp_path(match[1]), arguments={f"p_{name}": name})


def _text_style(name, expression, kinds):
    if expression == f"*(p_{name} as *const rune::TextStyle)":
        return Param(name, "TextStyle", arguments={f"p_{name}": f"{name}.handle"})


def _element(name, expression, kinds):
    if expression == f"*take(p_{name})":
        return Param(name, "El", arguments={f"p_{name}": f"std::move({name}).release()"})


def _elements(name, expression, kinds):
    if expression == f"slice_of(p_{name}_p, p_{name}_l).iter().map(|x| *take((*x))).collect::<Vec<_>>()":
        ids = f"{name}_ids"
        return Param(name, "std::vector<El>", [f"const auto {ids} = release_all(std::move({name}));"],
                     {f"p_{name}_p": f"{ids}.data()", f"p_{name}_l": f"{ids}.size()"})


def _array(name, expression, kinds):
    items = re.fullmatch(r"\[(p_\w+(?:, p_\w+)+)\]", expression)
    if items:
        names = items[1].split(", ")
        types = {kinds[n] for n in names}
        if len(types) == 1 and types <= NUMBERS.keys():
            element = NUMBERS[types.pop()]
            return Param(name, f"std::array<{element}, {len(names)}>",
                         arguments={n: f"{name}[{i}]" for i, n in enumerate(names)})


def _renamed(param: Param) -> Param:
    """The parameter with a name that C++ allows."""
    if param.name not in RESERVED:
        return param

    def rename(text: str) -> str:
        return re.sub(rf"\b{param.name}\b", f"{param.name}_", text)

    arguments = {c: rename(e) for c, e in param.arguments.items()}
    return Param(rename(param.name), param.type, [rename(s) for s in param.setup], arguments)


class Converter:
    def __init__(self, enums: dict[str, str]):
        self.enums = enums  # Conversion function to Rust path.

    def _enum(self, name, expression, kinds):
        match = re.fullmatch(rf"(to_\w+)\(p_{name}\)", expression)
        if match and match[1] in self.enums:
            return Param(name, cpp_path(self.enums[match[1]]),
                         arguments={f"p_{name}": f"static_cast<std::int32_t>({name})"})

    def _optional(self, name, expression, kinds):
        match = re.fullmatch(rf"if p_{name}_has \{{ Some\((.*)\) \}} else \{{ None \}}", expression)
        if not match:
            return None
        inner = self._plain(name, match[1], kinds)
        if inner is None or inner.type.startswith("std::array") or inner.type == "El":
            return None
        value = f"{name}_value"
        swap = {c: re.sub(rf"\b{name}\b", value, e) for c, e in inner.arguments.items()}
        setup = [f"const auto {value} = {name}.value_or({inner.type}{{}});"]
        setup += [re.sub(rf"\({name}\)", f"({value})", line) for line in inner.setup]
        return Param(name, f"std::optional<{inner.type}>", setup, {f"p_{name}_has": f"{name}.has_value()", **swap})

    def _plain(self, name, expression, kinds):
        for rule in (_scalar, _text, _record, _text_style, _element, _elements, _array, self._enum):
            if param := rule(name, expression, kinds):
                return param
        return None

    def param(self, name: str, expression: str, kinds: dict[str, str]) -> Param:
        found = self._plain(name, expression, kinds) or self._optional(name, expression, kinds)
        if found:
            return _renamed(found)
        if match := re.search(r"rune(?:_\w+)?::[\w:]+(?:<.*?>)?", expression):
            raise Unsupported(f"`{match[0]}`")
        raise Unsupported("a compound value")

    def handler(self, name: str, closure: str, results: dict[int, str]) -> tuple[Param, Callback]:
        """A closure whose first argument is the app state."""
        head = re.fullmatch(r"move \|(.*?)\| \{ (let r = )?after_cb\(\(CB_(\d+)\.get\(\)"
                            r'\.expect\("callbacks registered"\)\)\((.*)\)\); (r )?\}', closure)
        if not head:
            raise Unsupported("a handler with a compound argument or result")
        kinds = [p.split(": ", 1)[1] for p in re.split(r", (?=a\d+: )", head[1])] if head[1] else []
        if not kinds or kinds[0] != "&mut Host":
            raise Unsupported("a handler without mutable access to the state")
        number = int(head[3])
        callback = _callback(number, kinds[1:], results[number], head[4], f"p_{name}_h.id()")
        param = Param(name, "F&&", arguments={f"p_{name}": f"detail::state_handler<{callback.signature}>(std::forward<F>({name}))"},
                      signature=callback.signature, callback=number)
        return param, callback


def _callback(number: int, kinds: list[str], result: str, passed: str, handle: str) -> Callback:
    if result not in NUMBERS and result != "()":
        raise Unsupported(f"a handler that returns `{result}`")
    c_params, cpp_params, arguments, expected = [], [], [], [handle, "a0.state"]
    for i, kind in enumerate(kinds, 1):
        if kind in NUMBERS:
            c_params.append(f"{NUMBERS[kind]} a{i}")
            cpp_params.append(NUMBERS[kind])
            arguments.append(f"a{i}")
            expected.append(f"a{i}")
        elif kind == "&str":
            c_params += [f"const std::uint8_t* a{i}", f"std::size_t n{i}"]
            cpp_params.append("std::string_view")
            arguments.append(f"view(a{i}, n{i})")
            expected += [f"a{i}.as_ptr()", f"a{i}.len()"]
        elif kind == "&mut rune::Tx":
            c_params.append(f"void* a{i}")
            cpp_params.append("Tx&")
            arguments.append(f"tx{i}")
            expected.append(f"a{i} as *mut rune::Tx as *mut c_void")
        else:
            raise Unsupported(f"a handler that takes `{kind}`")
    if passed != ", ".join(expected):
        raise Unsupported("a handler with converted arguments")
    return Callback(number, SCALARS[result], tuple(c_params), tuple(cpp_params), tuple(arguments))
