#pragma once

#include <cstddef>
#include <functional>
#include <memory>
#include <type_traits>
#include <typeinfo>
#include <utility>

namespace rune::detail {

// The type of a callable's first parameter. It fails for generic lambdas.
template <class R, class Arg, class... Rest>
std::type_identity<Arg> parameter(R (*)(Arg, Rest...));
template <class R, class C, class Arg, class... Rest>
std::type_identity<Arg> parameter(R (C::*)(Arg, Rest...));
template <class R, class C, class Arg, class... Rest>
std::type_identity<Arg> parameter(R (C::*)(Arg, Rest...) const);

template <class F>
    requires requires { &F::operator(); }
auto parameter_of() -> decltype(parameter(&F::operator()));
template <class F>
auto parameter_of() -> decltype(parameter(std::declval<F>()));

template <class F>
using Parameter = decltype(parameter_of<std::decay_t<F>>())::type;

template <class F, class Signature>
inline constexpr bool accepts = false;
template <class F, class R, class... Args>
inline constexpr bool accepts<F, R(Args...)> = std::is_invocable_r_v<R, std::decay_t<F>&, Parameter<F>, Args...>;

/// A callable that takes the app state by reference and then the arguments of `Signature`, such as
/// `[](State& s, bool on) { ... }` for `void(bool)`. Its first parameter names the state type, so it
/// can't be `auto`. A copy of the state would lose the changes.
template <class F, class Signature>
concept StateHandlerFor =
    requires { typename Parameter<F>; } && std::is_lvalue_reference_v<Parameter<F>> && accepts<F, Signature>;

/// A callable that Rust owns through an opaque handle.
class Handler {
public:
    virtual ~Handler() = default;
};

template <class Signature>
class Callable;

template <class R, class... Args>
class Callable<R(Args...)> : public Handler {
public:
    virtual R run(void* state, Args... args) = 0;
};

template <class S, class F, class Signature>
class StateHandler;

template <class S, class F, class R, class... Args>
class StateHandler<S, F, R(Args...)> final : public Callable<R(Args...)> {
public:
    explicit StateHandler(F function) : function_(std::move(function)) {}
    R run(void* state, Args... args) override {
        return std::invoke_r<R>(function_, *static_cast<S*>(state), std::forward<Args>(args)...);
    }

private:
    F function_;
};

/// A handler on its way to Rust. Converting it to a handle, as an ABI call does, gives up ownership.
/// Rust releases it when it drops the element that uses it.
class HandlerArgument {
public:
    explicit HandlerArgument(std::unique_ptr<Handler> handler) : handler_(std::move(handler)) {}
    operator std::size_t() &&;

private:
    std::unique_ptr<Handler> handler_;
};

/// Throws std::logic_error unless the running app keeps its state in this type.
void expect_state(const std::type_info& type);

template <class Signature, StateHandlerFor<Signature> F>
HandlerArgument state_handler(F&& function) {
    using State = std::remove_cvref_t<Parameter<F>>;
    expect_state(typeid(State));
    using Typed = StateHandler<State, std::decay_t<F>, Signature>;
    return HandlerArgument(std::make_unique<Typed>(std::forward<F>(function)));
}

}  // namespace rune::detail
