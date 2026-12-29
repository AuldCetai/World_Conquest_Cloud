#pragma once
#include <algorithm>
#include <nlohmann/json.hpp>
#include <string>
#include <vector>

// The v291 land survey and coastal chart remain intact. A pre-expansion
// save has no offshore records. Only the installed chart can supply them.
namespace wc::bluewater {
using json = nlohmann::json;
inline constexpr auto version = "ocean_expansion_version";
inline bool member(const json& row) {
    auto pack=row.find("region_pack");
    return pack!=row.end() && *pack=="bluewater";
}

inline const char* restore(json& world, const json& chart, bool& added) {
    added=false;
    static constexpr auto incompatible="Saved ocean chart does not match the installed geography.";
    if(!chart.contains(version))return world.contains(version)?incompatible:nullptr;
    if(chart.at(version)!=1 || chart.at("id")!="japan_1400" || world.at("id")!=chart.at("id"))
        return incompatible;
    // A partially truncated new save must still fail the caller's full ID check.
    if(world.contains(version))return world.at(version)==chart.at(version)?nullptr:incompatible;
    auto& saved=world.at("provinces");
    const auto& installed=chart.at("provinces");
    if(world.value("province_setup_revision",0)!=291 || chart.value("province_setup_revision",0)!=291 ||
       chart.value("administrative_setup_revision",0)!=291 || saved.size()!=8059 ||
       installed.size()<=saved.size())return incompatible;

    std::vector<std::string> additions,coasts;
    for(const auto& [id,p]:installed.items()) {
        if(member(p)) {
            if(saved.contains(id) || !p.value("water",false) || p.value("habitable",true) ||
               !p.value("impassable",false) || p.at("owner")!="Neutral" || p.at("controller")!="Neutral" ||
               p.at("id")!=id || p.at("continent")!="Sea Zone" || !p.at("travel_neighbors").empty() ||
               !p.at("neighbors").is_array() || p.at("neighbors").empty())return incompatible;
            for(const auto& next:p.at("neighbors")) {
                const auto edge=installed.find(next.get_ref<const std::string&>());
                if(edge==installed.end() || !edge->value("water",false))return incompatible;
                const auto& back=edge->at("neighbors");
                if(std::find(back.begin(),back.end(),id)==back.end())return incompatible;
            }
            additions.push_back(id);
            continue;
        }
        const auto old=saved.find(id);
        if(old==saved.end() || p.value("water",false)!=old->value("water",false))return incompatible;
        if(!p.value("water",false))continue;
        // Only append entries referring to new water. Do not repair, remove
        // or silently replace legacy coastline or land links.
        auto prior=json::array();
        for(const auto& next:p.at("neighbors")) {
            if(saved.contains(next.get_ref<const std::string&>()))prior.push_back(next);
        }
        if(prior!=old->at("neighbors"))return incompatible;
        if(prior.size()!=p.at("neighbors").size())coasts.push_back(id);
    }
    if(additions.size()+saved.size()!=installed.size() || coasts.empty())return incompatible;
    for(const auto& id:additions) {
        auto& water=saved[id]=installed.at(id);
        water["base_income"]=0;
        water["development_focus"]="Agriculture";
        water["development_progress"]=json::object();
        water["unrest"]=0.;
    }
    for(const auto& id:coasts)saved[id]["neighbors"]=installed.at(id).at("neighbors");
    for(const auto key:{"world_rect","region_modules",version})world[key]=chart.at(key);
    world["log"].push_back("Ocean charts expanded. Land, coastal waters and previous discoveries retained.");
    added=true;
    return nullptr;
}
} // namespace wc::bluewater
