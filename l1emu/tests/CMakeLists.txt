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

# Provenance golden vectors (tests/golden/provenance/), read at configure time
# like the timing constants above. Strings that can hold any character travel
# as hex, so neither CMake's list separator nor C++ escaping can alter them.
set(PROVENANCE_GOLDEN ${PROJECT_SOURCE_DIR}/../tests/golden/provenance)
foreach(f canonical invalid numbers dataset_files)
  set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS ${PROVENANCE_GOLDEN}/${f}.json)
  file(READ ${PROVENANCE_GOLDEN}/${f}.json golden_${f})
  string(JSON n_${f} LENGTH "${golden_${f}}" cases)
  math(EXPR last_${f} "${n_${f}} - 1")
endforeach()

set(GOLDEN_CANONICAL_CASES "")
foreach(i RANGE ${last_canonical})
  string(JSON name GET "${golden_canonical}" cases ${i} name)
  string(JSON input GET "${golden_canonical}" cases ${i} input_json)
  string(JSON canonical GET "${golden_canonical}" cases ${i} canonical)
  string(JSON digest GET "${golden_canonical}" cases ${i} sha256)
  string(HEX "${input}" input_hex)
  string(HEX "${canonical}" canonical_hex)
  string(APPEND GOLDEN_CANONICAL_CASES
    "    TextCase{\"${name}\", \"${input_hex}\", \"${canonical_hex}\", \"${digest}\"},\n")
endforeach()

set(GOLDEN_INVALID_CASES "")
foreach(i RANGE ${last_invalid})
  string(JSON name GET "${golden_invalid}" cases ${i} name)
  string(JSON input GET "${golden_invalid}" cases ${i} input_json)
  string(HEX "${input}" input_hex)
  string(APPEND GOLDEN_INVALID_CASES "    InvalidCase{\"${name}\", \"${input_hex}\"},\n")
endforeach()

set(GOLDEN_NUMBER_CASES "")
foreach(i RANGE ${last_numbers})
  string(JSON bits GET "${golden_numbers}" cases ${i} ieee_hex)
  string(JSON canonical GET "${golden_numbers}" cases ${i} canonical)
  string(APPEND GOLDEN_NUMBER_CASES "    NumberCase{0x${bits}ULL, \"${canonical}\"},\n")
endforeach()

set(GOLDEN_DATASET_CASES "")
foreach(i RANGE ${last_dataset_files})
  foreach(field kind doi file size_bytes sha256)
    string(JSON ${field} GET "${golden_dataset_files}" cases ${i} description ${field})
  endforeach()
  string(JSON canonical GET "${golden_dataset_files}" cases ${i} canonical)
  string(JSON content_hash GET "${golden_dataset_files}" cases ${i} content_hash)
  string(HEX "${canonical}" canonical_hex)
  string(APPEND GOLDEN_DATASET_CASES
    "    DatasetCase{\"${kind}\", \"${doi}\", \"${file}\", ${size_bytes}ULL, \"${sha256}\", \"${canonical_hex}\", \"${content_hash}\"},\n")
endforeach()
configure_file(golden_provenance.hpp.in ${CMAKE_CURRENT_BINARY_DIR}/generated/golden_provenance.hpp @ONLY)

add_executable(l1emu_provenance_tests test_provenance.cpp)
target_include_directories(l1emu_provenance_tests PRIVATE ${CMAKE_CURRENT_BINARY_DIR}/generated)
target_link_libraries(l1emu_provenance_tests PRIVATE l1emu_provenance l1emu_warnings Catch2::Catch2WithMain)
catch_discover_tests(l1emu_provenance_tests)

# The IPbus codec and target, without the RTL.
add_executable(l1emu_ipbus_tests test_ipbus.cpp)
target_link_libraries(l1emu_ipbus_tests PRIVATE l1emu_ipbus l1emu_warnings Catch2::Catch2WithMain)
catch_discover_tests(l1emu_ipbus_tests)

# The register map (tests/golden/registers.json), read like the fixtures above.
set(REGISTERS_GOLDEN ${PROJECT_SOURCE_DIR}/../tests/golden/registers.json)
set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS ${REGISTERS_GOLDEN})
file(READ ${REGISTERS_GOLDEN} golden_registers)
foreach(key bus_address_bits magic version score_bits)
  string(JSON GOLDEN_REG_${key} GET "${golden_registers}" ${key})
endforeach()
foreach(key CTRL THRESHOLD_NEXT THRESHOLD_ACTIVE)
  string(JSON GOLDEN_RESET_${key} GET "${golden_registers}" reset ${key})
endforeach()
string(JSON n_regs LENGTH "${golden_registers}" registers)
math(EXPR last_reg "${n_regs} - 1")
set(GOLDEN_REGISTER_CASES "")
foreach(i RANGE ${last_reg})
  string(JSON name GET "${golden_registers}" registers ${i} name)
  string(JSON address GET "${golden_registers}" registers ${i} address)
  string(JSON access GET "${golden_registers}" registers ${i} access)
  string(APPEND GOLDEN_REGISTER_CASES "    RegisterCase{\"${name}\", ${address}U, \"${access}\"},\n")
endforeach()
configure_file(golden_registers.hpp.in ${CMAKE_CURRENT_BINARY_DIR}/generated/golden_registers.hpp @ONLY)

# The emulator around the Verilated trigger.
add_executable(l1emu_emulator_tests test_emulator.cpp)
target_compile_definitions(l1emu_emulator_tests PRIVATE L1EMU_REPO_DIR="${PROJECT_SOURCE_DIR}/..")
target_include_directories(l1emu_emulator_tests PRIVATE ${CMAKE_CURRENT_BINARY_DIR}/generated)
target_link_libraries(l1emu_emulator_tests PRIVATE l1emu_emu l1emu_warnings Catch2::Catch2WithMain)
catch_discover_tests(l1emu_emulator_tests)
