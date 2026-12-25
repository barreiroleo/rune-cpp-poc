// The C++ twin of Rune's todo example. A list with state: keyed rows you can add, tick off and
// remove. Rows animate in and out on their own and the progress bar springs to its new width; the
// view only says where things are.

#include <rune/rune.hpp>

#include <algorithm>
#include <format>
#include <string>
#include <vector>

namespace tok = rune::tok;
using rune::col, rune::el, rune::El, rune::row, rune::text;

struct Todo {
    unsigned id;
    std::string title;
    bool done;
};

struct State {
    std::vector<Todo> todos{{0, "Write the view", true}, {1, "Run it headless", false}, {2, "Ship it", false}};
    unsigned next = 3;
};

El todo_row(const Todo& todo, const rune::Theme& t) {
    auto check = el().key("check").size(16, 16).radius(8)
        .fill(todo.done ? tok::accent(0, true) : t.control_off)
        .on_press([id = todo.id](State& s) {
            const auto found = std::ranges::find(s.todos, id, &Todo::id);
            if (found != s.todos.end()) { found->done = !found->done; }
        });
    auto title = text(todo.title).font(tok::type::body()).grow(1)
        .color(todo.done ? t.text_secondary : t.text);
    auto remove = text("Remove").font(tok::type::label()).color(t.text_secondary)
        .on_press([id = todo.id](State& s) { std::erase_if(s.todos, [&](const Todo& t) { return t.id == id; }); });
    return row().key(std::format("todo-{}", todo.id)).h(36).px(12).gap(12).center_y()
        .radius(tok::radius::sm()).fill(t.card)
        .child(std::move(check)).child(std::move(title)).child(std::move(remove));
}

El progress(std::size_t done, std::size_t total, const rune::Theme& t) {
    const float width = 312.0f * static_cast<float>(done) / static_cast<float>(std::max<std::size_t>(total, 1));
    return el().key("track").w_full().h(4).radius(2).fill(t.control_off).child(
        el().key("bar").w(width).h(4).radius(2).fill(tok::accent(0, true))
            .motion({.duration = 0.4f, .bounce = 0.2f}));
}

El view(const State& s) {
    const auto t = tok::theme(true);
    auto list = col().key("list").gap(4);
    for (const auto& todo : s.todos) {
        list = std::move(list).child(todo_row(todo, t));
    }
    auto add = text("Add a todo").key("add").font(tok::type::label()).color(tok::accent(0, true))
        .on_press([](State& s) {
            s.todos.push_back({s.next, std::format("Todo {}", s.next + 1), false});
            ++s.next;
        });
    const auto done = static_cast<std::size_t>(std::ranges::count_if(s.todos, &Todo::done));
    return col().w_full().h_full().padding(24).gap(12).fill(t.bg)
        .child(progress(done, s.todos.size(), t))
        // Past what the window holds, the list scrolls, following new rows, and "Add" stays.
        .child(std::move(list).scroll({.stick_bottom = true}).shrink().min_h(0))
        .child(std::move(add));
}

int main() { rune::run<State>({.title = "Todo", .size = {360, 240}, .view = view}); }
