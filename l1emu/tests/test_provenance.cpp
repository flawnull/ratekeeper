#include "provenance/provenance.hpp"

#include <bit>
#include <cstddef>
#include <cstdint>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

#include <catch2/catch_test_macros.hpp>

#include "golden_provenance.hpp"

namespace prov = l1emu::provenance;

namespace {

// The golden strings arrive as hex so that CMake cannot alter them.
std::string from_hex(std::string_view hex) {
    const auto nibble = [](char c) {
        // CMake's string(HEX) writes lowercase.
        return static_cast<unsigned>(c <= '9' ? c - '0' : c - 'a' + 10);
    };
    std::string out;
    out.reserve(hex.size() / 2);
    for (std::size_t i = 0; i + 1 < hex.size(); i += 2) {
        out.push_back(static_cast<char>((nibble(hex.at(i)) << 4U) | nibble(hex.at(i + 1))));
    }
    return out;
}

std::string sha256_hex(std::string_view bytes) { return prov::to_hex(prov::sha256(bytes)); }

prov::ErrorKind error_kind(std::string_view text) {
    auto r = prov::canonicalize_json_text(text);
    REQUIRE_FALSE(r.has_value());
    return r.error().kind;
}

}  // namespace

// ------------------------------------------------------------------ golden vectors

TEST_CASE("RFC 8785 Appendix B numbers", "[provenance][golden]") {
    REQUIRE_FALSE(golden::number_cases.empty());
    for (const auto& c : golden::number_cases) {
        const auto x = std::bit_cast<double>(c.ieee_bits);
        INFO("ieee bits " << std::hex << c.ieee_bits);
        const auto got = prov::canonicalize(x);
        REQUIRE(got.has_value());
        CHECK(*got == c.canonical);
    }
}

TEST_CASE("golden canonical forms and their SHA-256", "[provenance][golden]") {
    REQUIRE_FALSE(golden::canonical_cases.empty());
    for (const auto& c : golden::canonical_cases) {
        INFO(c.name);
        const auto got = prov::canonicalize_json_text(from_hex(c.input_hex));
        REQUIRE(got.has_value());
        CHECK(*got == from_hex(c.canonical_hex));
        CHECK(sha256_hex(*got) == c.sha256);
    }
}

TEST_CASE("golden invalid inputs are rejected", "[provenance][golden]") {
    REQUIRE_FALSE(golden::invalid_cases.empty());
    for (const auto& c : golden::invalid_cases) {
        INFO(c.name);
        CHECK(error_kind(from_hex(c.input_hex)) == prov::ErrorKind::not_ijson);
    }
}

// Catch2's assertion macros count as branches.
// NOLINTNEXTLINE(readability-function-cognitive-complexity)
TEST_CASE("golden dataset file hashes", "[provenance][golden]") {
    REQUIRE_FALSE(golden::dataset_cases.empty());
    for (const auto& c : golden::dataset_cases) {
        INFO(c.file);
        CHECK(c.kind == "dataset_file");
        const auto d = prov::dataset_file_description(std::string(c.doi), std::string(c.file),
                                                      c.size_bytes, std::string(c.sha256));
        REQUIRE(d.has_value());
        const auto canonical = prov::canonicalize(*d);
        REQUIRE(canonical.has_value());
        CHECK(*canonical == from_hex(c.canonical_hex));
        const auto h = prov::content_hash(*d);
        REQUIRE(h.has_value());
        CHECK(*h == c.content_hash);
    }
}

// ------------------------------------------------------------------ SHA-256

TEST_CASE("SHA-256 matches the FIPS 180-4 examples", "[provenance][sha256]") {
    // NIST CSRC "Examples with Intermediate Values", SHA-256.
    CHECK(sha256_hex("") == "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855");
    CHECK(sha256_hex("abc") == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad");
    CHECK(sha256_hex("abcdbcdecdefdefgefghfghighijhijkijkljklmklmnlmnomnopnopq") ==
          "248d6a61d20638b8e5c026930c3e6039a33ce45964ff2167f6ecedd419db06c1");
    CHECK(sha256_hex(std::string(1'000'000, 'a')) ==
          "cdc76e5c9914fb9281a1c7e284d73e67f1809a48a497200e046d39ccc7112cd0");
}

TEST_CASE("SHA-256 pads correctly at block boundaries", "[provenance][sha256]") {
    // Lengths either side of 56 bytes, where the length field stops fitting in
    // the last block, and of 64. Reference digests from Python's hashlib.
    const std::vector<std::pair<std::size_t, std::string_view>> cases{
        {55, "9f4390f8d30c2dd92ec9f095b65e2b9ae9b0a925a5258e241c9f1e910f734318"},
        {56, "b35439a4ac6f0948b6d6f9e3c6af0f5f590ce20f1bde7090ef7970686ec6738a"},
        {63, "7d3e74a05d7db15bce4ad9ec0658ea98e3f06eeecf16b4c6fff2da457ddc2f34"},
        {64, "ffe054fe7ae0cb6dc65c3af9b61d5209f439851db43d0ba5997337df154668eb"},
        {65, "635361c48bb9eab14198e76ea8ab7f1a41685d6ad62aa9146d301d4f17eb0ae0"},
        {119, "31eba51c313a5c08226adf18d4a359cfdfd8d2e816b13f4af952f7ea6584dcfb"},
        {120, "2f3d335432c70b580af0e8e1b3674a7c020d683aa5f73aaaedfdc55af904c21c"},
    };
    for (const auto& [n, digest] : cases) {
        INFO(n << " bytes");
        CHECK(sha256_hex(std::string(n, 'a')) == digest);
    }
}

// ------------------------------------------------------------------ behaviour

TEST_CASE("values built in C++ hash like the same JSON text", "[provenance]") {
    const prov::Value direct = prov::Object{
        {"b", prov::Array{*prov::integer(std::int64_t{1}), 2.5, "x", nullptr, true}},
        {"a", prov::Object{}},
    };
    const auto parsed =
        prov::parse_json(R"( { "a" : { } , "b" : [ 1 , 2.5e0 , "x" , null , true ] } )");
    REQUIRE(parsed.has_value());
    const auto h1 = prov::content_hash(direct);
    const auto h2 = prov::content_hash(*parsed);
    REQUIRE(h1.has_value());
    REQUIRE(h2.has_value());
    CHECK(*h1 == *h2);
}

TEST_CASE("integers beyond 2^53 - 1 are rejected, not rounded", "[provenance]") {
    constexpr std::int64_t two_53 = prov::max_safe_integer + 1;
    CHECK_FALSE(prov::integer(two_53).has_value());
    CHECK_FALSE(prov::integer(-two_53).has_value());
    CHECK_FALSE(prov::integer(std::uint64_t{two_53}).has_value());
    const auto ok = prov::integer(two_53 - 1);
    REQUIRE(ok.has_value());
    CHECK(prov::canonicalize(*ok).value() == "9007199254740991");
}

TEST_CASE("values that are not I-JSON are rejected", "[provenance]") {
    const std::vector<std::pair<std::string_view, prov::Value>> cases{
        {"nan", std::numeric_limits<double>::quiet_NaN()},
        {"inf", std::numeric_limits<double>::infinity()},
        {"invalid_utf8", std::string("\xff")},
        {"encoded_surrogate", std::string("\xed\xa0\x80")},
        {"overlong", std::string("\xc0\xaf")},
        {"bad_key", prov::Object{{"\xff", 1.0}}},
        {"repeated_key", prov::Object{{"a", 1.0}, {"a", 2.0}}},
    };
    for (const auto& [name, v] : cases) {
        INFO(name);
        const auto r = prov::canonicalize(v);
        REQUIRE_FALSE(r.has_value());
        CHECK(r.error().kind == prov::ErrorKind::not_ijson);
    }
}

TEST_CASE("text that is not JSON is a syntax error", "[provenance]") {
    for (const std::string_view text : {
             "",         " ",       "[NaN]",     "Infinity",   "[1,]",     R"({"a":1,})",
             "01",       "1.",      ".5",        "-",          "1e",       "+1",
             "\"\x01\"", R"("\x")", R"("\u12")", R"({"a" 1})", "{1:2}",    "tru",
             "[1 2]",    "1 2",     R"("abc)",   "\xff",       "\"\xff\"",
         }) {
        INFO('"' << text << '"');
        CHECK(error_kind(text) == prov::ErrorKind::syntax);
    }
}

TEST_CASE("parser edge cases match Python", "[provenance]") {
    const std::vector<std::pair<std::string_view, std::string_view>> cases{
        {"1e-400", "0"},                                // underflow reads as zero
        {"-0.0", "0"},                                  // RFC 8785 writes -0 as 0
        {R"({"a":1,"a":2})", R"({"a":2})"},             // last repeated name wins
        {R"("\/")", R"("/")"},                          // the solidus escape is not kept
        {R"("\ud83d\ude00")", "\"\xf0\x9f\x98\x80\""},  // surrogate pair to one code point
    };
    for (const auto& [in, want] : cases) {
        INFO(in);
        const auto got = prov::canonicalize_json_text(in);
        REQUIRE(got.has_value());
        CHECK(*got == want);
    }
}

TEST_CASE("nesting is limited", "[provenance]") {
    const auto nested = [](int levels) {
        const auto n = static_cast<std::size_t>(levels);
        return std::string(n, '[') + std::string(n, ']');
    };
    CHECK(error_kind(nested(prov::max_depth + 2)) == prov::ErrorKind::not_ijson);
    CHECK(prov::canonicalize_json_text(nested(prov::max_depth)).has_value());
}

TEST_CASE("content hash format and kind separation", "[provenance]") {
    auto d = prov::dataset_file_description("10.5281/zenodo.1", "f.h5", 1, std::string(64, '0'));
    REQUIRE(d.has_value());
    const auto h1 = prov::content_hash(*d);
    REQUIRE(h1.has_value());
    CHECK(h1->starts_with(prov::hash_prefix));
    CHECK(h1->size() == prov::hash_prefix.size() + 64);

    auto& members = std::get<prov::Object>(d->data);
    members.at(0).second = "model";  // "kind" is the first member
    const auto h2 = prov::content_hash(*d);
    REQUIRE(h2.has_value());
    CHECK(*h1 != *h2);
}
