"""Finds the methods of Rune's types that the C ABI exports."""

import re
from dataclasses import dataclass, field, replace

from conversions import Callback, Converter, Param, Unsupported
from results import VOID, Result, ResultReader
from rust_abi import AbiError, Function, split_top

# Members of the C++ class that Rune's El does not have.
OWN_MEMBERS = {"adopt", "release", "release_all", "with", "apply"}

_ENUM = re.compile(r"^fn (to_\w+)\(v: i32\) -> ([\w:]+) \{ match v \{ (.*) _ => panic!", re.MULTILINE)
_INDEX = re.compile(r"^- `(\w+::\w+).*?`(?: — (.*?))? \[crates/rune-el/src/(?:el/)?([\w/.]+):\d+\]$", re.MULTILINE)
# The C ABI passes a handle as `h`, and a method takes it by shared or exclusive reference.
_CALL = r"\((&|&mut )\*\(h as \*(?:const|mut) rune::{type}(?:<Host>)?\)\)\.(\w+)\(([\w, ]*)\)"
_FIELD = r"\(\*\(h as \*mut rune::{type}\)\)\.(\w+)"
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
    doc: str = ""
    # The source file of a method of El, which groups related methods.
    group: str = ""
    # None for the methods of El, which return the element.
    result: Result | None = None
    const: bool = False


@dataclass
class TypeApi:
    """The methods of one type, and the exports left out with the reason."""

    type: str
    methods: list[Method] = field(default_factory=list)
    skipped: list[tuple[str, str]] = field(default_factory=list)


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
    return split_top(body.split("unsafe {", 1)[1].rsplit("}) }", 1)[0], ";", ("([{", ")]}"))


class Reader:
    def __init__(self, source: str, index: str, enums: dict[str, Enum], records: dict[str, str]):
        paths = {k: v.path for k, v in enums.items()}
        self.converter = Converter(paths)
        self.values = ResultReader(paths, {mirror: path for path, mirror in records.items()})
        self.results = {int(n): r for n, r in _CB_RESULT.findall(source)}
        self.docs = {name: (doc, path) for name, doc, path in _INDEX.findall(index)}
        # The callbacks of every method read so far, by number.
        self.callbacks: dict[int, Callback] = {}

    def _params(self, function: Function, lets: list[str], passed: str) -> tuple[list[Param], list[Callback]]:
        """The parameters that `lets` convert and the Rust call takes as `passed`."""
        kinds = {name: kind for name, kind in function.params if name.startswith("p_")}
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
        if passed != ", ".join(names):
            raise Unsupported("reordered or converted arguments")
        if len(callbacks) > 1:
            raise Unsupported("more than one handler")
        mapped = {c for p in params for c in p.arguments}
        if mapped != kinds.keys():
            raise AbiError(f"{function.name}: parameters {mapped ^ kinds.keys()} are not mapped")
        return params, callbacks

    def _builder(self, function: Function) -> tuple[Method, list[Callback]]:
        *lets, call = _statements(function.body)
        # Generic methods have one export for each signature, so the Rust call gives the name.
        match = re.fullmatch(r"edit\(id, \|e\| e\.(\w+)\(([\w, ]*)\)\)", call)
        if not match:
            raise Unsupported("a call that does not map to one method")
        params, callbacks = self._params(function, lets, match[2])
        doc, path = self.docs.get(f"El::{match[1]}", ("", "other"))
        return Method(match[1], function, params, doc, path.split("/")[0].removesuffix(".rs")), callbacks

    def _handle_method(self, function: Function, type_name: str) -> tuple[Method, list[Callback]]:
        statements = _statements(function.body)
        call = _CALL.replace("{type}", type_name)
        at = next((i for i, s in enumerate(statements) if re.search(call, s)), None)
        if at is None:
            return self._accessor(function, type_name, statements), []
        statement, rest = statements[at], statements[at + 1 :]
        match = re.search(call, statement)
        params, callbacks = self._params(function, statements[:at], match[3])
        result = self._result(function, statement.replace(match[0], "CALL"), rest)
        doc, _ = self.docs.get(f"{type_name}::{match[2]}", ("", ""))
        return Method(match[2], function, params, doc, result=result, const=match[1] == "&"), callbacks

    def _result(self, function: Function, call: str, rest: list[str]) -> Result:
        kinds = dict(function.params)
        if call == "CALL" and not rest and function.result == "()":
            return VOID
        if option := re.fullmatch(r"match CALL \{ Some\(v\) => \{ (.*); +true \} None => false \}", call):
            return replace(self.values.outs(option[1].split("; "), kinds), optional=True)
        if call == "let v = CALL" and rest:
            if function.result == "()":
                return self.values.outs(rest, kinds)
            if len(rest) == 1:
                return self.values.single(rest[0], function.result)
        raise Unsupported("a compound result")

    def _accessor(self, function: Function, type_name: str, statements: list[str]) -> Method:
        """A getter `name()` or a setter `set_name(value)` of a public field."""
        place = _FIELD.replace("{type}", type_name)
        if len(statements) != 1 or not (match := re.search(place, statements[0])):
            raise Unsupported("a call that does not map to one method")
        code = statements[0].replace(match[0], "v" if function.result != "()" else "FIELD").replace("&(v)", "&v")
        if function.result != "()":
            return Method(match[1], function, [], result=self.values.single(code, function.result), const=True)
        kinds = {"p_value": dict(function.params)["v"]}
        # The setter calls its parameter `v`.
        param = self.converter.param("value", re.sub(r"\bv\b", "p_value", code.removeprefix("FIELD = ")), kinds)
        return Method(f"set_{match[1]}", function, [param], result=VOID)

    def _read(self, api: TypeApi, exports: list[Function], read_one) -> TypeApi:
        for function in exports:
            try:
                if function.platform:
                    raise Unsupported(f"an API that only {function.platform} has")
                method, callbacks = read_one(function)
            except Unsupported as reason:
                api.skipped.append((function.name.split("_", 3)[3], str(reason)))
                continue
            for callback in callbacks:
                if self.callbacks.setdefault(callback.number, callback) != callback:
                    raise AbiError(f"callback {callback.number} has two meanings")
            api.methods.append(method)
        return api

    def el(self, exports: list[Function]) -> TypeApi:
        builders = [f for f in exports if f.name.startswith("rune_gen_el_") and f.params[:1] == (("id", "u32"),)
                    and f.result == "u32"]
        api = self._read(TypeApi("El"), builders, self._builder)
        if taken := OWN_MEMBERS & {m.name for m in api.methods}:
            raise AbiError(f"Rune's El has {taken}, which rune-cpp adds")
        return api

    def handle(self, exports: list[Function], type_name: str) -> TypeApi:
        """A type that callbacks receive by reference. The caller never owns or frees it."""
        prefix = f"rune_gen_{type_name.lower()}_"
        own = [f for f in exports if f.name.startswith(prefix) and f.params[:1] == (("h", "*mut c_void"),)
               and f.name != f"{prefix}free"]
        api = self._read(TypeApi(type_name), own, lambda f: self._handle_method(f, type_name))
        # A field can have a method of the same name that reads it.
        methods = {m.name for m in api.methods if "_field_" not in m.function.name}
        api.methods = [m for m in api.methods if "_field_" not in m.function.name or m.name not in methods]
        return api
