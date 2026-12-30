#pragma once
#include "military.hpp"
#include <algorithm>
#include <map>
#include <vector>

namespace wc::frontier_goods {
using systems::json; using systems::obj; using systems::num; using systems::text;
inline bool land(const json& p) { return p.value("habitable",false) && !p.value("water",false) && !p.value("impassable",false); }
// Eight nearest settled producers. Precious metals are a separate, fixed pool.
inline json chances(const json& w,const json& target) {
    struct Nearby { double distance; std::string id,good; };
    std::vector<Nearby> nearby;
    for(const auto& [id,p]:obj(w,"provinces").items()) {
        const auto good=text(p,"resource");
        if(!land(p)||text(p,"owner")=="Neutral"||good.empty()||good=="unknown"||good=="none"||good=="gold"||good=="silver")continue;
        nearby.push_back({std::hypot(num(p,"x")-num(target,"x"),num(p,"y")-num(target,"y")),id,good});
    }
    std::sort(nearby.begin(),nearby.end(),[](const auto& a,const auto& b){return a.distance==b.distance?a.id<b.id:a.distance<b.distance;});
    std::map<std::string,double> weights;
    for(std::size_t i=0;i<std::min<std::size_t>(8,nearby.size());++i)weights[nearby[i].good]+=1./(1.+nearby[i].distance);
    if(weights.empty())weights={{"food",1.},{"wood",1.},{"livestock",1.}};
    double total=0.;for(const auto& [good,weight]:weights)total+=weight;
    json out=json::object();for(const auto& [good,weight]:weights)out[good]=98.75*weight/total;
    out["gold"]=.625;out["silver"]=.625;return out;
}
inline void initialize(json& w) {
    if(w.contains("frontier_goods_version")&&w["frontier_goods_version"]!=1)throw std::invalid_argument("Unsupported frontier goods model.");
    if(!w.contains("province_resource_overrides"))w["province_resource_overrides"]=json::object();
    for(auto& [id,p]:w["provinces"].items())if(land(p)&&text(p,"owner")=="Neutral") {
        p["resource"]="unknown";p["saltpeter_value"]=0.;p.erase("resource_before_saltpeter");
        w["province_resource_overrides"][id]="unknown";
        if(w.contains("weapon_resource_overrides"))w["weapon_resource_overrides"].erase(id);
    }
    w["frontier_goods_version"]=1;
}
inline void discover(json& w,const std::string& id) {
    auto& p=w["provinces"][id];if(text(p,"resource")!="unknown")return;
    const auto odds=chances(w,p);double roll=military_detail::random_unit(w)*100.;std::string selected="food";
    for(const auto& [good,chance]:odds.items()){selected=good;roll-=chance.get<double>();if(roll<0.)break;}
    p["resource"]=selected;p["saltpeter_value"]=selected=="saltpeter"?1.5:0.;
    w["province_resource_overrides"][id]=selected;
}
} // namespace wc::frontier_goods
