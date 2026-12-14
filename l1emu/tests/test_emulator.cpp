// The emulator around the Verilated trigger: register access, lumisection
// latching, decisions against the integer reference, and IPbus over UDP.
#include <arpa/inet.h>
#include <netinet/in.h>
#include <sys/socket.h>
#include <sys/time.h>
#include <unistd.h>

#include <array>
#include <atomic>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <fstream>
#include <iterator>
#include <string>
#include <string_view>
#include <tuple>
#include <utility>
#include <vector>

#include <catch2/catch_test_macros.hpp>

#include "golden_registers.hpp"

#include "emu/log.hpp"
#include "emu/registers.hpp"
#include "emu/replay.hpp"
#include "emu/trigger_model.hpp"
#include "emu/udp_server.hpp"
#include "ipbus/ipbus.hpp"
#include "ipbus/target.hpp"

namespace emu = l1emu::emu;
namespace ip = l1emu::ipbus;
namespace reg = l1emu::reg;

namespace {

constexpr std::string_view repo = L1EMU_REPO_DIR;

std::uint32_t must_read(emu::TriggerModel& m, std::uint32_t a) {
    const auto v = m.read(static_cast<std::uint8_t>(a));
    REQUIRE(v.has_value());
    return *v;
}

// The committed RTL test vectors: inputs and integer-reference scores.
struct Vectors {
    std::vector<std::int16_t> inputs;
    std::vector<std::uint32_t> scores;
};

Vectors read_vectors() {
    std::ifstream in(std::string(repo) + "/tests/golden/rtl/qae_vectors.bin", std::ios::binary);
    const std::vector<char> raw((std::istreambuf_iterator<char>(in)),
                                std::istreambuf_iterator<char>());
    REQUIRE(raw.size() >= 24);
    std::uint32_t features = 0;
    std::uint64_t events = 0;
    std::memcpy(&features, &raw.at(8), sizeof features);
    std::memcpy(&events, &raw.at(16), sizeof events);
    REQUIRE(features == static_cast<std::uint32_t>(emu::TriggerModel::lanes()));
    const std::size_t row = (std::size_t{features} * 2) + 4;
    REQUIRE(raw.size() == 24 + (events * row));
    Vectors v;
    v.inputs.resize(events * features);
    v.scores.resize(events);
    for (std::size_t e = 0; e < events; ++e) {
        const std::size_t at = 24 + (e * row);
        std::memcpy(&v.inputs.at(e * features), &raw.at(at), std::size_t{features} * 2);
        std::memcpy(&v.scores.at(e), &raw.at(at + (std::size_t{features} * 2)), 4);
    }
    return v;
}

}  // namespace

TEST_CASE("the trigger starts in its safe state", "[emulator]") {
    emu::TriggerModel m;
    CHECK(must_read(m, reg::magic) == reg::magic_value);
    CHECK(must_read(m, reg::ctrl) == 0);
    CHECK(must_read(m, reg::threshold_active) == 0xFFFFFFU);
    CHECK(must_read(m, reg::latency) ==
          static_cast<std::uint32_t>(emu::TriggerModel::latency_cycles()));
    CHECK_FALSE(m.read(0x7F).has_value());
    CHECK_FALSE(m.write(reg::threshold_active, 1).has_value());
}

namespace {

// The C++ name of each register in tests/golden/registers.json.
std::uint32_t cpp_address(std::string_view name) {
    struct Entry {
        std::string_view name;
        std::uint32_t address;
    };
    static constexpr std::array table{
        Entry{.name = "MAGIC", .address = reg::magic},
        Entry{.name = "VERSION", .address = reg::version},
        Entry{.name = "CTRL", .address = reg::ctrl},
        Entry{.name = "THRESHOLD_NEXT", .address = reg::threshold_next},
        Entry{.name = "THRESHOLD_ACTIVE", .address = reg::threshold_active},
        Entry{.name = "LS_SEQ", .address = reg::ls_seq},
        Entry{.name = "LS_EVENTS", .address = reg::ls_events},
        Entry{.name = "LS_ACCEPTS", .address = reg::ls_accepts},
        Entry{.name = "LS_THRESHOLD", .address = reg::ls_threshold},
        Entry{.name = "LIVE_EVENTS", .address = reg::live_events},
        Entry{.name = "LIVE_ACCEPTS", .address = reg::live_accepts},
        Entry{.name = "LATENCY", .address = reg::latency},
        Entry{.name = "LS_NUMBER", .address = reg::ls_number},
        Entry{.name = "LIVE_LS_NUMBER", .address = reg::live_ls_number},
    };
    for (const auto& e : table) {
        if (e.name == name) {
            return e.address;
        }
    }
    FAIL("register " << name << " has no C++ constant");
    return 0;
}

}  // namespace

TEST_CASE("the register map matches tests/golden/registers.json", "[emulator][golden]") {
    STATIC_REQUIRE(golden::register_cases.size() == 14);
    CHECK(reg::magic_value == golden::magic);
    CHECK(reg::version_value == golden::version);
    CHECK(reg::last_address == (1U << golden::bus_address_bits) - 1U);

    emu::TriggerModel m;
    CHECK(must_read(m, reg::ctrl) == golden::reset_ctrl);
    CHECK(must_read(m, reg::threshold_next) == golden::reset_threshold_next);
    CHECK(must_read(m, reg::threshold_active) == golden::reset_threshold_active);
    CHECK(must_read(m, reg::magic) == golden::magic);
    CHECK(must_read(m, reg::version) == golden::version);

    std::array<bool, reg::last_address + 1> mapped{};
    for (const auto& c : golden::register_cases) {
        INFO("register " << c.name);
        CHECK(cpp_address(c.name) == c.address);
        REQUIRE(c.address <= reg::last_address);
        const auto address = static_cast<std::uint8_t>(c.address);
        mapped.at(c.address) = true;
        CHECK(m.read(address).has_value());
        if (c.access == "RW") {
            // Write back what is there, so the trigger's state is unchanged.
            CHECK(m.write(address, must_read(m, address)).has_value());
        } else {
            CHECK(c.access == "RO");
            CHECK_FALSE(m.write(address, 0).has_value());
        }
    }
    // Every other address on the trigger's bus is unmapped.
    for (std::uint32_t a = 0; a <= reg::last_address; ++a) {
        if (!mapped.at(a)) {
            INFO("address " << a);
            CHECK_FALSE(m.read(static_cast<std::uint8_t>(a)).has_value());
        }
    }
}

TEST_CASE("decisions and counters follow the integer reference", "[emulator]") {
    const Vectors v = read_vectors();
    const auto lanes = static_cast<std::size_t>(emu::TriggerModel::lanes());
    const std::size_t n = 2000;
    const std::uint32_t threshold = 300;

    emu::TriggerModel m;
    REQUIRE(m.write(reg::ctrl, 1).has_value());
    REQUIRE(m.write(reg::threshold_next, threshold).has_value());
    m.lumisection_strobe(1);  // the threshold becomes active here
    m.feed(std::span(v.inputs).subspan(0, n * lanes));
    m.drain();
    m.lumisection_strobe(2);
    m.drain();

    std::uint32_t expected = 0;
    for (std::size_t e = 0; e < n; ++e) {
        expected += v.scores.at(e) >= threshold ? 1U : 0U;
    }
    REQUIRE(expected > 0);
    REQUIRE(expected < n);
    CHECK(must_read(m, reg::ls_events) == n);
    CHECK(must_read(m, reg::ls_accepts) == expected);
    CHECK(must_read(m, reg::ls_threshold) == threshold);
    CHECK(must_read(m, reg::ls_seq) == 2);
    CHECK(m.totals().accepts == expected);
}

TEST_CASE("a replay file feeds every lumisection and its events", "[emulator]") {
    const auto file = emu::read_replay(std::string(repo) + "/tests/golden/replay/fixture.rkrp");
    REQUIRE(file.has_value());
    REQUIRE(file->run == 283408);
    std::uint64_t events = 0;
    for (const auto& ls : file->lumisections) {
        events += ls.events;
    }
    emu::TriggerModel m;
    emu::Logger log(std::tmpfile(), file->run);
    emu::ReplayOptions options;
    options.ls_period = std::chrono::milliseconds(0);
    options.max_lumisections = 50;
    emu::Replayer replayer(*file, m, log, options);
    const std::atomic<bool> stop{false};
    CHECK(replayer.run(stop) == 50);
    // One boundary per lumisection; the first closes the empty time before the run.
    CHECK(must_read(m, reg::ls_seq) == 50);
    std::uint64_t first50 = 0;
    for (std::size_t i = 0; i < 50; ++i) {
        first50 += file->lumisections.at(i).events;
    }
    CHECK(m.totals().events == first50);
    // The trigger reports the recorded CMS lumisection numbers.
    CHECK(must_read(m, reg::live_ls_number) == file->lumisections.at(49).number);
    CHECK(must_read(m, reg::ls_number) == file->lumisections.at(48).number);
    CHECK(events > first50);
}

TEST_CASE("a looped replay continues the lumisection numbers", "[emulator]") {
    const auto file = emu::read_replay(std::string(repo) + "/tests/golden/replay/fixture.rkrp");
    REQUIRE(file.has_value());
    const std::size_t n = file->lumisections.size();
    const std::uint32_t span = file->lumisections.back().number;
    emu::TriggerModel m;
    emu::Logger log(std::tmpfile(), file->run);
    emu::ReplayOptions options;
    options.ls_period = std::chrono::milliseconds(0);
    options.loop = true;
    options.max_lumisections = n + 2;
    emu::Replayer replayer(*file, m, log, options);
    const std::atomic<bool> stop{false};
    CHECK(replayer.run(stop) == n + 2);
    // The second pass's first two lumisections, numbered after the first pass.
    CHECK(must_read(m, reg::ls_number) == file->lumisections.at(0).number + span);
    CHECK(must_read(m, reg::live_ls_number) == file->lumisections.at(1).number + span);
}

TEST_CASE("a looped replay has its noise burst once", "[emulator]") {
    const auto file = emu::read_replay(std::string(repo) + "/tests/golden/replay/fixture.rkrp");
    REQUIRE(file.has_value());
    const std::size_t n = file->lumisections.size();
    std::uint64_t events_per_pass = 0;
    for (const auto& ls : file->lumisections) {
        events_per_pass += ls.events;
    }
    emu::TriggerModel m;
    REQUIRE(m.write(reg::ctrl, 1).has_value());
    REQUIRE(m.write(reg::threshold_next, 3000).has_value());
    emu::Logger log(std::tmpfile(), file->run);
    emu::ReplayOptions options;
    options.ls_period = std::chrono::milliseconds(0);
    options.loop = true;
    options.max_lumisections = 2 * n;
    // Every event of the first pass gets a saturating jet, which nearly
    // always passes; the second pass's numbers lie beyond the burst.
    options.faults.spike = emu::Spike{
        .first = file->lumisections.front().number,
        .last = file->lumisections.back().number,
        .fraction = 1.0,
        .pt_gev = 1023.5,
    };
    emu::Replayer replayer(*file, m, log, options);
    const std::atomic<bool> stop{false};
    REQUIRE(replayer.run(stop) == 2 * n);
    const auto totals = m.totals();
    REQUIRE(totals.events == 2 * events_per_pass);
    // Well over half of the first pass is accepted, and the second pass adds
    // only the background's few accepts.
    CHECK(totals.accepts > events_per_pass / 2);
    CHECK(totals.accepts < events_per_pass + (events_per_pass / 20));
}

namespace {

// Writes a replay file by hand: header, then (number, events, lanes...) per
// lumisection. A lumisection with `written` false declares its events but
// writes none of them, as a corrupt header would.
std::string write_replay_file(const std::string& name, std::uint64_t n_ls,
                              const std::vector<std::tuple<std::uint32_t, std::uint32_t, bool>>& ls,
                              std::size_t trailing_bytes = 0) {
    const std::string path = std::string(L1EMU_REPO_DIR) + "/build/" + name;
    std::ofstream out(path, std::ios::binary);
    const auto put = [&](auto v) {
        for (std::size_t k = 0; k < sizeof v; ++k) {
            out.put(static_cast<char>((static_cast<std::uint64_t>(v) >> (8U * k)) & 0xFFU));
        }
    };
    out.write("RKREPLY1", 8);
    put(static_cast<std::uint32_t>(emu::TriggerModel::lanes()));
    put(std::uint32_t{283408});
    put(n_ls);
    for (const auto& [number, events, written] : ls) {
        put(number);
        put(events);
        if (!written) {
            continue;
        }
        const std::size_t lanes =
            std::size_t{events} * static_cast<std::size_t>(emu::TriggerModel::lanes());
        for (std::size_t k = 0; k < lanes; ++k) {
            put(std::uint16_t{0});
        }
    }
    for (std::size_t k = 0; k < trailing_bytes; ++k) {
        out.put('\0');
    }
    return path;
}

}  // namespace

TEST_CASE("a replay file is checked before anything is allocated", "[emulator]") {
    CHECK(emu::read_replay(write_replay_file("ok.rkrp", 2, {{1, 3, true}, {2, 1, true}}))
              .has_value());
    // A header claiming more lumisections or events than the file holds.
    CHECK_FALSE(
        emu::read_replay(write_replay_file("many_ls.rkrp", std::uint64_t{1} << 40U, {{1, 1, true}}))
            .has_value());
    CHECK_FALSE(
        emu::read_replay(write_replay_file("many_events.rkrp", 1, {{1, 0xFFFFFFFFU, false}}))
            .has_value());
    // Numbers must increase; nothing may follow the last lumisection.
    CHECK_FALSE(emu::read_replay(write_replay_file("order.rkrp", 2, {{5, 1, true}, {5, 1, true}}))
                    .has_value());
    CHECK_FALSE(
        emu::read_replay(write_replay_file("trailing.rkrp", 1, {{1, 1, true}}, 3)).has_value());
}

TEST_CASE("the stale-counter fault stops the lumisection strobe", "[emulator]") {
    const auto file = emu::read_replay(std::string(repo) + "/tests/golden/replay/fixture.rkrp");
    REQUIRE(file.has_value());
    emu::TriggerModel m;
    emu::Logger log(std::tmpfile(), file->run);
    emu::ReplayOptions options;
    options.ls_period = std::chrono::milliseconds(0);
    options.max_lumisections = 30;
    options.faults.stale_after_ls = 10;
    emu::Replayer replayer(*file, m, log, options);
    const std::atomic<bool> stop{false};
    replayer.run(stop);
    CHECK(must_read(m, reg::ls_seq) == 10);
    CHECK(must_read(m, reg::live_events) > 0);
}

TEST_CASE("a noise jet is inserted in pT order and pushes out the softest jet", "[emulator]") {
    constexpr std::int16_t m = -32;  // masked eta or phi
    // Jets of 200, 50 and 30 GeV, five masked slots, NPV 20.
    std::vector<std::int16_t> e{
        100, 100, 6400, 110, 110, 1600, 120, 120, 960,  // three jets
        m,   m,   0,    m,   m,   0,    m,   m,   0,   m, m, 0, m, m, 0,
        640,  // NPV
    };
    emu::add_noise_jet(e, 3200);  // 100 GeV
    CHECK(e.at(2) == 6400);
    CHECK(e.at(5) == 3200);
    CHECK(e.at(3) == 160);  // the noisy tower's eta code
    CHECK(e.at(8) == 1600);
    CHECK(e.at(11) == 960);
    CHECK(e.at(14) == 0);
    CHECK(e.at(24) == 640);  // NPV untouched
    // With all eight slots full, the softest jet drops out.
    std::vector<std::int16_t> full(25, 0);
    for (std::size_t k = 0; k < 8; ++k) {
        full.at(3 * k) = 100;
        full.at((3 * k) + 1) = 100;
        full.at((3 * k) + 2) = static_cast<std::int16_t>(3200 - (k * 100));
    }
    emu::add_noise_jet(full, 3150);
    CHECK(full.at(5) == 3150);
    CHECK(full.at(23) == 2600);  // 2500 was pushed out
}

TEST_CASE("IPbus over UDP reaches the trigger's registers", "[emulator][network]") {
    emu::TriggerModel m;
    emu::TriggerBus bus(m);
    ip::Target target(bus);
    emu::Logger log(std::tmpfile(), 0);
    auto server = emu::UdpServer::bind("127.0.0.1", 0, target, log, {});
    REQUIRE(server.has_value());
    (*server)->start();

    const int fd = ::socket(AF_INET, SOCK_DGRAM, 0);
    REQUIRE(fd >= 0);
    timeval tv{.tv_sec = 2, .tv_usec = 0};
    ::setsockopt(fd, SOL_SOCKET, SO_RCVTIMEO, &tv, sizeof tv);
    sockaddr_in to{};
    to.sin_family = AF_INET;
    to.sin_port = htons((*server)->port());
    to.sin_addr.s_addr = htonl(INADDR_LOOPBACK);

    std::vector<std::uint32_t> words{
        ip::encode(ip::PacketHeader{.id = 1, .type = ip::PacketType::control}),
        ip::encode(ip::TransactionHeader{
            .id = 5,
            .words = 1,
            .type = ip::TransactionType::write,
            .info = ip::InfoCode::request,
        }),
        reg::threshold_next,
        1234,
        ip::encode(ip::TransactionHeader{
            .id = 6,
            .words = 2,
            .type = ip::TransactionType::read,
            .info = ip::InfoCode::request,
        }),
        reg::magic,
    };
    const auto bytes = ip::to_bytes(words, ip::ByteOrder::big);
    // NOLINTNEXTLINE(cppcoreguidelines-pro-type-reinterpret-cast): the POSIX socket API
    const auto* dest = reinterpret_cast<const sockaddr*>(&to);
    REQUIRE(::sendto(fd, bytes.data(), bytes.size(), 0, dest, sizeof to) > 0);
    std::array<std::uint8_t, 1500> buf{};
    const auto n = ::recv(fd, buf.data(), buf.size(), 0);
    ::close(fd);
    (*server)->stop();
    REQUIRE(n > 0);
    const auto reply = ip::to_words(std::span(buf.data(), static_cast<std::size_t>(n)));
    REQUIRE(reply.has_value());
    REQUIRE(reply->words.size() == 5);
    // Packet header, write reply, read reply header, MAGIC, VERSION.
    CHECK(reply->words.at(3) == reg::magic_value);
    CHECK(reply->words.at(4) == 0x00010000U);
    CHECK(must_read(m, reg::threshold_next) == 1234);
}
