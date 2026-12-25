#pragma once

#include "failure.hpp"
#include "types.hpp"

namespace rune {

/// What a handler asks of Rune besides changing the state. It is valid only during the handler.
class Tx {
public:
    explicit Tx(void* handle) : handle_(handle) {}
    Tx(const Tx&) = delete;
    Tx& operator=(const Tx&) = delete;

    /// Applies this change without animating it.
    void instant() { detail::call(rune_gen_tx_instant, handle_); }
    /// Animates the colors that this change sets.
    void color_motion(Spring spring) { detail::call(rune_gen_tx_color_motion, handle_, spring); }

private:
    void* handle_;
};

}  // namespace rune
