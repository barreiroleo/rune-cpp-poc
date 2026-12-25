set(click "${CMAKE_CURRENT_SOURCE_DIR}/click.json")

add_executable(text_test text_test.cpp)
target_link_libraries(text_test PRIVATE rune::rune)
add_test(NAME text COMMAND text_test)

add_executable(boundary_test boundary_test.cpp)
target_link_libraries(boundary_test PRIVATE rune::rune)
# Rune registers its callbacks per process, and reads its arguments, so each case is a process.
foreach(case IN ITEMS handlers_are_released handler_arguments handle_results handler_throws view_throws moved_element nested_view_failure
                      rust_panic wrong_state invalid_text escaped_element nested_run run_twice)
  add_test(NAME boundary.${case} COMMAND boundary_test --script "${click}" --snap "${case}.png")
  set_tests_properties(boundary.${case} PROPERTIES ENVIRONMENT "RUNE_TEST_CASE=${case}")
endforeach()

set(RUST_TWINS "" CACHE PATH "Directory with the Rust twins of the examples, built from rune-dotnet")
if(RUST_TWINS)
  function(compare_twin example case)
    add_test(NAME ${example}.${case} COMMAND "${CMAKE_CURRENT_SOURCE_DIR}/compare_twin.sh"
             "$<TARGET_FILE:${example}>" "${RUST_TWINS}/${example}_rust" ${example}-${case} ${ARGN})
  endfunction()
  compare_twin(hello initial)
  compare_twin(hello on --scene on)
  compare_twin(hello click --script "${click}")
  compare_twin(todo initial)
  # The script presses rows that the default window scrolls out of view.
  set(todo_script --size 360x480 --script "${CMAKE_CURRENT_SOURCE_DIR}/todo.json")
  compare_twin(todo edit ${todo_script})
  compare_twin(todo moving ${todo_script} --at 1.35)
  compare_twin(settings initial)
  foreach(scene IN ITEMS light dark reduced-motion toggles-off accent-pink slow)
    compare_twin(settings ${scene} --scene ${scene})
  endforeach()
  set(settings_script --script "${CMAKE_CURRENT_SOURCE_DIR}/settings.json")
  compare_twin(settings edit ${settings_script})
  compare_twin(settings dragging ${settings_script} --at 1.35)
endif()

# For builds with -fsanitize=address.
get_property(tests DIRECTORY PROPERTY TESTS)
set_property(TEST ${tests} APPEND PROPERTY ENVIRONMENT "LSAN_OPTIONS=suppressions=${CMAKE_CURRENT_SOURCE_DIR}/lsan.supp")
