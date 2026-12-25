// Failures and lifetimes across the Rust boundary. RUNE_TEST_CASE picks the case.

#include <rune/rune.hpp>

#include <array>
#include <map>
#include <memory>
#include <optional>
#include <stdexcept>
#include <string>

#include "expect.hpp"

using rune::el, rune::El;

struct State {
    int presses = 0;
};

struct Other {};

struct HandlerError : std::runtime_error {
    using std::runtime_error::runtime_error;
};

// Generic, by-value and wrong-arity handlers are compile errors.
static_assert(rune::detail::StateHandlerFor<decltype([](State&) {}), void()>);
static_assert(rune::detail::StateHandlerFor<decltype([](const State&) mutable noexcept {}), void()>);
static_assert(rune::detail::StateHandlerFor<void (*)(State&), void()>);
static_assert(!rune::detail::StateHandlerFor<decltype([](State) {}), void()>);
static_assert(!rune::detail::StateHandlerFor<decltype([](auto&) {}), void()>);
static_assert(!rune::detail::StateHandlerFor<decltype([] {}), void()>);
static_assert(!rune::detail::StateHandlerFor<decltype([](State&) {}), bool()>);

// click.json presses the element with the key "switch", and Rune exits if there is none.
El target() { return el().key("switch").size(100, 100); }

template <class F>
El button(F&& handler) {
    return target().on_press(std::forward<F>(handler));
}

void run(rune::View<State> view) {
    rune::run<State>({.title = "Test", .size = {200, 200}, .view = std::move(view)});
}

void handlers_are_released() {
    const auto token = std::make_shared<int>();
    int presses = 0;
    run([&](const State& s) {
        presses = s.presses;
        return button([token](State& s) { ++s.presses; });
    });
    expect(presses == 1, "the view sees the press");
    expect(token.use_count() == 1, "every handler is destroyed");
}

void handler_arguments() {
    bool hovered = false;
    int presses = 0;
    const auto interactive = [&](El e) {
        return std::move(e)
            .on_hover_change([&](State&, bool on, rune::Tx&) { hovered |= on; })
            .on_press([&](State&, rune::Tx& tx) { tx.instant(); ++presses; });
    };
    run([&](const State&) { return target().with(interactive); });
    expect(hovered, "the hover handler gets its argument");
    expect(presses == 1, "the press handler can use Tx");
}

void handle_results() {
    std::array<float, 2> size{};
    std::optional<std::string> hovered;
    std::optional<std::string> missing = "unset";
    run([&](const State&, rune::Cx& cx) {
        size = cx.window_size();
        return button([&](State&, rune::Tx& tx) {
            hovered = tx.hovered();
            missing = tx.key_context_value("missing");
        });
    });
    expect(size == std::array{200.0f, 200.0f}, "an array result arrives in order");
    expect(hovered == "switch", "a text result is copied");
    expect(!missing, "a missing result is empty");
}

void handler_throws() {
    expect_throws<HandlerError>([] { run([](const State&) { return button([](State&) { throw HandlerError("handler"); }); }); },
                                "run rethrows the handler's exception");
}

void view_throws() {
    expect_throws<HandlerError>([] { run([](const State&) -> El { throw HandlerError("view"); }); },
                                "run rethrows the view's exception");
}

void moved_element() {
    expect_throws<std::logic_error>([] {
        run([](const State&) {
            auto child = el();
            auto first = el().child(std::move(child));
            return std::move(first).child(std::move(child));
        });
    }, "a moved-from element throws");
}

void nested_view_failure() {
    bool recovered = false;
    run([&](const State&) {
        try {
            return el().label("\xFF");
        } catch (const std::invalid_argument&) {
            recovered = true;
            return target();
        }
    });
    expect(recovered, "a view can recover from a failure");
}

void rust_panic() {
    // The ABI hands out each element once, so a second use of its id panics in Rust.
    expect_throws<rune::Panic>([] {
        run([](const State&) {
            const auto id = el().release();
            auto parent = el().child(El::adopt(id));
            return std::move(parent).child(El::adopt(id));
        });
    }, "a Rust panic becomes an exception");
}

void wrong_state() {
    expect_throws<std::logic_error>([] { run([](const State&) { return button([](Other&) {}); }); },
                                    "a handler for another state type throws");
}

void invalid_text() {
    expect_throws<std::invalid_argument>([] { run([](const State&) { return rune::text("\xFF"); }); },
                                         "invalid text throws");
}

void escaped_element() {
    std::optional<El> kept;
    expect_throws<rune::Panic>([&] {
        run([&](const State& s) {
            if (s.presses == 0) {
                kept.emplace(el());
                return button([](State& s) { ++s.presses; });
            }
            return el().child(std::move(*kept));
        });
    }, "an element kept past its view throws");
}

void nested_run() {
    expect_throws<std::logic_error>([] { run([](const State&) { run([](const State&) { return el(); }); return el(); }); },
                                    "an app can't run inside another");
}

void run_twice() {
    expect_throws<HandlerError>([] { run([](const State&) -> El { throw HandlerError("first"); }); }, "the first run fails");
    bool viewed = false;
    run([&](const State&) { viewed = true; return target(); });
    expect(viewed, "a second app runs its own view");
}

int main() {
    const std::map<std::string, void (*)()> cases{
        {"handlers_are_released", handlers_are_released}, {"handler_arguments", handler_arguments},
        {"handle_results", handle_results}, {"handler_throws", handler_throws},
        {"view_throws", view_throws}, {"moved_element", moved_element},
        {"nested_view_failure", nested_view_failure}, {"rust_panic", rust_panic},
        {"wrong_state", wrong_state}, {"invalid_text", invalid_text}, {"escaped_element", escaped_element},
        {"nested_run", nested_run}, {"run_twice", run_twice},
    };
    const char* name = std::getenv("RUNE_TEST_CASE");
    expect(name != nullptr && cases.contains(name), "RUNE_TEST_CASE names a case");
    cases.at(name)();
}
