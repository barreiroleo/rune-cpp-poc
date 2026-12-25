# rune-cpp

A C++23 API for [Rune](https://github.com/anomalyco/rune), a UI framework written in Rust. It drives the original engine through the C ABI of [rune-dotnet](https://github.com/Geevo/rune-dotnet).

It runs on Linux with GCC and Clang. The examples are [hello](examples/hello/main.cpp) and [todo](examples/todo/main.cpp).

```cpp
struct State { bool on = false; };

rune::El view(const State& s) {
    return rune::el().key("switch").size(38, 22).radius(11)
        .fill(rune::tok::accent(0, true))
        .on_press([](State& s) { s.on = !s.on; });
}

int main() {
    rune::run<State>({.title = "Hello", .size = {320, 200}, .view = view});
}
```

- `El` is move-only, as in Rust. Pass a named element with `std::move`.
- A handler takes the app state by reference. Rune releases it with the element that uses it, but the compiler does not check what it captures by reference.
- `el().with(f)` passes the element through a free function `El f(El)`, to reuse a style without leaving the chain. Rune has no such method.
- Exceptions from the view and the handlers leave through `rune::run`. A Rust panic is a `rune::Panic`.
- Text must be valid UTF-8, or the call throws `std::invalid_argument`.

Most methods of `El` are generated. [docs/el-coverage.md](docs/el-coverage.md) lists the ones that are missing and why.

## Versions

| Project | Commit |
| --- | --- |
| rune-dotnet | `75fa4d803f851501f68db4592fa04791bd5c0154` |
| Rune | `54665424e7a3ed7d9e95ce7e39cb66e9ebea6f61` |

## Build

`<rune-dotnet>` is a checkout at the commit in the table, with Rune at its commit in `<rune-dotnet>/rune`. The first command takes about half an hour.

```sh
cargo build --locked --release --lib --manifest-path <rune-dotnet>/native/rune-capi/Cargo.toml
cmake -S . -B build -G Ninja -DCMAKE_BUILD_TYPE=Release \
  -DRUNE_CAPI_LIBRARY=<rune-dotnet>/native/rune-capi/target/release/librune_capi.a
cmake --build build
ctest --test-dir build
```

To compare the examples with their Rust twins, build `--bin hello_rust --bin todo_rust` instead of `--lib`, and pass their directory as `-DRUST_TWINS`.

## Generate the bindings

```sh
python3 tools/bindgen/generate.py <rune-dotnet>
```

This writes the C header `include/rune/rune_capi.h` and the generated part of the C++ API. It fails if it finds a Rust export it can't read, or if Rune adds a method with the name of one of ours. A method whose types have no C++ equivalent is left out and listed in the coverage file.

## Register a handler with the C ABI

The C++ API does this for its own handlers. Rune runs handlers through numbered callbacks, and the numbers change between versions. A wrong number compiles without warnings, so each handler has stable names built from its function and parameter.

```cpp
// The `handler` parameter of rune_gen_el_on_press.
rune_gen_el_on_press__handler__register(run_handler);
```

Registration is global to the process, and only the first call takes effect. Several parameters can share one callback.

## Check the bindings

This requires Linux, GCC, Clang with libc++, `rustc`, and a `librune_capi.a` built from `<rune-dotnet>`.

```sh
python3 tests/capi/check.py <rune-dotnet> <librune_capi.a> <temporary directory>
```

It checks that the generated files are up to date. It also checks that the C header compiles as C11 and C++23, and that it matches the Rust structs, the C# signatures and the library's symbols.
