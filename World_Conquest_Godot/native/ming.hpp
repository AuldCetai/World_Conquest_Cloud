#pragma once
#include <nlohmann/json.hpp>
#include <string>
#include "mandate_effects.hpp"

// Ming polities are a region of the shared campaign. JMOG and JMYK are
// Japanese houses, so membership must never be inferred from a prefix.
namespace wc::ming {
using json = nlohmann::json;
inline constexpr const char *throne = "JMNG";

inline bool member(const json& country) {
    auto region = country.find("region_pack");
    return region != country.end() && *region == "ming";
}
inline bool realm(const json& world, const std::string& tag) {
    auto countries = world.find("countries");
    return countries != world.end() && countries->contains(tag) && member(countries->at(tag));
}

// River effects are properties of a road leg, never of the province itself.
// Route estimates, dispatch, and combat all read the same edge.
struct Crossing {
    const char* type = "";
    int delay = 0;
    int attack_penalty = 0;
};
inline Crossing crossing(const json& source, const std::string& destination) {
    const auto roads = source.find("ming_crossings");
    if (roads == source.end() || !member(source)) return {};
    const auto kind = roads->find(destination);
    if (kind != roads->end()) {
        if (*kind == "bridge") return {"bridge", 1, 1};
        if (*kind == "ferry") return {"ferry", 3, 2};
    }
    return {};
}

// Derive political status from the live household and actual subject contracts.
// No second government ledger, cached overlords or personal names in saves.
inline json mandate(const json& world) {
    const auto current=mandate_effects::holder(world);
    if(current.empty()||!world.at("countries").contains(current))return {};
    const auto& countries = world.at("countries");
    const auto& court = countries.at(current);
    if (court.value("eliminated", false)) return {};
    auto vassals = json::array();
    for (const auto& [tag, contract] : world.at("nation").at("subjects").items()) {
        if (contract.at("overlord") == current && (contract.at("kind") == "vassal" || contract.at("kind") == "tributary") &&
            countries.contains(tag) && !countries.at(tag).value("eliminated", false))
            vassals.push_back(tag);
    }
    const auto& seats = court.at("household_people");
    const auto& records = world.at("people").at("records");
    const auto ruler = seats.value("ruler", std::string{});
    return {{"title", "Mandate of Heaven"}, {"holder", current},
            {"emperor", records.contains(ruler) ? records.at(ruler).at("name") : json("Vacant")},
            {"person", ruler}, {"dynasty", court.value("dynasty", std::string{})},
            {"capital", court.value("capital", std::string{})}, {"vassals", std::move(vassals)}};
}

inline const char* family(unsigned i) {
    static constexpr const char* pool[] = {"Li","Wang","Chen","Zhao","Liu","Shen","Hu","Xu","Zhang","Sun","Yang","Gu"};
    return pool[i % 12];
}
inline const char* given(unsigned i, bool female = false) {
    static constexpr const char* men[] = {"Zhong","Wen","Yong","Zhen","Liang","Yuan","Gang","Cheng","Ren","Jian","Zhi","Xian"};
    static constexpr const char* women[] = {"Lan","Mei","Qing","Zhen","Hua","Lian","Xiu","Yu","Ling","Yun","Fang","Yue"};
    return (female ? women : men)[i % 12];
}
} // namespace wc::ming
