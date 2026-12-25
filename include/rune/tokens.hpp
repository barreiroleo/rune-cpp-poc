#pragma once

#include <cstddef>

#include "constants.hpp"
#include "failure.hpp"
#include "types.hpp"

namespace rune {

using Theme = rune_toktheme_t;

/// The color with its opacity set to `opacity`, from 0 to 1.
inline Color alpha(Color color, float opacity) { return detail::call(rune_gen_color_alpha, color, opacity); }

namespace tok {

inline Theme theme(bool dark) { return detail::call(rune_gen_rune__tok__theme, dark); }
inline Color accent(std::size_t index, bool dark) { return detail::call(rune_gen_rune__tok__accent, index, dark); }

}  // namespace tok
}  // namespace rune
