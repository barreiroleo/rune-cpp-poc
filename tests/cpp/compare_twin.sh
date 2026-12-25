#!/bin/sh
# Renders an example in C++ and in Rust, and requires the same element tree and pixels.
# Usage: compare_twin.sh <C++ program> <Rust program> <output name> [arguments for both]
set -eu
cpp=$1 rust=$2 name=$3
shift 3

"$cpp" "$@" --snap "$name-cpp.png" --tree "$name-cpp.json"
"$rust" "$@" --snap "$name-rust.png" --tree "$name-rust.json"
cmp "$name-cpp.png" "$name-rust.png"
cmp "$name-cpp.json" "$name-rust.json"
