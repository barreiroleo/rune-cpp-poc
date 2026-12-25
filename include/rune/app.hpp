#pragma once

#include <concepts>
#include <cstddef>
#include <functional>
#include <memory>
#include <optional>
#include <string>
#include <type_traits>
#include <typeinfo>
#include <utility>
#include <vector>

#include "el.hpp"

namespace rune {

struct Size {
    float width;
    float height;
};

/// Font family names, as CSS lists.
struct Families {
    std::string sans = "Inter";
    std::string mono = "ui-monospace";
};

/// A named starting state, for the `--scene` argument.
template <class S>
struct Scene {
    std::string name;
    std::function<void(S&)> apply;
};

/// The function that builds the interface from the state. It can also take a `Cx&`.
template <class S>
class View {
public:
    template <class F>
        requires(!std::same_as<std::remove_cvref_t<F>, View> && std::is_invocable_r_v<El, F&, const S&, Cx&>)
    View(F&& function) : function_(std::forward<F>(function)) {}

    template <class F>
        requires(!std::same_as<std::remove_cvref_t<F>, View> && std::is_invocable_r_v<El, F&, const S&>)
    View(F&& function) : function_([f = std::forward<F>(function)](const S& state, Cx&) mutable { return f(state); }) {}

    El operator()(const S& state, Cx& cx) const { return function_(state, cx); }

private:
    std::function<El(const S&, Cx&)> function_;
};

template <class S>
struct App {
    std::string title;
    Size size;
    std::function<S()> init = [] { return S{}; };
    View<S> view;
    std::vector<Scene<S>> scenes = {};
    std::optional<Size> min_size = {};
    Families families = {};
};

namespace detail {

struct Window {
    std::string title;
    Size size;
    std::optional<Size> min_size;
    Families families;
    std::vector<std::string> scenes;
};

/// An app with its state type erased, which is all the C callbacks can see.
class AnyApp {
public:
    virtual ~AnyApp() = default;
    virtual const std::type_info& state_type() const = 0;
    virtual void* make_state() = 0;
    virtual El view(const void* state, Cx& cx) = 0;
    virtual void apply_scene(std::size_t index, void* state) = 0;
};

template <class S>
class TypedApp final : public AnyApp {
public:
    explicit TypedApp(App<S> app) : app_(std::move(app)) {}

    const std::type_info& state_type() const override { return typeid(S); }
    void* make_state() override { return states_.emplace_back(std::make_unique<S>(app_.init())).get(); }
    El view(const void* state, Cx& cx) override { return app_.view(*static_cast<const S*>(state), cx); }
    void apply_scene(std::size_t index, void* state) override { app_.scenes.at(index).apply(*static_cast<S*>(state)); }

private:
    App<S> app_;
    // Rust holds bare pointers to these until the app stops running.
    std::vector<std::unique_ptr<S>> states_;
};

void run(AnyApp& app, const Window& window);

}  // namespace detail

/// Runs the app until its window closes. Call it on the main thread, one app at a time.
/// Rethrows an exception from the view or a handler, and throws Panic if Rune fails.
/// Rune reads the process arguments, so `--snap out.png` renders without a window.
template <class S>
void run(App<S> app) {
    detail::Window window{app.title, app.size, app.min_size, app.families, {}};
    for (const auto& scene : app.scenes) {
        window.scenes.push_back(scene.name);
    }
    detail::TypedApp<S> typed(std::move(app));
    detail::run(typed, window);
}

}  // namespace rune
