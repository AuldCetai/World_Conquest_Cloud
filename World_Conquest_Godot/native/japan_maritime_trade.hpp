#pragma once
#include "world_systems.hpp"
#include <set>

// Only orders are saved. A forecast reads the shipyard and living officer
// again, so occupation, demolition or death immediately stops all benefits.
namespace wc::jp_maritime {
using systems::obj;
using systems::text;
using systems::num;
using systems::json;
using std::string;

inline constexpr int command_limit=3;
inline constexpr int trade_limit=18;
inline bool member(const json& o,const char* key,const string& id) {
    auto list=o.find(key);
    return list!=o.end() && list->is_array() && std::find(list->begin(),list->end(),id)!=list->end();
}
inline const json& officer(const json& w,const string& who){
    return obj(obj(obj(w,"people"),"records"),who);
}
inline bool admiral(const json& w,const string& tag,const string& who){
    const auto& p=officer(w,who);
    return !who.empty() && text(p,"country")==tag && p.value("alive",false) &&
        member(p,"roles","admiral") && member(obj(obj(w,"countries"),tag),"court_people",who);
}
inline string readiness(const json& w,const string& tag,const string& who){
    if(!admiral(w,tag,who))return "Choose a living admiral from your court.";
    const auto& c=obj(obj(w,"countries"),tag);
    if(member(c,"employed_advisors",who))return "This officer already serves on the council.";
    return "";
}
inline int harbor(const json& p){return int(std::clamp(num(obj(p,"buildings"),"Harbor"),0.,10.));}
inline string port_block(const json& p,const string& tag){
    if(!p.value("habitable",false) || p.value("water",false) || text(p,"owner")!=tag)return "Choose a port in your own territory.";
    if(text(p,"controller",tag)!=tag)return "Regain control of this province first.";
    if(!harbor(p))return "Complete a Harbor here before issuing orders.";
    return "";
}
inline bool mission_ok(const string& key){return key=="patrol" || key=="escort" || key=="fishing";}

struct Benefits {
    double dues=0.,upkeep=0.,unrest=0.;
    int trade=0;
};
inline Benefits benefits(const json& p,const json& person,const string& mission){
    const int level=harbor(p);
    auto skill=[&](const char* key){return int(std::clamp(num(obj(person,"skills"),key),0.,6.));};
    if(mission=="patrol"){
        const int mil=skill("military");
        return { .25+.08*level+.04*mil,.45,1.+.35*mil+.15*level,0 };
    }
    if(mission=="escort")return { .12+.04*level,.30,0.,std::min(12,3+skill("diplomatic")+level/2) };
    const int fisheries=int(std::clamp(num(obj(p,"buildings"),"Fishery"),0.,6.));
    return { .36+.14*level+.10*skill("administrative")+.16*fisheries,.18,0.,0 };
}

template<class Visit>
inline void each_command(const json& w,const json& config,const string& tag,Visit visit) {
    const auto& c=obj(obj(w,"countries"),tag);
    if(!campaign_features::enabled(w) || tag=="Neutral" || c.value("eliminated",false))return;
    std::set<string> used;
    for(const auto& [id,order]:obj(c,"jp_maritime").items()){
        if(used.size()>=command_limit)break;
        const auto who=text(order,"person"), mission=text(order,"mission");
        const auto& p=obj(obj(w,"provinces"),id);
        if(!obj(config,"_harbor_sites").contains(id) || !mission_ok(mission) || !port_block(p,tag).empty() ||
           !readiness(w,tag,who).empty() || !used.insert(who).second)continue;
        visit(id,who,mission,benefits(p,officer(w,who),mission));
    }
}
inline Benefits totals(const json& w,const json& config,const string& tag) {
    Benefits total;
    each_command(w,config,tag,[&](const string&,const string&,const string&,const Benefits& b){
        total.dues+=b.dues;
        total.upkeep+=b.upkeep;
        total.trade=std::min(trade_limit,total.trade+b.trade);
    });
    total.dues=state_finance::money(total.dues);
    total.upkeep=state_finance::money(total.upkeep);
    return total;
}
} // namespace wc::jp_maritime
