// The C++ twin of Rune's settings example. A small Settings window whose theme, accent and
// animation speed follow its own controls.

#include <rune/rune.hpp>

#include <algorithm>
#include <array>
#include <cmath>
#include <format>
#include <string>
#include <string_view>
#include <utility>

namespace tok = rune::tok;
using rune::Color, rune::Cx, rune::Drag, rune::El, rune::Tx;
using rune::col, rune::el, rune::row, rune::text;

enum class Appearance { automatic, light, dark };

struct Settings {
    Appearance appearance = Appearance::automatic;
    std::size_t accent = 0;
    bool launch_at_login = true;
    bool menu_bar = true;
    bool sounds = false;
    float speed = 0.5f;  // Slider position from 0 to 1. The middle is the normal speed.
    bool reduce_motion = false;
};

// Everything a component needs to paint itself.
struct Paint {
    rune::Theme t;
    Color accent;
    float hair;
    bool dark;
};

float speed_of(float position) { return std::pow(2.0f, position * 2.0f - 1.0f); }

El setting_row(const Paint& p, std::string_view key, std::string_view label, El control) {
    return row().key(key).h(44).px(tok::space::s3()).center_y().justify_between()
        .radius(tok::radius::md()).label(label)
        .child(text(label).key("label").font(tok::type::body()).color(p.t.text).a11y_hidden())
        .child(std::move(control));
}

El toggle(const Paint& p, bool on) {
    constexpr float w = 38, h = 22, k = 18, inset = (h - k) / 2;
    return el().key("switch").role("switch").size(w, h).radius(h / 2)
        .fill(on ? p.accent : p.t.control_off).motion(tok::motion::snappy())
        .child(el().key("knob").size(k, k).absolute(on ? w - k - inset : inset, inset).radius(k / 2)
            .fill(p.t.knob).shadow(1, 3, p.t.knob_shadow).shadow(0, 0.5f, p.t.edge));
}

El toggle_row(const Paint& p, std::string_view key, std::string_view label, const Settings& s, bool Settings::*field) {
    return setting_row(p, key, label, toggle(p, s.*field).a11y_hidden())
        .hover(p.t.hover).press(p.t.press).focusable(true)
        .on_press([field](Settings& s) { s.*field = !(s.*field); })
        .role("switch").checked(s.*field);
}

template <std::size_t N>
El section(const Paint& p, std::string_view key, std::string_view title, std::array<El, N> rows) {
    auto card = col().key("card").padding(tok::space::s1()).fill(p.t.card).radius(tok::radius::lg())
        .border(p.hair, p.t.card_border).shadow(1, 2, p.t.shadow).shadow(8, 24, p.t.shadow_soft);
    for (std::size_t i = 0; i < N; ++i) {
        card = std::move(card).child(std::move(rows[i]));
        if (i + 1 < N) {
            card = std::move(card).child(el().key(std::format("sep{}", i)).h(p.hair)
                .ml(tok::space::s3()).mr(tok::space::s3()).fill(p.t.separator).a11y_hidden());
        }
    }
    return col().key(key).gap(tok::space::s2())
        .child(text(title).key("header").font(tok::type::section()).color(p.t.text_secondary).ml(tok::space::s3()))
        .child(std::move(card));
}

El segment(const Paint& p, Appearance appearance, std::string_view name, bool selected, float w, float h) {
    return el().key(name).role("segment").label(name).checked(selected).focusable(true)
        .size(w, h).center().radius(tok::radius::sm())
        .hover(selected ? rune::color::transparent() : p.t.hover)
        .on_press([appearance](Settings& s, Tx& tx) {
            s.appearance = appearance;
            tx.color_motion(tok::motion::calm());
        })
        .child(text(name).key("label").font(tok::type::label())
            .color(selected ? p.t.text : p.t.text_secondary).a11y_hidden());
}

El segmented(const Paint& p, Appearance current) {
    constexpr std::array names{"Auto", "Light", "Dark"};  // In the order of Appearance.
    constexpr float w = 205, h = 28, pad = 2, inner = h - 2 * pad, seg = (w - 2 * pad) / 3;
    auto segments = row().key("segments");
    for (std::size_t i = 0; i < names.size(); ++i) {
        const auto appearance = static_cast<Appearance>(i);
        segments = std::move(segments).child(segment(p, appearance, names[i], appearance == current, seg, inner));
    }
    auto indicator = el().key("indicator").size(seg, inner)
        .absolute(pad + static_cast<float>(current) * seg, pad).radius(tok::radius::sm())
        .fill(p.t.indicator).shadow(1, 3, p.t.shadow).shadow(0, 0.5f, p.t.edge)
        .lead(tok::motion::lead(), tok::motion::default_()).a11y_hidden();
    return el().key("segmented").role("segmented").size(w, h).padding(pad).radius(tok::radius::md())
        .fill(p.t.control_track).motion(tok::motion::snappy())
        .child(std::move(indicator)).child(std::move(segments));
}

El swatches(const Paint& p, std::size_t current) {
    constexpr std::array names{"blue", "purple", "pink", "orange", "green", "graphite"};
    constexpr float d = 18, gap = 12, ring_w = 2, ring = d + 2 * (ring_w + 2);
    auto swatches = row().key("swatches").role("radiogroup").label("Accent colour").gap(gap)
        .motion(tok::motion::snappy())
        .child(el().key("ring").size(ring, ring)
            .absolute(static_cast<float>(current) * (d + gap) - (ring - d) / 2, -(ring - d) / 2)
            .radius(ring / 2).border(ring_w, p.accent)
            .lead({.duration = 0.22f, .bounce = 0}, {.duration = 0.28f, .bounce = 0}).a11y_hidden());
    for (std::size_t i = 0; i < names.size(); ++i) {
        swatches = std::move(swatches).child(
            el().key(names[i]).role("radio").label(names[i]).checked(i == current).focusable(true)
                .size(d, d).radius(d / 2).fill(tok::accent(i, p.dark))
                .border(p.hair, rune::alpha(rune::color::black(), p.dark ? 0.0f : 0.08f))
                .on_press([i](Settings& s) { s.accent = i; }));
    }
    return swatches;
}

namespace slider {

constexpr float w = 180, h = 22, knob = 18, bar = 4, travel = w - knob;

float to_value(float x) { return std::clamp((x - knob / 2) / travel, 0.0f, 1.0f); }
float center(float value) { return knob / 2 + value * travel; }
bool on_knob(float x, float value) { return std::abs(x - center(value)) <= knob / 2 + 2; }

// The drag keeps the speed from before the press, to restore it if the drag is cancelled.
void on_drag(Settings& s, Drag& d, Tx& tx) {
    switch (d.phase()) {
        case rune::Phase::Down:
            d.set_data(s.speed);
            // A press on the track animates the knob there.
            if (!on_knob(d.x(), s.speed)) { s.speed = to_value(d.x()); }
            break;
        case rune::Phase::Move: {
            const float grab = on_knob(d.start_x(), d.data()) ? d.start_x() - center(d.data()) : 0;
            s.speed = to_value(d.x() - grab);
            tx.instant();
            break;
        }
        case rune::Phase::Up:
            if (d.cancelled()) { s.speed = d.data(); }
            break;
    }
}

El view(const Paint& p, float value, std::string_view spoken) {
    constexpr float bar_y = (h - bar) / 2;
    return el().key("slider").role("slider").label("Animation speed")
        .range_value(value, 0, 1).range_step(0.05).a11y_value(spoken)
        .on_step([](Settings& s, int steps, Tx&) {
            s.speed = std::clamp(s.speed + static_cast<float>(steps) * 0.05f, 0.0f, 1.0f);
        })
        .size(w, h).motion(tok::motion::snappy()).on_drag(on_drag)
        .child(el().key("track").size(w, bar).absolute(0, bar_y).radius(bar / 2).fill(p.t.control_off).a11y_hidden())
        .child(el().key("fill").size(center(value), bar).absolute(0, bar_y).radius(bar / 2).fill(p.accent).a11y_hidden())
        .child(el().key("knob").size(knob, knob).absolute(value * travel, (h - knob) / 2).radius(knob / 2)
            .fill(p.t.knob).shadow(1, 3, p.t.knob_shadow).shadow(0, 0.5f, p.t.edge).a11y_hidden());
}

}  // namespace slider

El speed_control(const Paint& p, float value) {
    const auto speed = std::format("{:.2f}×", speed_of(value));
    return row().key("speed-control").gap(tok::space::s3()).center_y()
        .child(slider::view(p, value, speed))
        .child(text(speed).key("value").w(40).font(tok::type::mono_caption())
            .color(p.t.text_secondary).align(rune::Align::End).a11y_hidden());
}

El view(const Settings& s, Cx& cx) {
    const bool dark = s.appearance == Appearance::automatic ? cx.system_dark() : s.appearance == Appearance::dark;
    cx.reduced_motion(s.reduce_motion);
    cx.time_scale(speed_of(s.speed));
    const Paint p{tok::theme(dark), tok::accent(s.accent, dark), 1 / cx.env().scale, dark};

    auto titlebar = row().key("titlebar").h(40).w_full().center()
        .child(text("Settings").key("title").font(tok::type::title()).color(p.t.text));
    auto appearance = section(p, "appearance", "Appearance", std::array{
        setting_row(p, "theme", "Theme", segmented(p, s.appearance)),
        setting_row(p, "accent", "Accent colour", swatches(p, s.accent)),
    });
    auto general = section(p, "general", "General", std::array{
        toggle_row(p, "login", "Launch at login", s, &Settings::launch_at_login),
        toggle_row(p, "menubar", "Show in menu bar", s, &Settings::menu_bar),
        toggle_row(p, "sounds", "Play sounds", s, &Settings::sounds),
    });
    auto motion = section(p, "motion", "Motion", std::array{
        setting_row(p, "speed", "Animation speed", speed_control(p, s.speed)),
        toggle_row(p, "reduce", "Reduce motion", s, &Settings::reduce_motion),
    });
    return col().key("window").role("window").fill(p.t.bg)
        .child(std::move(titlebar))
        .child(col().key("content").grow(1).px(tok::space::s6()).pt(tok::space::s1()).pb(tok::space::s6())
            .gap(tok::space::s6()).clip_fade(0, tok::space::s1(), 0, tok::space::s6())
            .child(std::move(appearance)).child(std::move(general)).child(std::move(motion)));
}

int main() {
    rune::run<Settings>({
        .title = "Settings",
        .size = {620, 520},
        .view = view,
        .scenes = {
            {"default", [](Settings&) {}},
            {"light", [](Settings& s) { s.appearance = Appearance::light; }},
            {"dark", [](Settings& s) { s.appearance = Appearance::dark; }},
            {"reduced-motion", [](Settings& s) { s.reduce_motion = true; }},
            {"toggles-off", [](Settings& s) { s.launch_at_login = s.menu_bar = s.sounds = false; }},
            {"accent-pink", [](Settings& s) { s.accent = 2; }},
            {"slow", [](Settings& s) { s.speed = 0; }},
        },
    });
}
