#pragma once

#include <cstdio>
#include <cstdlib>

inline void expect(bool condition, const char* what) {
    if (!condition) {
        std::fprintf(stderr, "failed: %s\n", what);
        std::exit(1);
    }
}

template <class Error, class F>
void expect_throws(F&& body, const char* what) {
    try {
        body();
    } catch (const Error& error) {
        std::fprintf(stderr, "caught: %s\n", error.what());
        return;
    }
    expect(false, what);
}
