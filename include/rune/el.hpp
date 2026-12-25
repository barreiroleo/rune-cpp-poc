#pragma once

#include <cstdint>
#include <stdexcept>
#include <string_view>
#include <utility>

#include "failure.hpp"
#include "handler.hpp"
#include "rune_capi.h"
#include "text.hpp"
#include "tokens.hpp"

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

    El w_full() && { return apply(rune_gen_el_w_full); }
    El h_full() && { return apply(rune_gen_el_h_full); }
    El size(float width, float height) && { return apply(rune_gen_el_size, width, height); }
    El absolute(float left, float top) && { return apply(rune_gen_el_absolute, left, top); }
    El center() && { return apply(rune_gen_el_center); }
    El gap(float gap) && { return apply(rune_gen_el_gap, gap); }

    El fill(Color color) && { return apply(rune_gen_el_fill, color); }
    El color(Color color) && { return apply(rune_gen_el_color, color); }
    El radius(float radius) && { return apply(rune_gen_el_radius, radius); }
    El font(TextStyle style) && { return apply(rune_gen_el_font, style.handle); }
    El motion(Spring spring) && { return apply(rune_gen_el_motion, spring); }

    El key(std::string_view key) && { return apply_text(rune_gen_el_key, key); }
    El role(std::string_view role) && { return apply_text(rune_gen_el_role, role); }
    El label(std::string_view label) && { return apply_text(rune_gen_el_label, label); }
    El checked(bool on) && { return apply(rune_gen_el_checked, on); }
    El focusable(bool on) && { return apply(rune_gen_el_focusable, on); }

    El child(El child) && { return apply(rune_gen_el_child, std::move(child).release()); }

    /// `handler` runs on a press with the app state, as in `[](State& s) { s.on = !s.on; }`.
    template <StateFunction F>
    El on_press(F&& handler) && {
        return apply(rune_gen_el_on_press, detail::state_handler(std::forward<F>(handler)));
    }

private:
    explicit El(std::uint32_t id) : id_(id) {}

    template <class F, class... Args>
    El apply(F* function, Args... args) {
        return El(detail::call(function, std::move(*this).release(), args...));
    }

    template <class F>
    El apply_text(F* function, std::string_view text) {
        const auto borrowed = detail::utf8(text);
        return apply(function, borrowed.ptr, borrowed.len);
    }

    // Rune never issues 0, so it marks a moved-from element.
    std::uint32_t id_;
};

inline El el() { return El::adopt(detail::call(rune_gen_rune__el)); }
inline El col() { return El::adopt(detail::call(rune_gen_rune__col)); }

inline El text(std::string_view content) {
    const auto borrowed = detail::utf8(content);
    return El::adopt(detail::call(rune_gen_rune__text, borrowed.ptr, borrowed.len));
}

}  // namespace rune
