#include <rune/text.hpp>

#include <stdexcept>
#include <string_view>

#include "expect.hpp"

using namespace std::string_view_literals;

int main() {
    for (const auto text : {""sv, "plain"sv, "a\0b"sv, "\xC2\x80"sv, "\xDF\xBF"sv, "\xE0\xA0\x80"sv, "\xED\x9F\xBF"sv,
                            "\xEE\x80\x80"sv, "\xF0\x90\x80\x80"sv, "\xF4\x8F\xBF\xBF"sv, "año 🎉"sv}) {
        expect(rune::detail::utf8(text).len == text.size(), "valid text is accepted");
    }
    for (const auto text : {"\x80"sv, "\xC0\x80"sv, "\xC1\xBF"sv, "\xC3"sv, "\xC3("sv, "\xE0\x9F\xBF"sv,
                            "\xE2\x82"sv, "\xE2\x82("sv, "\xED\xA0\x80"sv, "\xF0\x8F\xBF\xBF"sv, "\xF0\x9F\x8E"sv,
                            "\xF4\x90\x80\x80"sv, "\xF5\x80\x80\x80"sv, "\xFF"sv}) {
        expect_throws<std::invalid_argument>([&] { rune::detail::utf8(text); }, "invalid text is rejected");
    }
}
