#pragma once
#include "province_ram.hpp"
#include "frontier.hpp"
#include <nlohmann/json.hpp>
#include <algorithm>
#include <cmath>
#include <stdexcept>
#include <string>

namespace wc {
// Restore old rounded shares without letting a negative minority subtract people.
inline void normalize_population_shares(nlohmann::json& shares) {
    if (!shares.is_object()) return;
    double sum = 0;
    for (auto& value : shares) {
        const double n = value.get<double>();
        if (n < 0) value = 0.;
        else sum += n;
    }
    if (sum > 0 && std::abs(sum - 100.) > 1e-9) {
        for (auto& value : shares) value = value.get<double>() * 100. / sum;
    }
}

// Social status is an exclusive partition of the settlement population, not
// additional people or a second labor pool. Urban/rural economy inputs stay intact.
inline void refresh_social_status(nlohmann::json& p) {
    using json = nlohmann::json;
    const long long urban = p.value("urban", 0LL), rural = p.value("rural", 0LL);
    const long long total = urban + rural;
    auto& d = p["demographics"];
    if (!d.is_object()) d = json::object();
    auto& cultures = d["cultures"];
    if (cultures.is_object()) {
        cultures.erase("Uninhabited");
        cultures.erase("Uninhabited Arctic");
        normalize_population_shares(cultures);
    }
    const auto religions = d.find("religions");
    if (religions != d.end()) normalize_population_shares(*religions);
    const auto profile = d.value("social_profile", json::object());
    const bool neutral = p.value("owner", std::string("Neutral")) == "Neutral";
    const bool inhabited = p.value("habitable", false) && !p.value("water", false) && total > 0;
    json counts = {{"Urban", 0}, {"Rural", 0}, {"Elite", 0}, {"Nomads", 0}};
    if (inhabited) {
        // A self-governing fishing village and a seasonal hunting range
        // can both be politically neutral. Keep the survey's own mix.
        const double nomad_share = neutral && !frontier::member(p) ? 1.0 : profile.value("nomad_share", 0.0);
        const long long nomads = std::clamp(std::llround(total * nomad_share), 0LL, total);
        const long long elite = neutral ? 0 : std::min(total - nomads,
            static_cast<long long>(std::floor(total * profile.value("elite_share", .015))));
        const auto settled = total - nomads - elite;
        const auto urban_status = std::llround(settled * static_cast<double>(urban) / total);
        counts = {{"Urban", urban_status}, {"Rural", settled - urban_status}, {"Elite", elite}, {"Nomads", nomads}};
    }
    d["social_counts"] = counts;
    d["social_groups"] = json::object();
    for (const auto& [key, count] : counts.items()) d["social_groups"][key] = total > 0 ? 100.0 * count.get<double>() / total : 0.0;
    if(province_ram::packed(p))province_ram::pack_social(d);
}

inline void initialize_social_status(nlohmann::json& world) {
    for (auto& p : world.at("provinces")) refresh_social_status(p);
    world["social_model_version"] = 1;
}

inline void validate_social_status(const nlohmann::json& world) {
    if (world.contains("social_model_version") && world.at("social_model_version") != 1)
        throw std::runtime_error("Unsupported social population model.");
    for (const auto& p : world.at("provinces")) {
        const auto d = p.value("demographics", nlohmann::json::object());
        const auto profile = d.value("social_profile", nlohmann::json::object());
        if (!profile.is_object()) throw std::runtime_error("Invalid social population profile.");
        for (const auto* key : {"elite_share", "nomad_share"}) if (profile.contains(key)) {
            if (!profile.at(key).is_number()) throw std::runtime_error("Invalid social population share.");
            const double n = profile.at(key).get<double>();
            if (!std::isfinite(n) || n < 0 || n > (std::string(key) == "elite_share" ? .015 : 1.0))
                throw std::runtime_error("Social population share is outside its allowed range.");
        }
    }
}
} // namespace wc
