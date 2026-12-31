#pragma once
#include <nlohmann/json.hpp>
#include <algorithm>
#include <cmath>
#include <string>
namespace wc::japan_roads {
using json=nlohmann::json;
// Economy-only reduced records store a prefiltered road level. A real map
// province needs both an administration and residents to maintain a road.
inline bool settled(const json& p){
    if(!p.contains("owner"))return !p.contains("habitable"); // reduced ledger
    const auto& tag=p.at("owner");
    return tag.is_string() && tag!="" && tag!="Neutral" && !p.value("water",false) &&
        p.value("habitable",true) && !p.value("impassable",false) &&
        ((!p.contains("urban") && !p.contains("rural") && !p.contains("habitable")) ||
         p.value("urban",0.)+p.value("rural",0.)>0.);
}
inline int level(const json& p){
    const auto it=p.find("road_upgrade");
    return it!=p.end() && it->is_number() && settled(p) ? std::clamp(it->get<int>(),0,2) : 0;
}
inline bool paved(const json& p){
    if(level(p)>0)return true;
    const auto it=p.find("development");
    return it!=p.end() && it->is_object() && settled(p) &&
        it->value("Agriculture",0.)+it->value("Commerce",0.)+it->value("Infrastructure",0.)>=6.;
}
inline double upkeep(int tier){return tier==2?1.8:tier==1?.6:0.;}
inline double extra_trade(int tier){return tier==2?.45:tier==1?.20:0.;}
inline double cost(int tier){return tier==2?450.:tier==1?180.:0.;}
inline int speed(int tier,bool stone){return tier==2?75:tier==1?35:stone?10:0;}
inline int capacity(int tier,bool stone){return tier==2?190:tier==1?145:stone?115:100;}
inline double delivery(const json& p){return capacity(level(p),paved(p))*.01;}

// Only explicitly surveyed ferry links use this multiplier. The other
// neighbors of an island province still use ordinary road grades.
inline double ferry_cost(const json& source,const std::string& target_id,const json& target){
    const auto links=source.find("ferry_neighbors");
    if(links==source.end() || !links->is_object())return 0.;
    const auto leg=links->find(target_id);
    if(leg==links->end() || !leg->is_number())return 0.;
    const double length=leg->get<double>();
    if(!std::isfinite(length) || length<=0.)return 0.;
    auto harbor=[](const json& province){
        const auto buildings=province.find("buildings");
        if(buildings==province.end() || !buildings->is_object())return 0.;
        const auto dock=buildings->find("Harbor");
        return dock!=buildings->end() && dock->is_number()?std::clamp(dock->get<double>(),0.,10.):0.;
    };
    // Boats are always available. Loading and sailing add 18-50% to
    // unpaved transit time, reduced by up to 6 percentage points per port.
    return 1.18+.32*std::min(1.,length/300.)-.006*(harbor(source)+harbor(target));
}
inline double movement_speed(const json& source,const std::string& target_id,const json& target){
    const double ferry=ferry_cost(source,target_id,target);
    if(ferry>0.)return 1./ferry;
    if(!settled(source)||!settled(target))return 1.;
    return 1.+(speed(level(source),paved(source))+speed(level(target),paved(target)))*.005;
}
} // namespace wc::japan_roads
