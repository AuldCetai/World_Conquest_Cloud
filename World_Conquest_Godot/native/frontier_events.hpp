#pragma once
#include "frontier.hpp"

namespace wc::frontier_events {
using nlohmann::json;
using std::string;

inline string style(const json& world, const string& tag) {
    const auto& c=world.at("countries").at(tag);
    if(frontier::member(c))return c.at("local_style").get<string>();
    // Keep old charts and their pending story chains intact.
    if(!world.contains("region_modules"))return {};
    for(const auto& part:world.at("region_modules"))if(part.at("id")=="frontier"){
        if(ming::member(c))return "ming";
        if(tag=="JJOS")return "korea";
        if(tag=="JCHZ"||tag=="JNAZ"||tag=="JAMA"||tag=="JMYK"||tag=="JYAE")return "ryukyu";
        break;
    }
    return {};
}

inline bool in_season(const json& e,const json& date) {
    const int month=date.at("month");
    const auto& season=e.at("season");
    return season=="any" || (season=="winter" && (month>=11 || month<=3))
                         || (season=="summer" && month>=5 && month<=9);
}

inline json definition(const json& story,const json& policies) {
    const auto& effects=policies.at(story.at("policy").get<string>());
    json options=json::array();
    for(int k=0;k<2;++k)options.push_back({
        {"label_en",story.at(k?"b":"a")},{"option_id",k?"B":"A"},
        {"effects",effects.at(k)},{"random_outcomes",json::array()},{"followup",nullptr}
    });
    return {{"id",story.at("id")},{"category",story.at("category")},
            {"regional_style",story.at("style")},{"regional_art",story.at("art")},
            {"season",story.at("season")},{"options",std::move(options)},
            {"title_en",story.at("title")},{"description_en",story.at("description")},
            {"trigger","pool"},{"selection_weight",100},{"once_only",false},{"chain_id",nullptr},
            {"earliest_year",1400},{"latest_year",1600},{"cooldown_months",48}};
}
}
