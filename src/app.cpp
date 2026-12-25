#include "rune/app.hpp"

#include <cstdint>
#include <stdexcept>

namespace rune::detail {
namespace {

// The ABI registers its callbacks once per process and gives them no user data.
AnyApp* running = nullptr;

class RunningScope {
public:
    explicit RunningScope(AnyApp& app) {
        if (running != nullptr) {
            throw std::logic_error("an app is already running");
        }
        running = &app;
    }
    ~RunningScope() { running = nullptr; }
    RunningScope(const RunningScope&) = delete;
    RunningScope& operator=(const RunningScope&) = delete;
};

void* pointer(std::size_t handle) { return reinterpret_cast<void*>(handle); }

std::size_t on_init() {
    return guard([] { return reinterpret_cast<std::size_t>(running->make_state()); });
}

std::uint32_t on_view(std::size_t state, void* handle) {
    return guard([&] {
        Cx cx(handle);
        return running->view(pointer(state), cx).release();
    });
}

void on_scene(std::uint32_t index, std::size_t state) {
    guard([&] { running->apply_scene(index, pointer(state)); });
}

constexpr rune_callbacks_t callbacks{
    .init = on_init, .view = on_view, .scene = on_scene, .setup = nullptr, .poll = nullptr, .on_key = nullptr};

void* build_spec(const Window& window) {
    std::vector<rune_utf8_t> scenes;
    for (const auto& name : window.scenes) {
        scenes.push_back(utf8(name));
    }
    const auto min_size = window.min_size.value_or(Size{});
    const rune_spec_t spec{
        .title = utf8(window.title),
        .width = window.size.width,
        .height = window.size.height,
        .scenes = scenes.data(),
        .scene_count = scenes.size(),
        .has_min_size = window.min_size.has_value(),
        .min_width = min_size.width,
        .min_height = min_size.height,
        .fonts = nullptr,
        .font_count = 0,
        .sans = utf8(window.families.sans),
        .mono = utf8(window.families.mono),
    };
    if (scenes.size() > rune_scene_limit()) {
        throw std::invalid_argument("too many scenes, the limit is " + std::to_string(rune_scene_limit()));
    }
    return rune_build_spec(&callbacks, &spec);
}

}  // namespace

void run(AnyApp& app, const Window& window) {
    const RunningScope scope(app);
    call(rune_run, build_spec(window));
}

void expect_state(const std::type_info& type) {
    if (running == nullptr) {
        throw std::logic_error("handlers can only be created inside a view");
    }
    if (type != running->state_type()) {
        throw std::logic_error(std::string("handler takes ") + type.name() + ", but the app state is " +
                               running->state_type().name());
    }
}

}  // namespace rune::detail
