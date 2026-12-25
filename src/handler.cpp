#include "rune/handler.hpp"

#include "rune/failure.hpp"

namespace rune::detail {
namespace {

Handler* handler(std::size_t handle) { return reinterpret_cast<Handler*>(handle); }

void release(std::size_t handle) { delete handler(handle); }

void run_handler(std::size_t handle, std::size_t state) {
    guard([&] { handler(handle)->run(reinterpret_cast<void*>(state)); });
}

/// Registration lasts for the process, so it happens before the first handle crosses.
void register_callbacks() {
    static const bool registered = [] {
        rune_set_release(release);
        rune_gen_el_on_press__handler__register(run_handler);
        return true;
    }();
    static_cast<void>(registered);
}

}  // namespace

std::size_t hand_over(Handler* handler) {
    register_callbacks();
    return reinterpret_cast<std::size_t>(handler);
}

}  // namespace rune::detail
