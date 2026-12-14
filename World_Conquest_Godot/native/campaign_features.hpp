#pragma once
#include <nlohmann/json.hpp>
#include <string>
#include <string_view>

// Reuse the proven regional engines; Japanese political/event content remains
// separately gated. Old saves receive an explicit additive, logged model stamp.
namespace wc::campaign_features {
inline bool enabled_id(std::string_view id) {
    return id=="japan_1400" || id=="world_1400" || id=="north_america";
}
inline bool enabled(const nlohmann::json& world) {
    return enabled_id(world.value("id",std::string{}));
}
inline bool model(const nlohmann::json& value) {
    return enabled_id(value.value("map_id",std::string{}));
}
inline bool japanese(const nlohmann::json& world) {
    return world.value("id",std::string{})=="japan_1400";
}
inline void stamp(nlohmann::json& world,bool loading) {
    if(!enabled(world)||japanese(world))return;
    if(!world.contains("regional_model_version") && loading)
        world["log"].push_back("Regional model v1 enabled: monthly population, research, local recruitment, road supply and phased combat. Existing population, buildings, armies and history preserved; no past months replayed.");
    world["regional_model_version"]=1;
}
inline std::string unit_name(std::string_view type,const char* original) {
    if(type=="infantry")return "Infantry";
    if(type=="militia")return "Peasant Levy";
    if(type=="light_infantry")return "Light Infantry";
    if(type=="spearmen")return "Spearmen";
    if(type=="pikemen")return "Pikemen";
    if(type=="heavy_infantry")return "Men-at-Arms";
    if(type=="elite_infantry")return "Veteran Infantry";
    if(type=="archers")return "Archers";
    if(type=="matchlock")return "Matchlock Infantry";
    if(type=="musketeers")return "Musketeers";
    if(type=="cavalry")return "Cavalry";
    if(type=="light_cavalry")return "Light Cavalry";
    if(type=="heavy_cavalry")return "Heavy Cavalry";
    if(type=="mounted_gunners")return "Mounted Gunners";
    return original;
}
inline std::string regional_text(std::string value) {
    for(const auto& [from,to]:std::initializer_list<std::pair<std::string,std::string>>{
        {"Ashigaru","Infantry"},{"Yari","Pike"},{"Clan","Noble"},{"Samurai","Professional Soldier"},
        {"Domain Army","Standing Army"},{"Temple","Religious"}}){
        std::size_t offset=0;
        while((offset=value.find(from,offset))!=std::string::npos){value.replace(offset,from.size(),to);offset+=to.size();}
    }
    return value;
}
}
