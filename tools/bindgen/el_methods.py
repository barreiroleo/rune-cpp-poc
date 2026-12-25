"""Finds the builder methods of Rune's El that the C ABI exports."""

import re
from dataclasses import dataclass

from conversions import Callback, Converter, Param, Unsupported
from rust_abi import AbiError, Function

PREFIX = "rune_gen_el_"
# Members of the C++ class that Rune's El does not have.
OWN_MEMBERS = {"adopt", "release", "with", "apply"}

_ENUM = re.compile(r"^fn (to_\w+)\(v: i32\) -> ([\w:]+) \{ match v \{ (.*) _ => panic!", re.MULTILINE)
_INDEX = re.compile(r"^- `El::(\w+).*?`(?: — (.*?))? \[crates/rune-el/src/(?:el/)?([\w/.]+):\d+\]$", re.MULTILINE)
_CB_RESULT = re.compile(r'^(?:#\[cfg.*?\] )?static CB_(\d+): OnceLock<extern "C" fn\(.*\) -> (.*?)> = ', re.MULTILINE)


@dataclass(frozen=True)
class Enum:
    path: str
    values: tuple[tuple[str, int], ...]


@dataclass
class Method:
    name: str
    function: Function
    params: list[Param]
    doc: str
    group: str


@dataclass
class ElApi:
    methods: list[Method]
    callbacks: dict[int, Callback]
    skipped: list[tuple[str, str]]


def enums(source: str) -> dict[str, Enum]:
    """Enums by the name of the function that converts them."""
    found = {}
    for function, path, arms in _ENUM.findall(source):
        values = re.findall(r"(\d+) => ([\w:]+),", arms)
        if values and all(v.startswith(path + "::") for _, v in values):
            found[function] = Enum(path, tuple((v.rsplit("::", 1)[1], int(n)) for n, v in values))
    return found


def _statements(body: str) -> list[str]:
    """The statements inside `{ guard(|| unsafe { ... }) }`."""
    inner = body.split("unsafe {", 1)[1].rsplit("}) }", 1)[0]
    parts, depth, begin = [], 0, 0
    for i, char in enumerate(inner):
        depth += (char in "([{") - (char in ")]}")
        if char == ";" and depth == 0:
            parts.append(inner[begin:i].strip())
            begin = i + 1
    return [*parts, inner[begin:].strip()]


class _Reader:
    def __init__(self, source: str, index: str):
        self.converter = Converter({k: v.path for k, v in enums(source).items()})
        self.results = {int(n): r for n, r in _CB_RESULT.findall(source)}
        self.docs = {name: (doc, path) for name, doc, path in _INDEX.findall(index)}

    def read(self, function: Function) -> tuple[Method, list[Callback]]:
        *lets, call = _statements(function.body)
        # Generic methods have one export for each signature, so the Rust call gives the name.
        match = re.fullmatch(r"edit\(id, \|e\| e\.(\w+)\(([\w, ]*)\)\)", call)
        if not match:
            raise Unsupported("a call that does not map to one method")
        kinds = dict(function.params)
        params, names, callbacks = [], [], []
        for statement in lets:
            if re.fullmatch(r"let (p_\w+)_h = ManagedFn::new\(\1\)", statement):
                continue
            binding = re.fullmatch(r"let a_(\w+)(?:: [^=]+)? = (.*)", statement)
            if not binding:
                raise Unsupported("a compound value")
            name, expression = binding.groups()
            if expression.startswith("move |"):
                param, callback = self.converter.handler(name, expression, self.results)
                callbacks.append(callback)
            else:
                param = self.converter.param(name, expression, kinds)
            params.append(param)
            names.append(f"a_{name}")
        if match[2] != ", ".join(names):
            raise Unsupported("reordered or converted arguments")
        if len(callbacks) > 1:
            raise Unsupported("more than one handler")
        passed = {c for p in params for c in p.arguments}
        if passed != kinds.keys() - {"id"}:
            raise AbiError(f"{function.name}: parameters {passed ^ (kinds.keys() - {'id'})} are not mapped")
        doc, path = self.docs.get(match[1], ("", "other"))
        return Method(match[1], function, params, doc, path.split("/")[0].removesuffix(".rs")), callbacks


def read(source: str, index: str, exports: list[Function]) -> ElApi:
    reader, api = _Reader(source, index), ElApi([], {}, [])
    for function in exports:
        if not function.name.startswith(PREFIX) or function.params[:1] != (("id", "u32"),) or function.result != "u32":
            continue
        try:
            method, callbacks = reader.read(function)
        except Unsupported as reason:
            api.skipped.append((function.name.removeprefix(PREFIX), str(reason)))
            continue
        if method.name in OWN_MEMBERS:
            raise AbiError(f"Rune's El::{method.name} collides with a member that rune-cpp adds")
        for callback in callbacks:
            if api.callbacks.setdefault(callback.number, callback) != callback:
                raise AbiError(f"callback {callback.number} has two meanings")
        api.methods.append(method)
    return api
