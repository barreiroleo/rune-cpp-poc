set(click "${CMAKE_CURRENT_SOURCE_DIR}/click.json")

add_executable(text_test text_test.cpp)
target_link_libraries(text_test PRIVATE rune::rune)
add_test(NAME text COMMAND text_test)

add_executable(boundary_test boundary_test.cpp)
target_link_libraries(boundary_test PRIVATE rune::rune)
# Rune registers its callbacks per process, and reads its arguments, so each case is a process.
foreach(case IN ITEMS handlers_are_released handler_throws view_throws moved_element nested_view_failure
                      rust_panic wrong_state invalid_text escaped_element nested_run run_twice)
  add_test(NAME boundary.${case} COMMAND boundary_test --script "${click}" --snap "${case}.png")
  set_tests_properties(boundary.${case} PROPERTIES ENVIRONMENT "RUNE_TEST_CASE=${case}")
endforeach()

set(HELLO_RUST "" CACHE FILEPATH "hello_rust built from rune-dotnet, to compare hello with")
if(HELLO_RUST)
  foreach(case IN ITEMS initial on click)
    add_test(NAME hello.${case} COMMAND "${CMAKE_CURRENT_SOURCE_DIR}/compare_hello.sh"
             "$<TARGET_FILE:hello>" "${HELLO_RUST}" ${case} "${click}")
  endforeach()
endif()

# For builds with -fsanitize=address.
get_property(tests DIRECTORY PROPERTY TESTS)
set_property(TEST ${tests} APPEND PROPERTY ENVIRONMENT "LSAN_OPTIONS=suppressions=${CMAKE_CURRENT_SOURCE_DIR}/lsan.supp")
