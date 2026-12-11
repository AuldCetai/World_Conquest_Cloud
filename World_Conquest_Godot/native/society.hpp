#pragma once

#include "social_status.hpp"
#include <algorithm>
#include <array>
#include <cmath>
#include <string>
#include <nlohmann/json.hpp>

namespace wc {
using json = nlohmann::json;

inline constexpr std::array development_types{"Agriculture", "Commerce", "Infrastructure"};

inline json society_shares(const json& world, const std::string& owner, const std::string& group) {
    json shares = json::object();
    double weighted_total = 0;
    for (const auto& p : world.at("provinces")) {
        if (p.at("owner") != owner || !p.at("habitable")) continue;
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
    for (auto& [tag, country] : world.at("countries").items()) {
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
        if (capital == provinces.end()) for (auto it = provinces.begin(); it != provinces.end(); ++it) {
            if (it->value("owner", std::string{}) == tag && it->value("habitable", true)) { capital = it; break; }
        }
        const auto local = capital == provinces.end() ? json::object() : capital->value("demographics", json::object());
        const auto cultures = local.value("cultures", json::object());
        const auto shares = society_shares(world, tag, "cultures");
        if (!shares.contains(primary)) {
            primary = cultures.empty() ? dominant(shares, primary) : dominant(cultures, primary);
        }
        country["primary_culture"] = primary;
        country["primary_religion"] = country.value("national_religion",country.value("primary_religion",dominant([&] { json people=json::object(); for(const auto& p:provinces)if(p.value("owner",std::string{})==tag&&p.value("habitable",false)){const double pop=p.value("urban",0.)+p.value("rural",0.);const auto parts=p.at("demographics").value("religions",json::object());double total=0.;for(const auto& v:parts)if(v.is_number())total+=v.get<double>();if(total>0)for(const auto& faith:parts.items())if(faith.value().is_number())people[faith.key()]=people.value(faith.key(),0.)+pop*faith.value().get<double>()/total;}return people;}(), "Local religious traditions")));
    }
}

inline void monthly_society(json& world, const std::string& tag) {
    if(tag=="Neutral")return;
    auto& country = world.at("countries").at(tag);
    const auto& budget = country.at("budget");
    const int dev_budget = budget.value("development", 50);
    const int cultural_budget = budget.value("cultural", 25);
    const double progress = .018 + std::clamp(dev_budget, 0, 100) * .00055;
    for (auto& p : world.at("provinces")) {
        if (p.at("owner") != tag || !p.at("habitable")) continue;
        for (const auto* kind : development_types) {
            auto& level = p.at("development").at(kind);
            if (level.get<int>() >= 10) continue;
            const auto focused = kind == p.value("development_focus", std::string("Agriculture"));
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
        const auto diversity = std::max(0, static_cast<int>(demographics.value("cultures", json::object()).size()) - 1);
        const double stability = country.value("stability", 75.0);
        double change = stability < 35 ? .8 : stability < 55 ? .35 : -.25;
        p["unrest"] = std::clamp(std::nearbyint(p.value("unrest", 0.0) + change + diversity * .12 - cultural_budget * .012), 0.0, 100.0);
        for (const auto& [group, target] : std::array{
                 std::pair{"cultures", country.value("primary_culture", std::string("Local culture"))},
                 std::pair{"religions", country.value("primary_religion", std::string("Local faith"))}}) {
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
