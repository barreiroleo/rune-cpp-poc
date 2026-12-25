#include "rune/failure.hpp"

#include <string>
#include <utility>

namespace rune::detail {
namespace {

// The kinds that rune_take_failure returns, besides 0 for none.
constexpr std::uint32_t failed_callback = 1;

thread_local std::exception_ptr deferred;

}  // namespace

void throw_failure() {
    rune_utf8_t message{};
    const auto kind = rune_take_failure(&message);
    if (kind == 0) {
        return;  // The failure belongs to another thread.
    }
    if (kind == failed_callback) {
        std::rethrow_exception(std::exchange(deferred, nullptr));
    }
    throw Panic(std::string(reinterpret_cast<const char*>(message.ptr), message.len));
}

void defer(std::exception_ptr error) noexcept {
    deferred = error;
    if (!rune_fail_callback()) {
        std::rethrow_exception(error);  // Leaves a noexcept function, so it terminates with the error.
    }
}

}  // namespace rune::detail
