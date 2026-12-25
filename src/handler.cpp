#include "rune/handler.hpp"

#include "el_callbacks.hpp"
#include "rune/rune_capi.h"

namespace rune::detail {
namespace {

void release(std::size_t handle) { delete static_cast<Handler*>(pointer(handle)); }

/// Registration lasts for the process, so it happens before the first handle crosses.
void register_callbacks() {
    static const bool registered = [] {
        rune_set_release(release);
        register_el_callbacks();
        return true;
    }();
    static_cast<void>(registered);
}

}  // namespace

HandlerArgument::operator std::size_t() && {
    register_callbacks();
    return reinterpret_cast<std::size_t>(handler_.release());
}

}  // namespace rune::detail
