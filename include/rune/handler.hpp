#pragma once

#include <concepts>
#include <cstddef>
#include <functional>
#include <type_traits>
#include <typeinfo>
#include <utility>

namespace rune {
namespace detail {

template <class R, class Arg>
std::type_identity<Arg> parameter(R (*)(Arg));
template <class R, class C, class Arg>
std::type_identity<Arg> parameter(R (C::*)(Arg));
template <class R, class C, class Arg>
std::type_identity<Arg> parameter(R (C::*)(Arg) const);

template <class F>
    requires requires { &F::operator(); }
auto parameter_of() -> decltype(parameter(&F::operator()));
template <class F>
auto parameter_of() -> decltype(parameter(std::declval<F>()));

template <class F>
using Parameter = decltype(parameter_of<std::decay_t<F>>())::type;

/// A callable that Rust owns through an opaque handle.
class Handler {
public:
    virtual ~Handler() = default;
    virtual void run(void* state) = 0;
};

template <class S, class F>
class StateHandler final : public Handler {
public:
    explicit StateHandler(F function) : function_(std::move(function)) {}
    void run(void* state) override { std::invoke(function_, *static_cast<S*>(state)); }

private:
    F function_;
};

/// Throws std::logic_error unless the running app keeps its state in this type.
void expect_state(const std::type_info& type);

/// Gives up ownership of `handler`. Rust releases it when it drops the element that uses it.
std::size_t hand_over(Handler* handler);

}  // namespace detail

/// A callable whose only parameter is a reference to the app state, such as `[](State& s) { ... }`.
/// The parameter names the state type, so it can't be `auto`. A copy would lose the changes.
template <class F>
concept StateFunction = requires { typename detail::Parameter<F>; } && std::is_lvalue_reference_v<detail::Parameter<F>>;

namespace detail {

template <StateFunction F>
std::size_t state_handler(F&& function) {
    using State = std::remove_cvref_t<Parameter<F>>;
    expect_state(typeid(State));
    return hand_over(new StateHandler<State, std::decay_t<F>>(std::forward<F>(function)));
}

}  // namespace detail
}  // namespace rune
