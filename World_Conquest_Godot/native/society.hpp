#pragma once

#include "social_status.hpp"
#include "province_index.hpp"
#include <algorithm>
#include <array>
#include <cmath>
#include <string>
#include <nlohmann/json.hpp>

namespace wc {
using json = nlohmann::json;

inline constexpr std::array development_types{"Agriculture", "Commerce", "Infrastructure"};

inline json society_shares(const json& world, const std::string& owner, const std::string& group, const ProvinceIds* owned = nullptr) {
    json shares = json::object();
    double weighted_total = 0;
    const auto& provinces = world.at("provinces");
    const auto local_ids = owned ? ProvinceIds{} : owned_province_ids(provinces, owner);
    for (const auto& id : owned ? *owned : local_ids) {
        const auto& p = provinces.at(id);
        if (!p.at("habitable")) continue;
        const auto parts = p.at("demographics").value(group, json::object());
        double weight = 0, sum = 0;
        for (const auto& d : p.at("development")) weight += d.get<double>();
        for (const auto& amount : parts) sum += amount.get<double>();
        if (sum <= 0 || weight <= 0) continue;
        for (auto iter = parts.begin(); iter != parts.end(); ++iter) {
            if (iter.key() == "Uninhabited" || iter.key() == "Uninhabited Arctic" ||
                iter.key() == "No established religion") continue;
            double weighted = weight * iter.value().get<double>() / sum;
            shares[iter.key()] = shares.value(iter.key(), 0.0) + weighted;
            weighted_total += weighted;
        }
    }
    if (weighted_total > 0) for (auto& share : shares) share = share.get<double>() * 100.0 / weighted_total;
    return shares;
}

// New-campaign initialization from main._initialize_national_cultures (v235).
// Keep this out of restore: a loaded campaign may have deliberately changed its
// primary culture or state religion through the society controls.
inline void initialize_society_identities(json& world) {
    const std::array<std::pair<const char*, const char*>, 8> aliases{{
        {"Egyptian", "Egyptian Arabic"}, {"Scottish", "Scottish Gaelic"},
        {"Maghrebi", "Maghrebi Arabic"}, {"Tunisian", "Maghrebi Arabic"},
        {"Thai", "Tai"}, {"Nahuatl", "Nahua"}, {"Yucatec Maya", "Maya"},
        {"Amharic", "Ethiopian Highland"}
    }};
    auto dominant = [](const json& parts, const std::string& fallback) {
        if (!parts.is_object() || parts.empty()) return fallback;
        auto best = parts.end();
        for (auto it = parts.begin(); it != parts.end(); ++it) {
            if (!it.value().is_number()) continue;
            if (best == parts.end() || it.value().get<double>() > best.value().get<double>()) best = it;
        }
        return best == parts.end() ? fallback : best.key();
    };
    auto& provinces = world.at("provinces");
    const ProvinceOwners ownership(provinces);
    for (auto& [tag, country] : world.at("countries").items()) {
        const auto& owned = ownership.owned(tag);
        auto primary = country.value("primary_culture", std::string("Local culture"));
        for (const auto& alias : aliases) if (primary == alias.first) { primary = alias.second; break; }
        auto capital = provinces.end();
        for (const auto* field : {"capital", "capital_province", "capital_id"}) {
            auto candidate = provinces.find(country.value(field, std::string{}));
            if (candidate != provinces.end() && candidate->value("owner", std::string{}) == tag && candidate->value("habitable", true)) {
                capital = candidate;
                break;
            }
        }
        if (capital == provinces.end()) for (const auto& id : owned) {
            auto it = provinces.find(id);
            if (it->value("habitable", true)) { capital = it; break; }
        }
        const auto local = capital == provinces.end() ? json::object() : capital->value("demographics", json::object());
        const auto cultures = local.value("cultures", json::object());
        const auto shares = society_shares(world, tag, "cultures", &owned);
        if (!shares.contains(primary)) {
            primary = cultures.empty() ? dominant(shares, primary) : dominant(cultures, primary);
        }
        country["primary_culture"] = primary;
        if (country.contains("national_religion")) {
            country["primary_religion"] = country.at("national_religion").get<std::string>();
        } else if (!country.contains("primary_religion")) {
            json people = json::object();
            for (const auto& id : owned) {
                const auto& p = provinces.at(id);
                if (!p.value("habitable", false)) continue;
                const double population = p.value("urban", 0.) + p.value("rural", 0.);
                const auto parts = p.at("demographics").value("religions", json::object());
                double total = 0.;
                for (const auto& value : parts) if (value.is_number()) total += value.get<double>();
                if (total <= 0.) continue;
                for (const auto& faith : parts.items())
                    if (faith.value().is_number())
                        people[faith.key()] = people.value(faith.key(), 0.) + population * faith.value().get<double>() / total;
            }
            country["primary_religion"] = dominant(people, "Local religious traditions");
        }
    }
}

inline void monthly_society(json& world, const std::string& tag, const ProvinceIds* owned = nullptr) {
    if(tag=="Neutral")return;
    auto& country = world.at("countries").at(tag);
    const auto& budget = country.at("budget");
    const int dev_budget = budget.value("development", 50);
    const int cultural_budget = budget.value("cultural", 25);
    const double progress = .018 + std::clamp(dev_budget, 0, 100) * .00055;
    auto& provinces = world.at("provinces");
    const auto local_ids = owned ? ProvinceIds{} : owned_province_ids(provinces, tag);
    const auto focus_stability = country.value("stability", 75.0);
    const double unrest_change = focus_stability < 35 ? .8 : focus_stability < 55 ? .35 : -.25;
    const auto identities = std::array{
        std::pair{"cultures", country.value("primary_culture", std::string("Local culture"))},
        std::pair{"religions", country.value("primary_religion", std::string("Local faith"))}
    };
    for (const auto& id : owned ? *owned : local_ids) {
        auto& p = provinces.at(id);
        if (!p.at("habitable")) continue;
        const auto focus = p.value("development_focus", std::string("Agriculture"));
        for (const auto* kind : development_types) {
            auto& level = p.at("development").at(kind);
            if (level.get<int>() >= 10) continue;
            const auto focused = kind == focus;
            auto& track = p["development_progress"][kind];
            const double advance = (track.is_number() ? track.get<double>() : 0.0) + progress * (focused ? 2.2 : .22);
            track = advance;
            if (advance < 1.0) continue;
            level = level.get<int>() + 1;
            track = advance - 1.0;
            if (std::string(kind) == "Agriculture") p["rural"] = p.value("rural", 0) + 1000;
            if (std::string(kind) == "Commerce") p["urban"] = p.value("urban", 0) + 1000;
        }
        auto& demographics = p.at("demographics");
        const auto culture_parts = demographics.find("cultures");
        const auto diversity = culture_parts == demographics.end() ? 0 : std::max(0, static_cast<int>(culture_parts->size()) - 1);
        p["unrest"] = std::clamp(std::nearbyint(p.value("unrest", 0.0) + unrest_change + diversity * .12 - cultural_budget * .012), 0.0, 100.0);
        for (const auto& [group, target] : identities) {
            auto& parts = demographics[group];
            if (parts.empty()) parts = {{target, 100.0}};
            if (!parts.contains(target)) parts[target] = 0.0;
            auto other = parts.end();
            for (auto it = parts.begin(); it != parts.end(); ++it) {
                if (it.key() != target && (other == parts.end() || *it > *other)) other = it;
            }
            if (other != parts.end()) {
                const double delta = std::min(other->get<double>(), .03 + cultural_budget * .001);
                *other = other->get<double>() - delta;
                parts[target] = parts[target].get<double>() + delta;
            }
            // This preserves the source's tenth-percent demographic display/update precision.
            double used = 0;
            for (auto it = parts.begin(); it != parts.end(); ++it) {
                if (std::next(it) == parts.end()) *it = 100.0 - used;
                else {
                    *it = std::nearbyint(std::nearbyint(it->get<double>() * 100) / 10) / 10;
                    used += it->get<double>();
                }
            }
        }
        refresh_social_status(p);
    }
    const double penalty = std::floor(country.value("war_exhaustion", 0.0) / 25.0);
    country["stability"] = std::clamp(country.value("stability", 75.0) - penalty, 0.0, 100.0);
}

} // namespace wc
