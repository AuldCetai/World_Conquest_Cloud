#pragma once
#include <nlohmann/json.hpp>
#include <algorithm>
namespace wc::japan_roads {
using json=nlohmann::json;
inline int level(const json& p){
    const auto it=p.find("road_upgrade");
    return it!=p.end() && it->is_number() ? std::clamp(it->get<int>(),0,2) : 0;
}
inline bool paved(const json& p){
    if(level(p)>0)return true;
    const auto it=p.find("development");
    return it!=p.end() && it->is_object() &&
        it->value("Agriculture",0.)+it->value("Commerce",0.)+it->value("Infrastructure",0.)>=6.;
}
inline double upkeep(int tier){return tier==2?1.8:tier==1?.6:0.;}
inline double extra_trade(int tier){return tier==2?.45:tier==1?.20:0.;}
inline double cost(int tier){return tier==2?450.:tier==1?180.:0.;}
inline int speed(int tier,bool stone){return tier==2?75:tier==1?35:stone?10:0;}
inline int capacity(int tier,bool stone){return tier==2?190:tier==1?145:stone?115:100;}
inline double delivery(const json& p){return capacity(level(p),paved(p))*.01;}
} // namespace wc::japan_roads
