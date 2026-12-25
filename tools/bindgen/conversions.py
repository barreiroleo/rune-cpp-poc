"""Rules that map how rune-capi reads a parameter to the C++ type of that parameter.

Each rule matches the complete Rust expression, so a parameter with an unknown conversion is
reported as unsupported instead of being given a plausible type.
"""

import re
from dataclasses import dataclass, field

from c_header import SCALARS, identifier

# Types that callbacks receive by reference, with the comment of their C++ class.
HANDLES = {
    "Cx": "What a view can read and set besides the app state. It is valid only inside that view.",
    "Tx": "What a handler asks of Rune besides changing the state. It is valid only during the handler.",
    "Drag": "One event of a drag, and the data that the drag keeps between events. It is valid only during the handler.",
}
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
    # Set if the parameter is a handler.
    signature: str | None = None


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


# A rule takes the Rust name of the parameter, the C++ variable that holds its value, the Rust
# expression that reads it, and the types of the C parameters.


def _scalar(rust, value, expression, kinds):
    if expression == f"p_{rust}" and kinds[expression] in NUMBERS:
        return Param(value, NUMBERS[kinds[expression]], arguments={expression: value})


def _text(rust, value, expression, kinds):
    if re.fullmatch(rf"(intern\()?utf8\(p_{rust}_p, p_{rust}_l\)\)?(\.to_owned\(\))?", expression):
        borrowed = f"{rust}_text"
        return Param(value, "std::string_view", [f"const auto {borrowed} = detail::utf8({value});"],
                     {f"p_{rust}_p": f"{borrowed}.ptr", f"p_{rust}_l": f"{borrowed}.len"})


def _record(rust, value, expression, kinds):
    match = re.fullmatch(rf"(rune::[\w:]+)::from\(p_{rust}\)", expression)
    if match and kinds[f"p_{rust}"].startswith("R_"):
        return Param(value, cpp_path(match[1]), arguments={f"p_{rust}": value})


def _text_style(rust, value, expression, kinds):
    if expression == f"*(p_{rust} as *const rune::TextStyle)":
        return Param(value, "TextStyle", arguments={f"p_{rust}": f"{value}.handle"})


def _element(rust, value, expression, kinds):
    if expression == f"*take(p_{rust})":
        return Param(value, "El", arguments={f"p_{rust}": f"std::move({value}).release()"})


def _elements(rust, value, expression, kinds):
    if expression == f"slice_of(p_{rust}_p, p_{rust}_l).iter().map(|x| *take((*x))).collect::<Vec<_>>()":
        ids = f"{rust}_ids"
        return Param(value, "std::vector<El>", [f"const auto {ids} = release_all(std::move({value}));"],
                     {f"p_{rust}_p": f"{ids}.data()", f"p_{rust}_l": f"{ids}.size()"})


def _array(rust, value, expression, kinds):
    items = re.fullmatch(r"\[(p_\w+(?:, p_\w+)+)\]", expression)
    if items:
        names = items[1].split(", ")
        types = {kinds[n] for n in names}
        if len(types) == 1 and types <= NUMBERS.keys():
            element = NUMBERS[types.pop()]
            return Param(value, f"std::array<{element}, {len(names)}>",
                         arguments={n: f"{value}[{i}]" for i, n in enumerate(names)})


class Converter:
    def __init__(self, enums: dict[str, str]):
        self.enums = enums  # Conversion function to Rust path.

    def _enum(self, rust, value, expression, kinds):
        match = re.fullmatch(rf"(to_\w+)\(p_{rust}\)", expression)
        if match and match[1] in self.enums:
            return Param(value, cpp_path(self.enums[match[1]]),
                         arguments={f"p_{rust}": f"static_cast<std::int32_t>({value})"})

    def _optional(self, rust, value, expression, kinds):
        match = re.fullmatch(rf"if p_{rust}_has \{{ Some\((.*)\) \}} else \{{ None \}}", expression)
        inner = match and self._plain(rust, f"{rust}_value", match[1], kinds)
        if not inner or inner.type.startswith("std::array") or inner.type == "El":
            return None
        setup = [f"const auto {inner.name} = {value}.value_or({inner.type}{{}});", *inner.setup]
        return Param(value, f"std::optional<{inner.type}>", setup,
                     {f"p_{rust}_has": f"{value}.has_value()", **inner.arguments})

    def _plain(self, *parameter):
        for rule in (_scalar, _text, _record, _text_style, _element, _elements, _array, self._enum):
            if param := rule(*parameter):
                return param
        return None

    def param(self, name: str, expression: str, kinds: dict[str, str]) -> Param:
        parameter = (name, identifier(name), expression, kinds)
        if found := self._plain(*parameter) or self._optional(*parameter):
            return found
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
        argument = f"detail::state_handler<{callback.signature}>(std::forward<F>({name}))"
        return Param(name, "F&&", arguments={f"p_{name}": argument}, signature=callback.signature), callback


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
        elif (name := kind.removeprefix("&mut rune::")) in HANDLES:
            c_params.append(f"void* a{i}")
            cpp_params.append(f"{name}&")
            arguments.append(f"h{i}")
            expected.append(f"a{i} as *mut rune::{name} as *mut c_void")
        else:
            raise Unsupported(f"a handler that takes `{kind}`")
    if passed != ", ".join(expected):
        raise Unsupported("a handler with converted arguments")
    return Callback(number, SCALARS[result], tuple(c_params), tuple(cpp_params), tuple(arguments))
