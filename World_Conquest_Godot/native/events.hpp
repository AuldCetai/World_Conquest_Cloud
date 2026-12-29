#pragma once
#include "manpower.hpp"
#include "sim_jobs.hpp"
#include "world_systems.hpp"

#include <algorithm>
#include <cstdint>
#include <cstdio>
#include <map>
#include <string>
#include <nlohmann/json.hpp>
#include "campaign_options.hpp"

namespace wc {
using json = nlohmann::json;

namespace campaign_events {
// Invocation-local geography/army totals. Event effects modify only country
// money, stability and reserves, so these remain exact throughout advance().
// Country values and RNG are still read/applied in the original order.
struct CountryFacts {
    int territories = 0;
    int development = 0;
    int regiments = 0;
};
using CountryIndex = std::map<std::string, CountryFacts>;
inline CountryIndex country_index(const json& world) {
    CountryIndex result;
    const auto& provinces = world.at("provinces");
    constexpr size_t block=192;
    std::vector<const json*> rows;
    rows.reserve(provinces.size());
    for(const auto& p:provinces) rows.push_back(&p);
    std::vector<CountryIndex> sums((rows.size()+block-1)/block);
    sim_jobs::parallel_for(rows.size(),block,[&](size_t first,size_t end){
        auto& partial=sums[first/block];
        for(auto i=first;i<end;++i) {
            const auto& p=*rows[i];
            if(!p.at("habitable"))continue;
            auto& row=partial[p.at("owner").get_ref<const std::string&>()];
            ++row.territories;
            for(const auto& level:p.at("development"))row.development+=level.get<int>();
        }
    });
    for(const auto& partial:sums)for(const auto& [tag,entry]:partial){
        auto& row=result[tag];
        row.territories+=entry.territories;
        row.development+=entry.development;
    }
    for (const auto& army : world.at("military").at("armies")) {
        auto p = provinces.find(army.value("province", std::string{}));
        if (p != provinces.end() && p->at("owner") == army.at("owner"))
            result[army.at("owner").get<std::string>()].regiments += static_cast<int>(army.at("regiments").size());
    }
    return result;
}
inline const CountryFacts& facts(const CountryIndex& index, const std::string& tag) {
    static const CountryFacts empty;
    auto it = index.find(tag);
    return it == index.end() ? empty : it->second;
}
inline std::size_t sample(json& event_state, std::size_t count) {
    auto seed = event_state.value("rng", std::uint64_t{235});
    seed = seed * 6364136223846793005ull + 1442695040888963407ull;
    event_state["rng"] = seed;
    return count ? static_cast<std::size_t>((seed >> 32) % count) : 0;
}

inline bool owns_land(const json& world, const std::string& tag) {
    for (const auto& p : world.at("provinces")) {
        if (p.at("habitable") && p.at("owner") == tag) return true;
    }
    return false;
}

inline bool eligible(const json& world, const std::string& tag, const json& requirement, const CountryIndex* index = nullptr) {
    const auto& c = world.at("countries").at(tag);
    const auto& date = world.at("date");
    const int year = date.at("year"), month = date.at("month"), day = date.at("day");
    char stamp[16];
    std::snprintf(stamp, sizeof(stamp), "%04d-%02d-%02d", year, month, day);
    const int legacy_turn = (year - world.at("start_year").get<int>()) * 12 + month;
    if (requirement.value("min_date", std::string{}) > stamp || requirement.value("past_date", std::string("9999-12-31")) < stamp ||
        requirement.value("max_date", std::string("9999-12-31")) < stamp ||
        year < requirement.value("min_year", 0) || year > requirement.value("max_year", 9999) ||
        legacy_turn < requirement.value("min_turn", 0) || legacy_turn > requirement.value("max_turn", 99999) ||
        c.value("stability", 75.0) < requirement.value("min_stability", 0.0) ||
        (requirement.contains("min_treasury") && c.value("treasury", 0.0) < requirement.at("min_treasury").get<double>()) ||
        (requirement.contains("required_government") && c.at("governance") != requirement.at("required_government"))) return false;
    const auto& technologies = c.at("technologies");
    if (technologies.size() < requirement.value("technologies_at_least", std::size_t{0}) ||
        (requirement.contains("required_technology") && std::find(technologies.begin(), technologies.end(), requirement.at("required_technology")) == technologies.end())) return false;
    int territories = 0, development = 0, regiments = 0;
    if (index) {
        const auto& row = facts(*index, tag);
        territories = row.territories;
        development = row.development;
        if (requirement.contains("armies_at_least")) regiments = row.regiments;
    } else {
        for (const auto& p : world.at("provinces")) if (p.at("habitable") && p.at("owner") == tag) {
            ++territories;
            for (const auto& level : p.at("development")) development += level.get<int>();
        }
        if (requirement.contains("armies_at_least")) for (const auto& army : world.at("military").at("armies")) {
            const auto id = army.value("province", std::string{});
            if (world.at("provinces").contains(id) && world.at("provinces").at(id).at("owner") == tag && army.at("owner") == tag)
                regiments += static_cast<int>(army.at("regiments").size());
        }
    }
    return territories >= requirement.value("min_territories", 0) && development >= requirement.value("development_levels_at_least", 0) &&
           regiments >= requirement.value("armies_at_least", 0);
}

inline std::string apply(json& country, const json& effect, const json& prices,int day=1) {
    int treasury = effect.value("treasury", 0);
    const auto resources = effect.value("resources", json::object());
    for (const auto& [good, amount] : resources.items()) treasury += amount.get<int>() * prices.value(good, 0);
    const int stability = effect.value("stability", 0), manpower = effect.value("manpower", 0);
    if (treasury != 0) country["treasury"] = std::round(std::max(0.0, country.value("treasury", 0.0) + treasury) * 100) / 100;
    if (stability != 0) country["stability"] = std::clamp(country.value("stability", 75.0) + stability, 0.0, 100.0);
    if (manpower != 0) {
        const int before = country.value("manpower", 0);
        const int after = std::clamp(before + manpower, 0, country.value("manpower_capacity", 0));
        country["manpower"] = after;
        if (manpower < 0) wc::manpower::record_spending(country, day, before - after);
    }
    if(effect.contains("prestige"))country["prestige"]=std::clamp(systems::num(country,"prestige")+systems::num(effect,"prestige"),-100.,100.);
    for(const auto key:{"corruption","inflation"})if(effect.contains(key))country[key]=std::clamp(systems::num(country,key)+systems::num(effect,key),0.,std::string(key)=="inflation"?1000.:100.);
    if(effect.contains("infamy"))country["infamy"]=std::max(0.,systems::num(country,"infamy")+systems::num(effect,"infamy"));
    if(effect.contains("heretic_tolerance")||effect.contains("heathen_tolerance")){
        country["religious_modifiers"][effect.value("modifier_id",std::string("event_tolerance"))]={{"source","temporary_event"},{"heretic",systems::num(effect,"heretic_tolerance")},{"heathen",systems::num(effect,"heathen_tolerance")},{"expires_day",day+std::max(1,effect.value("tolerance_days",365))}};
        country["religious_dirty"]=true;
    }
    return "Treasury " + std::to_string(treasury) + " ducats, stability " + std::to_string(stability) + ", manpower " + std::to_string(manpower) + ".";
}

inline json option_effect(json& events, const json& option, std::string& description) {
    const auto chance = option.value("random_outcome", json::object());
    if (chance.empty()) {
        description = option.value("outcome", std::string{});
        return option.value("effect", json::object());
    }
    const bool success = sample(events, 100) < static_cast<std::size_t>(std::clamp(chance.value("good_chance_percent", 50), 0, 100));
    description = chance.value(success ? "good_outcome" : "other_outcome", std::string{});
    return chance.value(success ? "good_effect" : "other_effect", json::object());
}

inline void initialize(json& world, const json& rules, unsigned seed) {
    world["events"] = {{"rng", seed}, {"pending", json::array()}, {"national_seen", json::object()},
                       {"last_anniversary", 0}, {"objectives", json::object()}};
    auto& events = world["events"];
    const auto objectives = rules.value("secret_objectives", json::array());
    if (objectives.empty()) return;
    const auto player = world.at("player_tag").get<std::string>();
    const auto& entry = objectives.at(sample(events, objectives.size()));
    events["objectives"][player] = {{"id", entry.at("id")}, {"completed", false}};
    events["pending"].push_back({{"type", "notice"}, {"heading", "Secret Objective"},
        {"title", entry.at("title")}, {"description", entry.at("description")}});
}

inline void advance(json& world, const json& rules, const json& prices) {
    if (!world.contains("events") || rules.empty()) return;
    auto& events = world["events"];
    const auto& date = world.at("date");
    const int year = date.at("year"), turn = world.at("day");
    const int elapsed = year - world.at("start_year").get<int>();
    const auto player = world.at("player_tag").get<std::string>();
    const bool anniversary = date.at("month") == 1 && date.at("day") == 1 && events["last_anniversary"] != turn;
    auto& objectives = events["objectives"];
    const bool pursuing = objectives.contains(player) && !objectives.at(player).value("completed", false);
    if (!anniversary && !pursuing) return;
    const auto geography = country_index(world);
    if (anniversary) {
        events["last_anniversary"] = turn;
        if (elapsed % 5 == 0) {
            const auto globals = rules.value(campaign_options::choice(world,"world_events","random")=="random" ? "global_events" : "historical_world_events", json::array());
            json candidates = json::array();
            for (const auto& item : globals) if (eligible(world, player, item.value("requirements", json::object()), &geography)) candidates.push_back(item);
            if (candidates.empty()) candidates = globals;
            if (!candidates.empty()) {
                auto event = candidates[sample(events, candidates.size())];
                const auto effect = event.value("effect", json::object());
                std::string outcome;
                for (auto& [tag, country] : world["countries"].items()) if (tag != "Neutral" && facts(geography, tag).territories > 0) {
                    outcome = apply(country, effect, prices, world.at("day"));
                }
                event["description"] = event.value("description", std::string{}) + "\n\nWorld-wide effect: " + outcome;
                event["type"] = "notice";
                event["heading"] = "World Event";
                events["pending"].push_back(event);
            }
        }
        if (elapsed % 2 == 0 && !rules.value("japan_catalog_active",false) && facts(geography, player).territories > 0) {
            const auto& tag = player;
            auto& seen = events["national_seen"][tag];
            if (!seen.is_array()) seen = json::array();
            json all = json::array(), candidates = json::array();
            for (const auto& item : rules.at("player_events")) if (eligible(world, tag, item.value("requirements", json::object()), &geography)) {
                all.push_back(item);
                if (std::find(seen.begin(), seen.end(), item.at("id")) == seen.end()) candidates.push_back(item);
            }
            if (candidates.empty()) { candidates = all; seen = json::array(); }
            if (!candidates.empty()) {
                auto event = candidates[sample(events, candidates.size())];
                seen.push_back(event.at("id"));
                event["type"] = "choice";
                event["heading"] = "National Event";
                events["pending"].push_back(event);
            }
        }
    }
    // Older saves can still contain AI objectives. Never roll or pay those.
    if (pursuing && facts(geography, player).territories > 0) {
        const auto& tag = player;
        auto& status = objectives.at(tag);
        for (const auto& goal : rules.at("secret_objectives")) if (goal.at("id") == status.at("id") && eligible(world, tag, goal.value("requirements", json::object()), &geography)) {
            status["completed"] = true;
            const auto result = apply(world["countries"][tag], goal.value("reward", json::object()), prices, world.at("day"));
            events["pending"].push_back({{"type", "notice"}, {"heading", "Secret Objective Completed"},
                {"title", goal.at("title")}, {"description", result}});
            break;
        }
    }
}

inline json acknowledge(json& world, int option_index, const json& prices) {
    auto& events = world["events"];
    auto& pending = events["pending"];
    if (pending.empty()) return {{"ok", false}, {"message", "No pending event."}};
    const auto event = pending.front();
    if (event.at("type") == "choice") {
        const auto& choices = event.at("options");
        if (option_index < 0 || option_index >= static_cast<int>(choices.size())) return {{"ok", false}, {"message", "Choose a valid option."}};
        const auto& option = choices.at(option_index);
        std::string description;
        const auto effect = option_effect(events, option, description);
        const auto player = world.at("player_tag").get<std::string>();
        const auto outcome = apply(world["countries"][player], effect, prices, world.at("day"));
        pending.erase(pending.begin());
        world["log"].push_back(option.value("label",std::string("Decision"))+": "+description+" "+outcome);
    } else {
        pending.erase(pending.begin());
    }
    return {{"ok", true}};
}
} // namespace campaign_events
} // namespace wc
