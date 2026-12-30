#pragma once

#include "social_status.hpp"
#include "economy.hpp"
#include "japan_dutch_settlement.hpp"
#include "province_index.hpp"
#include <algorithm>
#include <array>
#include <cmath>
#include <map>
#include <string>
#include <string_view>
#include <nlohmann/json.hpp>

namespace wc {
using json = nlohmann::json;

inline constexpr std::array development_types{"Agriculture", "Commerce", "Infrastructure"};

inline json national_group_totals(const json& world, const std::string& owner, const std::string& group, const ProvinceIds* owned = nullptr) {
    const auto& provinces = world.at("provinces");
    const auto local_ids = owned ? ProvinceIds{} : owned_province_ids(provinces, owner);
    struct Totals { double people = 0, development = 0; };
    std::map<std::string,Totals> totals;
    double represented = 0;
    for (const auto& id : owned ? *owned : local_ids) {
        const auto& p = provinces.at(id);
        if (!p.value("habitable",false) || p.value("water",false) || p.value("impassable",false)) continue;
        const double population = p.value("urban",0LL) + p.value("rural",0LL);
        if (population <= 0) continue;
        const auto demographics = p.find("demographics");
        if (demographics == p.end()) continue;
        const auto parts = demographics->find(group);
        if (parts == demographics->end() || !parts->is_object()) continue;
        double sum = 0, dev = 0;
        for (const auto& v : *parts) sum += std::max(0., v.get<double>());
        if (sum <= 0) continue;
        const auto development = p.find("development");
        if (development != p.end()) for (const auto& v : *development) dev += v.get<double>();
        for (const auto& [key, amount] : parts->items()) {
            if (key == "Uninhabited" || key == "Uninhabited Arctic" || key == "No established religion") continue;
            const double fraction = amount.get<double>() / sum;
            if (fraction <= 0) continue;
            auto& out = totals[key];
            out.people += population * fraction;
            out.development += dev * fraction;
            represented += population * fraction;
        }
    }
    json result = json::object();
    for (const auto& [key, t] : totals) {
        result[key] = {{"population", t.people}, {"percentage", 100. * t.people / represented}, {"development",t.development}};
    }
    return result;
}

inline json society_shares(const json& world, const std::string& owner, const std::string& group, const ProvinceIds* owned = nullptr) {
    json shares = json::object();
    const auto totals = national_group_totals(world, owner, group, owned);
    for (const auto& [key, values] : totals.items()) shares[key] = values.at("percentage");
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
        if(auto v=p.find("development_progress");v!=p.end())province_ram::unpack_numbers(*v,province_ram::progress_keys);
        for (const auto* kind : development_types) {
            auto& level = p.at("development").at(kind);
            if (level.get<int>() >= 10) continue;
            const auto focused = kind == focus;
            auto& track = p["development_progress"][kind];
            double office_bonus=0.,elite_jobs=0.;
            for(const auto* office:{"Agricultural Office","Commercial Office","Public Works Office"})elite_jobs+=1500.*economy_detail::num(economy_detail::object(p,"buildings"),office);
            const double elite=economy_detail::num(economy_detail::object(economy_detail::object(p,"demographics"),"social_counts"),"Elite");
            const auto office=std::string(kind)=="Agriculture"?"Agricultural Office":std::string(kind)=="Commerce"?"Commercial Office":"Public Works Office";
            if(economy_detail::num(economy_detail::object(p,"buildings"),office)>0)office_bonus=.5*std::min(1.,elite/std::max(1.,elite_jobs));
            const double advance = (track.is_number() ? track.get<double>() : 0.0) + progress * (focused ? 2.2 : .22)*(1.+office_bonus);
            track = advance;
            if (advance < 1.0) continue;
            level = level.get<int>() + 1;
            track = advance - 1.0;
            // Japanese development raises local carrying capacity. Actual
            // residents enter through the monthly census or an event.
            if (world.value("id","")=="japan_1400") continue;
            if (std::string(kind) == "Agriculture") p["rural"] = p.value("rural", 0) + 1000;
            if (std::string(kind) == "Commerce") p["urban"] = p.value("urban", 0) + 1000;
        }
        if(province_ram::packed(p)) {
            if(auto v=p.find("development_progress");v!=p.end())province_ram::pack_numbers(*v,province_ram::progress_keys);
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
                // The chartered community retains its culture while the
                // island stands. Population losses and migration still apply.
                if (it.key()=="Dutch" && group==std::string_view("cultures") && dutch::founded(p)) continue;
                if (it.key() != target && (other == parts.end() || *it > *other)) other = it;
            }
            if (other != parts.end()) {
                const double delta = std::min(other->get<double>(), .03 + cultural_budget * .001);
                *other = other->get<double>() - delta;
                parts[target] = parts[target].get<double>() + delta;
            }
            // Keep sub-tenth monthly changes. The UI rounds shares for display.
            normalize_population_shares(parts);
        }
        refresh_social_status(p);
    }
    const double penalty = std::floor(country.value("war_exhaustion", 0.0) / 25.0);
    country["stability"] = std::clamp(country.value("stability", 75.0) - penalty, 0.0, 100.0);
}

} // namespace wc
