#pragma once

#include <cstddef>

#include "rune/failure.hpp"
#include "rune/handler.hpp"

namespace rune::detail {

/// Registers a function for each callback that the generated methods use.
void register_generated_callbacks();

inline void* pointer(std::size_t handle) { return reinterpret_cast<void*>(handle); }

template <class Signature>
Callable<Signature>& callable(std::size_t handle) {
    return static_cast<Callable<Signature>&>(*static_cast<Handler*>(pointer(handle)));
}

}  // namespace rune::detail
