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

include(CTest)
if(BUILD_TESTING)
  add_subdirectory(tests)
endif()
