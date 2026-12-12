#pragma once
#include <nlohmann/json.hpp>
#include <algorithm>
#include <cmath>
#include <string>

namespace wc {
inline nlohmann::json trade_road_bonus(const nlohmann::json& world,const nlohmann::json& config,
    const std::string& source,const std::string& target,const std::string& source_province,const std::string& target_province) {
    using json=nlohmann::json;
    json result={{"road_available",false},{"road_total_length",0.},{"road_paved_length",0.},
        {"road_paved_fraction",0.},{"road_bonus_rate",0.},{"road_bonus_percent",0.},
        {"road_reason","no_physical_road_dataset"}};
    const auto input=config.find("_trade_roads");
    if(input==config.end()||!input->is_object())return result;
    const auto id=world.value("id",std::string{});
    const json* adapter=&*input;
    if(input->contains("maps")) {
        const auto& maps=input->at("maps");
        if(!maps.is_object()||!maps.contains(id))return result;
        adapter=&maps.at(id);
    }
    if(adapter->value("map_id",std::string{})!=id||!adapter->value("has_physical_roads",false))return result;
    const auto& centres=adapter->at("market_centres");
    if(!centres.contains(source)||!centres.contains(target)||centres.at(source)!=source_province||centres.at(target)!=target_province) {
        result["road_reason"]="market_centre_changed";return result;
    }
    const auto key=source<target?source+"|"+target:target+"|"+source;
    const auto& routes=adapter->at("routes");
    if(!routes.contains(key))return result;
    const auto& route=routes.at(key);
    if(!route.value("available",false)){result["road_reason"]=route.value("reason",std::string{"no_connected_road"});return result;}
    const double total=route.value("total_length",0.);
    if(!std::isfinite(total)||total<=0)return result;
    double paved=0.;
    const auto& provinces=world.at("provinces");
    for(const auto& [province,length]:route.at("province_lengths").items()) {
        if(!provinces.contains(province)||!length.is_number())continue;
        const auto& p=provinces.at(province);
        const auto& development=p.value("development",json::object());
        const double level=development.value("Agriculture",0.)+development.value("Commerce",0.)+development.value("Infrastructure",0.);
        const double distance=length.get<double>();
        if(level>=6&&std::isfinite(distance)&&distance>0)paved+=distance;
    }
    paved=std::clamp(paved,0.,total);
    const double fraction=paved/total,rate=fraction>0?.01+.04*fraction:0.;
    result.update({{"road_available",true},{"road_total_length",total},{"road_paved_length",paved},
        {"road_paved_fraction",fraction},{"road_bonus_rate",rate},{"road_bonus_percent",rate*100.},
        {"road_reason",fraction>0?"paved_share":"no_paved_sections"}});
    return result;
}
} // namespace wc
