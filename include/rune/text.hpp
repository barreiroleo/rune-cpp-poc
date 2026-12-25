#pragma once

#include <string>
#include <string_view>

#include "rune_capi.h"

namespace rune::detail {

/// Borrows `text` for one ABI call. Throws std::invalid_argument unless it is valid UTF-8,
/// because Rune trusts its callers and invalid text is undefined behaviour in Rust.
rune_utf8_t utf8(std::string_view text);

/// Copies text that Rune returned. The original lasts only until the next call that returns text.
inline std::string string(rune_utf8_t text) { return {reinterpret_cast<const char*>(text.ptr), text.len}; }

}  // namespace rune::detail
