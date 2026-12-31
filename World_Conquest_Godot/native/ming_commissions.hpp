#pragma once
#include <nlohmann/json.hpp>
#include <algorithm>
#include <cmath>
#include <string>

// Ming provinces kept separate fiscal, military and surveillance offices.
// The playable tags are regional interests under one sovereign. A title
// describes the predominant interest, not a hereditary provincial governor.
namespace wc::commissions {
using json=nlohmann::json;
inline const json& get(const json& parent,const std::string& field){
    static const json empty=json::object();
    const auto it=parent.find(field);
    return it!=parent.end() && it->is_object()?*it:empty;
}
struct Office {
    const char* title;
    double autonomy,dues,unrest,hiring;
};
inline Office office(const std::string& t){
    if(t=="JM02" || t=="JM05" || t=="JM11")return {"Frontier guard",3,6,0,-12};
    if(t=="JM10" || t=="JM12")return {"Native chieftaincies",12,4,-2,4};
    if(t=="JM01" || t=="JM03" || t=="JM04" || t=="JM08" || t=="JM09")
        return {"Princely household",9,8,0,-5};
    if(t=="JM13" || t=="JM15" || t=="JM16")return {"Coastal commission",4,12,0,0};
    return {"Civil administration",2,10,-1,0};
}
// Companies follow the opening household and frontier duties. Forts
// and actual barracks must provide their capacity, including the guard.
inline int companies(const std::string& tag){
    if(tag=="JMNG")return 16;
    if(tag=="JM01")return 13;
    if(tag=="JM03"||tag=="JM04"||tag=="JM02"||tag=="JM05")return 10;
    if(tag=="JM08"||tag=="JM09"||tag=="JM11")return 9;
    if(tag=="JM10"||tag=="JM12")return 6;
    return 7;
}
struct Charge {
    const char *id,*label;
    int dues,liberty,unrest,hiring;
};
inline constexpr Charge charges[]={
    {"relief","Civil • Open granaries",-4,-9,-3,0},
    {"muster","Military • Muster guards",-2,4,1,-15},
    {"audit","Surveillance • Audit registers",4,6,2,0}
};
inline const Charge* lookup(const std::string& id){
    for(const auto& order:charges)if(id==order.id)return &order;
    return nullptr;
}
inline bool internal(const json& w,const std::string& t){
    const auto& c=get(get(w,"countries"),t);
    if(c.value("region_pack","")!="ming" || c.value("eliminated",false))return false;
    const auto& m=get(w,"mandate_state");const auto& pact=get(get(get(w,"nation"),"subjects"),t);
    const auto ruler=m.value("holder","");
    return !ruler.empty() && ruler!=t && pact.value("overlord","")==ruler && pact.value("kind","")=="tributary";
}
inline bool crisis(const json& w,const std::string& t){
    const int year=get(w,"date").value("year",w.value("start_year",1400));
    return year>=1399 && year<=1402 && t=="JM01" && get(w,"mandate_state").value("holder","")=="JMNG";
}
struct District {
    Office base;
    int days=0;
    const Charge* charge=nullptr;
    bool disputed=false;
    double tension=0.;
    double dues()const{return std::max(0.,base.dues+(charge?charge->dues:0));}
    double unrest()const{return base.unrest+(charge?charge->unrest:0)+(disputed?3.:0.)+std::max(0.,tension/4.);}
    double hiring()const{return base.hiring+(charge?charge->hiring:0);}
};
inline District district(const json& w,const std::string& t){
    const auto& m=get(w,"mandate_state");
    const auto& appointment=get(get(m,"commissions"),t);
    const int term=get(get(get(w,"nation"),"subjects"),t).value("since_day",0);
    District d{office(t)};
    d.disputed=crisis(w,t);
    d.tension=(50.-std::clamp(m.value("value",50.),0.,100.))*.20;
    if(appointment.value("term",-1)==term && appointment.value("until",0)>w.value("day",0)){
        d.charge=lookup(appointment.value("order",""));
        if(d.charge)d.days=appointment.value("until",0)-w.value("day",0);
    }
    return d;
}
inline void liberty(const json& w,const std::string& t,json& parts){
    const auto d=district(w,t);
    parts.erase("Tributary autonomy");
    parts[d.base.title]=d.base.autonomy;
    parts["Mandate of Heaven"]=d.tension;
    const auto& realms=get(w,"countries");
    const auto& ps=get(w,"provinces");
    const auto& a=get(ps,get(realms,t).value("capital",""));
    const auto& b=get(ps,get(realms,get(w,"mandate_state").value("holder","")).value("capital",""));
    if(a.contains("x")&&b.contains("x"))parts["Distance to court"]=std::min(14.,
        std::hypot(a.value("x",0.)-b.value("x",0.),a.value("y",0.)-b.value("y",0.))/200.);

    if(get(w,"mandate_state").value("reforms",0)>=7)parts["Unified registers"]=-6.;
    const auto& call=get(get(get(w,"mandate_state"),"call_contributors"),t);
    if(call.value("until",0)>w.value("day",0) &&
       call.value("term",-1)==get(get(get(w,"nation"),"subjects"),t).value("since_day",0))
        parts["Extraordinary requisition"]=4.;
    if(d.disputed)parts["Jingnan succession struggle"]=32.;
    if(d.charge)parts[d.charge->label]=d.charge->liberty;
}
inline double levy(const json& w,const std::string& t,const json& contract,const json& rules){
    if(internal(w,t))return district(w,t).dues()*.01;
    return rules.value("vassal_income_share",.1)*(contract.value("kind","")=="tributary"?1.25:1.);
}
}
