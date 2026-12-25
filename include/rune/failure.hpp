#pragma once

#include <atomic>
#include <cstdint>
#include <exception>
#include <stdexcept>
#include <type_traits>
#include <utility>

#include "rune_capi.h"

namespace rune {

/// A Rust panic inside a Rune call.
class Panic : public std::runtime_error {
public:
    using std::runtime_error::runtime_error;
};

namespace detail {

/// Throws the failure that Rune recorded on this thread, if there is one.
void throw_failure();

/// Keeps `error` until Rust unwinds to the Rune call that C++ made, which throws it.
/// Terminates when there is no such call, as on a thread that Rust started.
void defer(std::exception_ptr error) noexcept;

inline void check_failure() {
    // Rust owns the counter as an atomic. It covers every thread, so the usual case is one load.
    static auto* const pending = const_cast<std::uint32_t*>(rune_pending());
    if (std::atomic_ref(*pending).load(std::memory_order_acquire) != 0) {
        throw_failure();
    }
}

/// Calls an ABI function and throws if it failed. Every ABI call that can fail goes through here.
template <class R, class... Params, class... Args>
R call(R (*function)(Params...), Args... args) {
    if constexpr (std::is_void_v<R>) {
        function(std::move(args)...);
        check_failure();
    } else {
        R result = function(std::move(args)...);
        check_failure();
        return result;
    }
}

/// Runs the body of a callback. Exceptions must not reach Rust's frames.
template <class F>
std::invoke_result_t<F> guard(F&& body) noexcept {
    try {
        return body();
    } catch (...) {
        defer(std::current_exception());
        return std::invoke_result_t<F>();
    }
}

}  // namespace detail
}  // namespace rune
