#pragma once
#include <nlohmann/json.hpp>
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <string>

// Basin-scale hazards share the campaign calendar. Purely visual cloud
// settings must never change storm tracks, damage or random draws.
namespace wc::frontier_storms {
using nlohmann::json;
using std::string;

inline bool enabled(const json& w){
    const auto packs=w.find("region_modules");
    if(packs==w.end())return false;
    for(const auto& item:*packs)if(item.at("id")=="frontier")return true;
    return false;
}
inline void report(json& w,const string& line){
    auto& log=w["log"];
    log.push_back(line);
    if(log.size()>150)log.erase(log.begin());
}

struct Track {const char* sea; double x,y,dx,dy,curve;};
inline constexpr Track routes[]={
    {"Luzon", -1290,4470, -1490,-530,300},
    {"the Visayas", -855,5240, -1360,-560,215},
    {"the Taiwan Strait",-1360,3290,-1250,-680,270},
    {"the Red River delta",-3770,3790,-1220,-410,220},
    {"the Cham coast",-3240,4690,-1010,-440,170},
    {"the Ryukyu Islands",-160,2880,-890,-1280,260},
    {"the East China Sea",-1550,2320,-1400,-970,350},
    {"Kyushu",390,1910,-540,-1500,330},
    {"the Korea Strait",120,1580,-290,-1830,365},
    {"the Kii coast",1240,1770,260,-1420,390}
};
struct Position {double x,y;};
inline Position at(const json& s,double f){
    const auto& route=routes[std::min(s.at("lane").get<unsigned>(),unsigned(std::size(routes)-1))];
    const double t=f-.72;
    return {s.at("x").get<double>()+route.dx*t+route.curve*t*t*1.6,
            s.at("y").get<double>()+route.dy*t-route.curve*t*(1.+t)*.62};
}
inline void spawn(json& w,int lane,int days,double reach,double dx,double dy){
    const auto& route=routes[lane];
    auto& s=w["cyclone"];
    s={{"start",w.at("day")},{"days",days},{"lane",lane},{"radius",reach},
       {"x",route.x+dx},{"y",route.y+dy},{"coast",route.sea},{"places",json::array()},
       {"affected",0},{"owned",0}};
    // Scan the chart once per new storm. Keep only a sparse swept corridor
    // for the next two weeks. Each day's checks use settlement centres.
    const auto a=at(s,0),b=at(s,1);
    const double west=std::min(a.x,b.x)-reach-115,east=std::max(a.x,b.x)+reach+115;
    const double north=std::min(a.y,b.y)-reach-115,south=std::max(a.y,b.y)+reach+115;
    auto& places=s.at("places");
    for(const auto& [id,p]:w.at("provinces").items()){
        if(!p.value("habitable",false)||p.value("water",false))continue;
        const double y=p.at("y");
        if(y<north || y>south)continue;
        const double x=p.at("x");
        if(x<west || x>east)continue;
        places.push_back({id,x,y});
    }
    report(w,string("Typhoon watch · A tropical cyclone is moving toward ")+route.sea+".");
}
inline void daily(json& w){
    const int day=w.at("day");
    if(auto r=w.find("storm_recovery");r!=w.end()){
        for(auto it=r->begin();it!=r->end();){
            if(it.value()>day){++it;continue;}
            if(auto p=w["provinces"].find(it.key());p!=w["provinces"].end())p->erase("storm_damage");
            it=r->erase(it);
        }
        if(r->empty())w.erase(r);
    }
    if(!w.contains("cyclone")){
        const auto& date=w.at("date");
        const int month=date.at("month");
        if(month<5 || month>11 || !enabled(w))return;
        // A separate stream keyed by seed and calendar month leaves the
        // diplomacy, battle and event draws untouched, even after reloading.
        std::uint32_t key=w.value("person_seed",235u)^0x4fa23817u^
            (date.at("year").get<unsigned>()*12u+month)*0x9e3779b9u;
        auto draw=[&](){key^=key<<13;key^=key>>17;key^=key<<5;return key;};
        if(draw()%24+1!=date.at("day").get<unsigned>())return;
        const int chance=month>=7 && month<=10?29:12;
        if(int(draw()%100)>=chance)return;
        const int lane=int(draw()%std::size(routes));
        const int length=12+int(draw()%6);
        const double radius=128.+draw()%94;
        const double dx=int(draw()%157)-78;
        const double dy=int(draw()%205)-102;
        spawn(w,lane,length,radius,dx,dy);
    }
    auto& s=w.at("cyclone");
    const int age=day-s.at("start").get<int>();
    const int duration=std::max(1,s.at("days").get<int>());
    if(age>=duration){
        report(w,"Typhoon dispersed · "+std::to_string(s.at("affected").get<int>())+
               " districts hit. Local repairs continue.");
        w.erase("cyclone");
        return;
    }
    const double f=double(age)/duration;
    const auto centre=at(s,f);
    const double strength=std::clamp(std::min(.55+f*1.3,1.08-std::max(0.,f-.72)*2.6),.25,1.);
    const double radius=strength*s.at("radius").get<double>();
    int total=s.at("affected"),own=s.at("owned");
    for(const auto& target:s.at("places")){
        const double dist=std::hypot(target.at(1).get<double>()-centre.x,target.at(2).get<double>()-centre.y);
        if(dist>radius)continue;
        const auto& id=target.at(0).get_ref<const string&>();
        auto& p=w.at("provinces").at(id);
        const int loss=int(std::round(10.+26.*strength*(1.-dist/radius)));
        if(loss<=p.value("storm_damage",0))continue;
        if(!p.contains("storm_damage")){
            ++total;
            if(p.at("owner")==w.at("player_tag") && ++own==1)
                report(w,"Typhoon landfall · "+p.at("name").get<string>()+
                       " reports flooding. Production and supply are reduced during repairs.");
        }
        p["storm_damage"]=loss;
        w["storm_recovery"][id]=day+28+loss;
    }
    s["affected"]=total;s["owned"]=own;
    s["view"]={{"x",centre.x},{"y",centre.y},{"radius",radius},{"strength",strength},
               {"days",duration-age},{"coast",s.at("coast")},{"affected",total},{"owned",own}};
}
inline void snapshot(const json& w,json& frame){
    const auto it=w.find("cyclone");
    if(it!=w.end() && it->contains("view"))frame["cyclone"]=it->at("view");
    if(auto r=w.find("storm_recovery");r!=w.end()){
        int count=0,last=0;
        string site;
        for(auto& [id,due]:r->items())if(w.at("provinces").at(id).at("owner")==w.at("player_tag")){
            ++count;
            if(due>last){last=due;site=id;}
        }
        if(count)frame["storm_repairs"]={{"count",count},{"site",site},{"days",last-w.at("day").get<int>()}};
    }
}
}
