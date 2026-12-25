#pragma once

#include <array>
#include <cstdint>
#include <functional>
#include <optional>
#include <stdexcept>
#include <string_view>
#include <type_traits>
#include <utility>
#include <vector>

#include "failure.hpp"
#include "handler.hpp"
#include "rune_capi.h"
#include "text.hpp"
#include "handles.hpp"
#include "types.hpp"

namespace rune {

/// An element of the view being built. It is valid only inside that view.
///
/// Rune consumes elements by value, so `El` is move-only and its builders need an rvalue:
/// write `std::move(card).gap(8)` for a named element. Using a moved-from element throws.
class [[nodiscard]] El {
public:
    /// Takes ownership of an element id that the ABI returned.
    static El adopt(std::uint32_t id) { return El(id); }

    /// Gives the id back to the ABI and leaves this element moved-from.
    std::uint32_t release() && {
        if (id_ == 0) {
            throw std::logic_error("element used after it was moved");
        }
        return std::exchange(id_, 0);
    }

    El(El&& other) noexcept : id_(std::exchange(other.id_, 0)) {}
    El& operator=(El&& other) noexcept {
        id_ = std::exchange(other.id_, 0);
        return *this;
    }

    /// Passes the element through `f` and continues with the result, so free functions can join a
    /// chain: `el().with(card).gap(8)`. Rune's El has no such method.
    template <class F>
        requires std::is_invocable_r_v<El, F, El>
    El with(F&& f) && {
        return std::invoke(std::forward<F>(f), std::move(*this));
    }

#include "el_methods.inc"

private:
    explicit El(std::uint32_t id) : id_(id) {}

    template <class F, class... Args>
    El apply(F* function, Args... args) {
        return El(detail::call(function, std::move(*this).release(), std::move(args)...));
    }

    static std::vector<std::uint32_t> release_all(std::vector<El> elements) {
        std::vector<std::uint32_t> ids;
        ids.reserve(elements.size());
        for (auto& element : elements) {
            ids.push_back(std::move(element).release());
        }
        return ids;
    }

    // Rune never issues 0, so it marks a moved-from element.
    std::uint32_t id_;
};

inline El el() { return El::adopt(detail::call(rune_gen_rune__el)); }
inline El col() { return El::adopt(detail::call(rune_gen_rune__col)); }
inline El row() { return El::adopt(detail::call(rune_gen_rune__row)); }

inline El text(std::string_view content) {
    const auto borrowed = detail::utf8(content);
    return El::adopt(detail::call(rune_gen_rune__text, borrowed.ptr, borrowed.len));
}

}  // namespace rune
