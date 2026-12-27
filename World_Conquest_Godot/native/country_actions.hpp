#pragma once
#include "world_systems.hpp"
#include "society.hpp"
#include "government_reform_policy.hpp"
namespace wc {
inline json country_research(json& state,const json& content_rules,const std::string& tag, const std::string& technology) {
        auto& country = state["countries"][tag];
        auto& seen = country["technologies"];
        for (const auto& tech : content_rules.at("technologies")) {
            if (tech.at("id") != technology) continue;
            if (std::find(seen.begin(), seen.end(), technology) != seen.end()) return systems::result(false,"Already researched.");
            for (const auto& prerequisite : tech.value("prerequisites", json::array()))
                if (std::find(seen.begin(), seen.end(), prerequisite) == seen.end()) return systems::result(false,"Research the prerequisite first.");
            if(!meets_values(country,tech))return systems::result(false,"National Values do not meet this technology requirement.");
            const double cost = state_finance::price(state,tag,tech.value("cost", 0.0));
            if (country.value("treasury", 0.0) < cost) return systems::result(false,"Insufficient treasury.");
            country["treasury"] = country.at("treasury").get<double>() - cost;
            country["income_bonus"] = country.value("income_bonus", 0.0) + tech.value("income_bonus", 0.0);
            country["recruitment_discount"] = country.value("recruitment_discount", 0.0) + tech.value("recruitment_discount", 0.0);
            seen.push_back(technology);
            return systems::result(true,"Researched " + tech.at("name").get<std::string>() + ".");
        }
        return systems::result(false,"Unknown technology.");
    }

inline json country_set_religion(json& state,const std::string& tag,const std::string& faith){
    const auto shares=society_shares(state,tag,"religions");
    if(!shares.contains(faith)||shares.at(faith).get<double>()<=50.)return systems::result(false,"A national religion requires more than 50% of national population.");
    state["countries"][tag]["primary_religion"]=faith;if(state.contains("world_systems")){const std::set<std::string> affected{tag};systems::refresh_religion(state,&affected);}return systems::result(true,"National religion changed to "+faith+".");
}
inline json country_government(json& state,const json& content_rules,const std::string& tag, const std::string& id) {
        for (const auto& kind : content_rules.value("governments", json::array())) {
            if (kind.at("id") != id) continue;
            auto& country = state["countries"][tag];
            if(!meets_values(country,kind))return systems::result(false,"National Values do not meet this government requirement.");
            country["government_type"]=kind.value("type",std::string("monarchy"));country["reforms"]=json::object();country["reform_days"]=json::object();
            country["governance"] = id;
            country["government"] = kind;
            country["religious_dirty"] = true;
            return systems::result(true,"Government changed to " + kind.at("name").get<std::string>() + ".");
        }
        return systems::result(false,"Unknown government.");
    }
}
