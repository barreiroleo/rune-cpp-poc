# rune-cpp-poc

> [!NOTE]
> This is a proof of concept. It covers part of Rune's API and is not maintained.

A C++23 API for [Rune](https://github.com/anomalyco/rune), a UI framework written in Rust. It drives the original engine through the C ABI of [rune-dotnet](https://github.com/Geevo/rune-dotnet).

## Conclusion

Declarative Rune interfaces in C++ are possible, but this approach is not worth pursuing.

- It has no advantage over a client-server architecture, with the interface in Rust and the C++ code in another process.
- It loses Rune's hot reload, which only works on Rust code. This is the deal breaker.
- Rune's external control of a running app, through `--inspect-socket`, should still work because it belongs to the engine. It has not been tested here.

## How it works

Depending on rune-dotnet is a shortcut. Rune has no C ABI, and C++ can't call its generic methods and closures directly. rune-dotnet already exports them to C, which let this proof of concept focus on the C++ API. A lasting version should generate its own C ABI from Rune.

<p align="center">
  <a href="docs/screenshots/hello.png"><img src="docs/screenshots/hello.png" height="220" alt="The hello example, a switch with the label Lights off"></a>
  <a href="docs/screenshots/todo.png"><img src="docs/screenshots/todo.png" height="220" alt="The todo example, a list of tasks with a progress bar"></a>
  <a href="docs/screenshots/settings.png"><img src="docs/screenshots/settings.png" height="220" alt="The settings example, a window with theme, accent and animation controls"></a>
</p>

It runs on Linux with GCC and Clang. The examples are [hello](examples/hello/main.cpp), [todo](examples/todo/main.cpp) and [settings](examples/settings/main.cpp).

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
- A view can take a second parameter, `rune::Cx&`, to read the system settings and to control the animation clock. A handler can take a `rune::Tx&`, for example to apply its change without animation.
- The public fields of a Rust object are methods. `drag.data()` reads the field and `drag.set_data(v)` writes it.
- `el().with(f)` passes the element through a free function `El f(El)`, to reuse a style without leaving the chain. Rune has no such method.
- Exceptions from the view and the handlers leave through `rune::run`. A Rust panic is a `rune::Panic`.
- Text must be valid UTF-8, or the call throws `std::invalid_argument`.

`Cx`, `Tx`, `Drag` and most methods of `El` are generated. [docs/coverage.md](docs/coverage.md) lists the functions that are missing and why.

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

To compare the examples with their Rust twins, build `--bin hello_rust --bin todo_rust --bin settings_rust` instead of `--lib`, and pass their directory as `-DRUST_TWINS`.

## Generate the bindings

```sh
python3 tools/bindgen/generate.py <rune-dotnet>
```

This writes the C header `include/rune/rune_capi.h` and the generated part of the C++ API. It fails if it finds a Rust export it can't read, or if Rune adds a method with the name of one of ours. A method whose types have no C++ equivalent is left out and listed in the coverage file.

## Check the bindings

This requires Linux, GCC, Clang with libc++, `rustc`, and a `librune_capi.a` built from `<rune-dotnet>`.

```sh
python3 tests/capi/check.py <rune-dotnet> <librune_capi.a> <temporary directory>
```

It checks that the generated files are up to date. It also checks that the C header compiles as C11 and C++23, and that it matches the Rust structs, the C# signatures and the library's symbols.
