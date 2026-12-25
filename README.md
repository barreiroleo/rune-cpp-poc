# rune-cpp

A C++23 API for [Rune](https://github.com/anomalyco/rune), a UI framework written in Rust. It drives the original engine through the C ABI of [rune-dotnet](https://github.com/Geevo/rune-dotnet).

The repository contains the header for that ABI, `include/rune/rune_capi.h`. The C++23 API is not written yet.

## Versions

| Project | Commit |
| --- | --- |
| rune-dotnet | `75fa4d803f851501f68db4592fa04791bd5c0154` |
| Rune | `54665424e7a3ed7d9e95ce7e39cb66e9ebea6f61` |

## Generate the header

`<rune-dotnet>` is a checkout at the commit in the table.

```sh
python3 tools/capi/generate.py <rune-dotnet> include/rune/rune_capi.h
```

The generator fails if it finds a Rust type or form it does not recognize.

## Register a handler

Rune runs handlers through numbered callbacks, and the numbers change between versions. A wrong number compiles without warnings, so each handler has stable names built from its function and parameter.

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
