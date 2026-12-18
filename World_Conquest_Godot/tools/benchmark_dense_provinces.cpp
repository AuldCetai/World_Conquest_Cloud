// Standalone synthetic benchmark. Build from the project directory with
// g++ -std=c++20 -O2 -DNDEBUG -static tools/benchmark_dense_provinces.cpp -o ../dense.exe
// Measures aggregation of already priced provincial rows. No campaign code,
// simulation, AI, rendering, JSON, or timing extrapolation to frame rate.
#include <algorithm>
#include <array>
#include <chrono>
#include <cstdint>
#include <iomanip>
#include <iostream>
#include <random>
#include <stdexcept>
#include <vector>

namespace {
using Clock = std::chrono::steady_clock;
constexpr unsigned county_size = 64;
constexpr unsigned nations = 4;
constexpr int samples = 31;
constexpr unsigned seed = 1400259;

struct Province {
    std::uint32_t county;
    std::uint16_t owner, controller;
    std::int32_t income, upkeep; // cents
    bool operator==(const Province&) const = default;
};

struct Total {
    std::int64_t income = 0, upkeep = 0;
    std::int32_t owned = 0, occupied = 0;
    bool operator==(const Total&) const = default;
};

// Each synthetic county can split between the same four countries. This
// small fixed array would become sparse for a large international roster.
using Ledger = std::array<Total, nations>;
struct World {
    std::vector<Province> rows;
    std::vector<Ledger> counties;
    Ledger countries{};

    explicit World(unsigned n) : rows(n), counties((n+county_size-1)/county_size) {
        std::mt19937 rng(seed);
        for (unsigned i=0; i<n; ++i) {
            auto& p = rows[i];
            p.county = i/county_size;
            p.owner = p.controller = p.county%nations;
            p.income = 500 + rng()%4000;
            p.upkeep = 100 + rng()%1300;
        }
        rebuild();
    }

    // Synthetic policy for both paths. Occupation interrupts local revenue
    // and leaves upkeep with the owner. Sovereignty transfers both entries.
    void post(const Province& p, int sign) {
        const bool occupied = p.controller != p.owner;
        auto apply = [&](Total& t) {
            if (!occupied) t.income += sign*p.income;
            t.upkeep += sign*p.upkeep;
            t.owned += sign;
            t.occupied += sign*occupied;
        };
        apply(counties[p.county][p.owner]);
        apply(countries[p.owner]);
    }

    void rebuild() {
        std::fill(counties.begin(), counties.end(), Ledger{});
        countries = {};
        for (const auto& p : rows) post(p, 1);
    }

    std::size_t bytes() const {
        return rows.size()*sizeof(Province) + (counties.size()+1)*sizeof(Ledger);
    }
    bool operator==(const World&) const = default;
};

struct Change {
    unsigned id, action;
    void apply(Province& p) const {
        switch (action) {
        case 0:
            p.controller = p.controller == p.owner ? (p.owner+1)%nations : p.owner;
            break;
        case 1:
            p.owner = p.controller = (p.owner+1)%nations;
            break;
        default:
            p.income += int(action)-5;
            p.upkeep += int(action%3)-1;
        }
    }
};

// The timer includes applying the identical change stream for both paths.
// The digest observes every step even when averaging small maps in batches.
template<bool incremental>
double run(World& w, const std::vector<Change>& changes, unsigned per_step, std::uint64_t& digest) {
    const auto start = Clock::now();
    for (std::size_t i=0; i<changes.size(); i+=per_step) {
        for (unsigned j=0; j<per_step; ++j) {
            const auto& change = changes[i+j];
            auto& row = w.rows[change.id];
            if constexpr (incremental) w.post(row,-1);
            change.apply(row);
            if constexpr (incremental) w.post(row,1);
        }
        if constexpr (!incremental) w.rebuild();
        const auto& probe = w.rows[changes[i].id];
        const auto& t = w.counties[probe.county][probe.owner];
        digest = digest*1000003u + t.income + t.upkeep + w.countries[probe.owner].occupied;
    }
    return std::chrono::duration<double,std::micro>(Clock::now()-start).count()
        / (changes.size()/per_step);
}

void measure(unsigned n, unsigned stride) {
    World full(n), delta = full;
    const unsigned per_step = n/stride;
    const unsigned steps = std::max(1u,500000u/n);
    std::vector<Change> changes(steps*per_step);
    std::mt19937 rng(seed+n+stride);
    std::vector<double> reference, sparse;
    std::uint64_t a=0, b=0;
    for (int pass=-2; pass<samples; ++pass) {
        // Exactly one change per randomly sampled stratum. Each province
        // appears at most once per step. No random generation in the timer.
        for (unsigned i=0; i<changes.size(); ++i)
            changes[i] = {(i%per_step)*stride + unsigned(rng()%stride), unsigned(rng()%10)};
        double x, y;
        const auto scan = [&]{ x = run<false>(full,changes,per_step,a); };
        const auto patch = [&]{ y = run<true>(delta,changes,per_step,b); };
        if (pass%2) { scan(); patch(); } else { patch(); scan(); }
        if (a!=b || !(full==delta)) throw std::runtime_error("Mismatched state or ledger");
        if (pass>=0) { reference.push_back(x); sparse.push_back(y); }
    }
    std::sort(reference.begin(),reference.end());
    std::sort(sparse.begin(),sparse.end());
    constexpr int mid = samples/2, p95 = (95*samples+99)/100-1;
    std::cout << n << ' ' << full.counties.size() << ' ' << full.bytes() << ' '
              << per_step << ' ' << steps << ' ' << std::fixed << std::setprecision(4)
              << reference[mid] << ' ' << reference[p95] << ' '
              << sparse[mid] << ' ' << sparse[p95] << ' '
              << std::setprecision(2) << reference[mid]/sparse[mid] << ' ' << a << '\n';
}
} // namespace

int main() try {
    std::cout << "Standalone synthetic provincial ledger. Single thread, elapsed microseconds per step.\n"
              << "No campaign logic, pricing, AI, JSON, Godot or rendering. No game FPS inference.\n"
              << "One model payload in bytes excludes allocator overhead, event stream and duplicate validation world.\n"
              << "Row=" << sizeof(Province) << " B, ledger=" << sizeof(Ledger)
              << " B, " << county_size << " rows/county, " << nations << " countries, seed=" << seed << ".\n"
              << "Changes ~80% economy, ~10% occupation/liberation, ~10% transfers. "
              << "2 warmups + " << samples << " measured batches. "
              << "100% changes in index order.\n"
              << "rows counties bytes changes_per_step steps_per_batch full_med_us full_p95_us "
              << "delta_med_us delta_p95_us full_over_delta digest\n";
    for (unsigned n : {1000u,10000u,100000u,1000000u})
        for (unsigned stride : {1000u,10u,1u}) measure(n,stride);
    std::cout << "PASS. Step digests, all rows, county ledgers and national totals match after every batch.\n";
} catch (const std::exception& e) {
    std::cerr << "FAIL. " << e.what() << '\n';
    return 1;
}
