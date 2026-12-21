cmake_minimum_required(VERSION 3.25)
project(l1emu VERSION 0.0.0 LANGUAGES CXX)

# C++23 for std::expected on the control path (docs/DESIGN.md, section 7).
set(CMAKE_CXX_STANDARD 23)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)
set(CMAKE_EXPORT_COMPILE_COMMANDS ON)

option(L1EMU_WERROR "Treat compiler warnings as errors" ON)

# Warnings apply to our targets only, never to fetched dependencies.
add_library(l1emu_warnings INTERFACE)
target_compile_options(l1emu_warnings INTERFACE
  -Wall -Wextra -Wpedantic -Wconversion -Wsign-conversion -Wshadow
  -Wold-style-cast -Wnon-virtual-dtor -Wnull-dereference -Wdouble-promotion
  $<$<BOOL:${L1EMU_WERROR}>:-Werror>)

add_library(l1emu_core INTERFACE)
target_include_directories(l1emu_core INTERFACE ${CMAKE_CURRENT_SOURCE_DIR}/src)
target_link_libraries(l1emu_core INTERFACE l1emu_warnings)

# Content hashes (F4). Static, so the emulator and the tests share one build.
add_library(l1emu_provenance STATIC
  src/provenance/jcs.cpp
  src/provenance/parse.cpp
  src/provenance/sha256.cpp)
target_include_directories(l1emu_provenance PUBLIC ${CMAKE_CURRENT_SOURCE_DIR}/src)
target_link_libraries(l1emu_provenance PRIVATE l1emu_warnings)

# ---------------------------------------------------------------- the emulator (W1)

# The trigger RTL (rtl/src/trigger_top.sv and the scorer da4ml generated in
# rtl/generated/qae_score), verilated into a C++ library. SYSTEM keeps the
# generated headers out of our warnings.
find_package(verilator 5.0 REQUIRED HINTS $ENV{VERILATOR_ROOT})
set(RTL_DIR ${PROJECT_SOURCE_DIR}/../rtl)
set(QAE_DIR ${RTL_DIR}/generated/qae_score)
file(GLOB QAE_SOURCES CONFIGURE_DEPENDS ${QAE_DIR}/*.v ${QAE_DIR}/static/*.v)
# verilate() lists Verilator's output files once, at the first configure, and
# new RTL can add one: the build then fails to link. So when the RTL's content
# has changed, configure again and drop the old list.
set(RTL_SOURCES ${RTL_DIR}/src/trigger_top.sv ${QAE_SOURCES})
set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS ${RTL_SOURCES})
set(rtl_hashes "")
foreach(source IN LISTS RTL_SOURCES)
  file(SHA256 ${source} hash)
  string(APPEND rtl_hashes "${hash}\n")
endforeach()
set(rtl_stamp ${CMAKE_CURRENT_BINARY_DIR}/rtl_sources.sha256)
set(rtl_previous "")
if(EXISTS ${rtl_stamp})
  file(READ ${rtl_stamp} rtl_previous)
endif()
if(NOT rtl_hashes STREQUAL rtl_previous)
  file(REMOVE_RECURSE ${CMAKE_CURRENT_BINARY_DIR}/CMakeFiles/l1emu_rtl.dir/Vtrigger_top.dir)
  file(WRITE ${rtl_stamp} "${rtl_hashes}")
endif()
add_library(l1emu_rtl STATIC)
verilate(l1emu_rtl
  SOURCES ${RTL_SOURCES}
  TOP_MODULE trigger_top
  PREFIX Vtrigger_top
  INCLUDE_DIRS ${QAE_DIR}
  VERILATOR_ARGS -O3 -Wall)
target_include_directories(l1emu_rtl PUBLIC ${QAE_DIR})
set_target_properties(l1emu_rtl PROPERTIES SYSTEM ON)

add_library(l1emu_ipbus STATIC src/ipbus/ipbus.cpp src/ipbus/target.cpp)
target_include_directories(l1emu_ipbus PUBLIC ${CMAKE_CURRENT_SOURCE_DIR}/src)
target_link_libraries(l1emu_ipbus PRIVATE l1emu_warnings)

find_package(Threads REQUIRED)
add_library(l1emu_emu STATIC src/emu/trigger_model.cpp src/emu/replay.cpp src/emu/udp_server.cpp)
target_include_directories(l1emu_emu PUBLIC ${CMAKE_CURRENT_SOURCE_DIR}/src)
target_link_libraries(l1emu_emu PUBLIC l1emu_ipbus Threads::Threads PRIVATE l1emu_rtl l1emu_warnings)

add_executable(l1emu src/main.cpp)
target_link_libraries(l1emu PRIVATE l1emu_emu l1emu_warnings)

# IPbus target fuzzer. With clang and L1EMU_FUZZ=ON it links libFuzzer;
# otherwise it replays the files given on its command line, so that the
# harness always builds (and clang-tidy always sees it).
option(L1EMU_FUZZ "Build the IPbus fuzzer with libFuzzer (clang only)" OFF)
add_executable(l1emu_fuzz_ipbus fuzz/fuzz_ipbus.cpp)
target_link_libraries(l1emu_fuzz_ipbus PRIVATE l1emu_ipbus l1emu_warnings)
if(L1EMU_FUZZ)
  target_compile_options(l1emu_fuzz_ipbus PRIVATE -fsanitize=fuzzer,address,undefined)
  target_link_options(l1emu_fuzz_ipbus PRIVATE -fsanitize=fuzzer,address,undefined)
else()
  target_sources(l1emu_fuzz_ipbus PRIVATE fuzz/replay_main.cpp)
endif()

include(CTest)
if(BUILD_TESTING)
  add_subdirectory(tests)
endif()
