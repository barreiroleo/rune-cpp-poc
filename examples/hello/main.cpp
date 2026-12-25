// The C++ twin of Rune's hello example: one piece of state, a view of it, and a switch that flips it
// on a spring. `--snap hello.png --scene on` renders it without a window.

#include <rune/rune.hpp>

namespace tok = rune::tok;
using rune::col, rune::el, rune::El, rune::text;

struct State {
    bool on = false;
};

El view(const State& s) {
    const auto t = tok::theme(true);
    auto label = text(s.on ? "Lights on" : "Lights off").font(tok::type::title()).color(t.text);
    auto knob = el().key("knob").size(18, 18).radius(9).fill(t.knob).absolute(s.on ? 18 : 2, 2);
    // Screen readers hear "Lights, switch, on": the label names it, `checked` says its state.
    auto toggle = el().key("switch").role("switch").label("Lights").checked(s.on).focusable(true)
        .size(38, 22).radius(11)
        .fill(s.on ? tok::accent(0, true) : t.control_off)
        .motion(tok::motion::snappy())
        .on_press([](State& s) { s.on = !s.on; })
        .child(std::move(knob));
    return col().w_full().h_full().center().gap(16).fill(t.bg)
        .child(std::move(label)).child(std::move(toggle));
}

int main() {
    rune::run<State>({
        .title = "Hello",
        .size = {320, 200},
        .view = view,
        .scenes = {{"on", [](State& s) { s.on = true; }}},
    });
}
