#include "rune/text.hpp"

#include <algorithm>
#include <cstdint>
#include <span>
#include <stdexcept>

namespace rune::detail {
namespace {

using Bytes = std::span<const std::uint8_t>;

/// The values allowed in the second byte. Some leads narrow them to exclude overlong forms,
/// surrogates and values above U+10FFFF.
bool valid_second(std::uint8_t lead, std::uint8_t second) {
    const std::uint8_t low = lead == 0xE0 ? 0xA0 : lead == 0xF0 ? 0x90 : 0x80;
    const std::uint8_t high = lead == 0xED ? 0x9F : lead == 0xF4 ? 0x8F : 0xBF;
    return low <= second && second <= high;
}

/// The length of the sequence that starts `bytes`, or 0 if it is invalid.
std::size_t sequence_length(Bytes bytes) {
    const auto lead = bytes[0];
    if (lead < 0x80) {
        return 1;
    }
    if (lead < 0xC2 || lead > 0xF4) {
        return 0;
    }
    const std::size_t length = lead < 0xE0 ? 2 : lead < 0xF0 ? 3 : 4;
    if (bytes.size() < length || !valid_second(lead, bytes[1])) {
        return 0;
    }
    const auto rest = bytes.subspan(2, length - 2);
    return std::ranges::all_of(rest, [](auto byte) { return (byte & 0xC0) == 0x80; }) ? length : 0;
}

}  // namespace

rune_utf8_t utf8(std::string_view text) {
    const Bytes bytes(reinterpret_cast<const std::uint8_t*>(text.data()), text.size());
    for (std::size_t i = 0; i < bytes.size();) {
        const auto length = sequence_length(bytes.subspan(i));
        if (length == 0) {
            throw std::invalid_argument("text passed to Rune is not valid UTF-8");
        }
        i += length;
    }
    return {bytes.data(), bytes.size()};
}

}  // namespace rune::detail
