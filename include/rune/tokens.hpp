#pragma once

#include <cstddef>

#include "failure.hpp"
#include "rune_capi.h"

namespace rune {

using Color = rune_color_t;
using Spring = rune_spring_t;
using Theme = rune_toktheme_t;

/// A text style that Rune keeps for the life of the process.
struct TextStyle {
    const void* handle;
};

namespace tok {

inline Theme theme(bool dark) { return detail::call(rune_gen_rune__tok__theme, dark); }
inline Color accent(std::size_t index, bool dark) { return detail::call(rune_gen_rune__tok__accent, index, dark); }

namespace type {
inline TextStyle title() { return {detail::call(rune_gen_const_rune__tok__type___title)}; }
}  // namespace type

namespace motion {
inline Spring snappy() { return detail::call(rune_gen_const_rune__tok__motion__snappy); }
}  // namespace motion

}  // namespace tok
}  // namespace rune
