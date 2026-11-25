include(FetchContent)

# Catch2 v3.16.1, pinned by commit.
FetchContent_Declare(
  Catch2
  GIT_REPOSITORY https://github.com/catchorg/Catch2.git
  GIT_TAG 08092139210881f01a34e60c5f2fd6afa0ea4024 # v3.16.1
  SYSTEM)
FetchContent_MakeAvailable(Catch2)
list(APPEND CMAKE_MODULE_PATH ${catch2_SOURCE_DIR}/extras)
include(Catch)

# C++ has no JSON reader in the standard library, so CMake reads the golden
# fixture at configure time and writes its values into a header.
set(GOLDEN_JSON ${PROJECT_SOURCE_DIR}/../tests/golden/lhc_constants.json)
set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS ${GOLDEN_JSON})
file(READ ${GOLDEN_JSON} golden)
foreach(key bx_per_orbit orbits_per_ls_log2 orbits_per_ls bx_per_ls
            bunch_clock_hz bx_period_ns orbit_hz ls_duration_s)
  string(JSON GOLDEN_${key} GET "${golden}" ${key})
endforeach()
string(JSON n_cases LENGTH "${golden}" lumisection_of_orbit)
math(EXPR last_case "${n_cases} - 1")
set(GOLDEN_LS_CASES "")
foreach(i RANGE ${last_case})
  string(JSON orbit GET "${golden}" lumisection_of_orbit ${i} orbit_index)
  string(JSON ls GET "${golden}" lumisection_of_orbit ${i} ls)
  string(APPEND GOLDEN_LS_CASES "    LsCase{${orbit}ULL, ${ls}ULL},\n")
endforeach()
configure_file(golden_lhc.hpp.in ${CMAKE_CURRENT_BINARY_DIR}/generated/golden_lhc.hpp @ONLY)

add_executable(l1emu_tests test_lhc.cpp)
target_include_directories(l1emu_tests PRIVATE ${CMAKE_CURRENT_BINARY_DIR}/generated)
target_link_libraries(l1emu_tests PRIVATE l1emu_core Catch2::Catch2WithMain)
catch_discover_tests(l1emu_tests)
