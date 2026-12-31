#pragma once
#include "japan_roads.hpp"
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
    const bool japan=id=="japan_1400";
    const auto lengths=route.find("province_lengths");
    if(lengths==route.end()||!lengths->is_object()||lengths->empty()){
        result["road_reason"]="missing_section";return result;
    }
    if(!route.contains("total_length")||!route.at("total_length").is_number())return result;
    const double total=route.at("total_length").get<double>();
    if(!std::isfinite(total)||total<=0)return result;
    double paved=0.,post=0.,imperial=0.,surveyed=0.;
    const auto& provinces=world.at("provinces");
    for(const auto& [province,length]:lengths->items()) {
        if(!provinces.contains(province)){
            if(japan){result["road_reason"]="missing_section";return result;}
            continue;
        }
        const auto& p=provinces.at(province);
        const double distance=length.is_number()?length.get<double>():0.;
        if(!std::isfinite(distance)||distance<=0){
            if(japan){result["road_reason"]="invalid_section";return result;}
            continue;
        }
        if(japan) {
            surveyed+=distance;
            if(!japan_roads::settled(p)){result["road_reason"]="unsettled_section";return result;}
            if(japan_roads::paved(p))paved+=distance;
            const int tier=japan_roads::level(p);
            if(tier==1)post+=distance;
            else if(tier==2)imperial+=distance;
        }else{
            const auto& development=p.value("development",json::object());
            const double level=development.value("Agriculture",0.)+development.value("Commerce",0.)+development.value("Infrastructure",0.);
            if(level>=6)paved+=distance;
        }
    }
    paved=std::clamp(paved,0.,total);
    const double fraction=paved/total,paving=fraction>0?.01+.04*fraction:0.;
    double rate=paving;
    if(japan) {
        // Mixed routes include their sea distance in the surveyed total.
        // Allow the summed rounding error of the individual map lengths.
        double sea=0.;
        if(route.contains("sea_leg")){
            const auto& leg=route.at("sea_leg");
            if(!leg.contains("length")||!leg.at("length").is_number()){
                result["road_reason"]="invalid_section";return result;
            }
            sea=leg.at("length").get<double>();
        }
        if(!std::isfinite(sea)||sea<0.||std::abs(surveyed+sea-total)>.001){
            result["road_reason"]="invalid_section";return result;
        }
        // Each physical segment counts once, regardless of who owns it.
        // Tier 2 supersedes tier 1 and both also qualify for ordinary paving.
        const double high=std::clamp(imperial/total,0.,fraction);
        const double low=std::clamp(post/total,0.,fraction-high);
        const double extra=low*japan_roads::extra_trade(1)+high*japan_roads::extra_trade(2);
        rate=std::min(.50,paving+extra);
        result["road_sea_length"]=sea;
        result.update({{"road_post_fraction",low},{"road_imperial_fraction",high},
            {"road_paving_bonus_percent",paving*100.},{"road_upgrade_bonus_percent",extra*100.}});
    }
    result.update({{"road_available",true},{"road_total_length",total},{"road_paved_length",paved},
        {"road_paved_fraction",fraction},{"road_bonus_rate",rate},{"road_bonus_percent",rate*100.},
        {"road_reason",fraction>0?"paved_share":"no_paved_sections"}});
    return result;
}
} // namespace wc
