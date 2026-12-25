# rune-cpp

A C++23 API for [Rune](https://github.com/anomalyco/rune), a UI framework written in Rust. It drives the original engine through the C ABI of [rune-dotnet](https://github.com/Geevo/rune-dotnet).

The API covers what [`examples/hello`](examples/hello/main.cpp) needs. It runs on Linux with GCC and Clang.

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
- Exceptions from the view and the handlers leave through `rune::run`. A Rust panic is a `rune::Panic`.
- Text must be valid UTF-8, or the call throws `std::invalid_argument`.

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

To compare `hello` with its Rust twin, build it with `--bin hello_rust` instead of `--lib`, and pass its path as `-DHELLO_RUST`.

## Generate the header

```sh
python3 tools/capi/generate.py <rune-dotnet> include/rune/rune_capi.h
```

The generator fails if it finds a Rust type or form it does not recognize.

## Register a handler with the C ABI

The C++ API does this for its own handlers. Rune runs handlers through numbered callbacks, and the numbers change between versions. A wrong number compiles without warnings, so each handler has stable names built from its function and parameter.

```cpp
// The `handler` parameter of rune_gen_el_on_press.
rune_gen_el_on_press__handler__register(run_handler);
```

Registration is global to the process, and only the first call takes effect. Several parameters can share one callback.

## Check the header

This requires Linux, GCC, Clang with libc++, `rustc`, and a `librune_capi.a` built from `<rune-dotnet>`.

```sh
python3 tests/capi/check.py <rune-dotnet> <librune_capi.a> <temporary directory>
```

It checks that the header is up to date, that it compiles as C11 and C++23, and that it matches the Rust structs, the C# signatures and the library's symbols.
