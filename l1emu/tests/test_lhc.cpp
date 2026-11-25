#include "core/lhc.hpp"

#include <catch2/catch_test_macros.hpp>
#include <catch2/matchers/catch_matchers_floating_point.hpp>

#include "golden_lhc.hpp"

namespace lhc = l1emu::lhc;
using Catch::Matchers::WithinRel;

namespace {
constexpr double rel_tol = 1e-12;
}  // namespace

TEST_CASE("integer constants match the golden fixture", "[lhc][golden]") {
    CHECK(lhc::bx_per_orbit == golden::bx_per_orbit);
    CHECK(lhc::orbits_per_ls_log2 == golden::orbits_per_ls_log2);
    CHECK(lhc::orbits_per_ls == golden::orbits_per_ls);
    CHECK(lhc::bx_per_ls == golden::bx_per_ls);
}

TEST_CASE("derived constants match the golden fixture", "[lhc][golden]") {
    CHECK_THAT(lhc::bunch_clock_hz, WithinRel(golden::bunch_clock_hz, rel_tol));
    CHECK_THAT(lhc::bx_period_ns, WithinRel(golden::bx_period_ns, rel_tol));
    CHECK_THAT(lhc::orbit_hz, WithinRel(golden::orbit_hz, rel_tol));
    CHECK_THAT(lhc::ls_duration_s, WithinRel(golden::ls_duration_s, rel_tol));
}

TEST_CASE("lumisection_of_orbit matches the golden fixture", "[lhc][golden]") {
    REQUIRE_FALSE(golden::ls_cases.empty());
    for (const auto& c : golden::ls_cases) {
        INFO("orbit_index = " << c.orbit_index);
        CHECK(lhc::lumisection_of_orbit(c.orbit_index) == c.ls);
    }
}
