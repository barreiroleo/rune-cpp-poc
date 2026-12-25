#!/bin/sh
# Renders one case of hello in C++ and in Rust, and requires the same element tree and pixels.
set -eu
cpp=$1 rust=$2 case=$3 click=$4

case $case in
  initial) set -- ;;
  on) set -- --scene on ;;
  click) set -- --script "$click" ;;
esac

"$cpp" "$@" --snap "$case-cpp.png" --tree "$case-cpp.json"
"$rust" "$@" --snap "$case-rust.png" --tree "$case-rust.json"
cmp "$case-cpp.png" "$case-rust.png"
cmp "$case-cpp.json" "$case-rust.json"
