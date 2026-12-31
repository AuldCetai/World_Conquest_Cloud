// Included from economy.hpp, in namespace wc, after economy_detail.
// A market is a catchment. Its actual port can lie several provinces away.
namespace historic_trade {
using namespace economy_detail;
struct Link { const char *a,*b,*from,*to,*title; int south; };
inline constexpr Link links[] = {
#include "historic_passages.inc.hpp"
};
inline bool enabled(const json& w){
    return w.contains("region_modules") && str(w,"id","")=="japan_1400";
}
inline bool port(const json& p) {
    return japan_roads::settled(p) && controlled(p) && num(object(p,"buildings"),"Harbor")>0.;
}
inline std::string key(const std::string& a,const std::string& b){return a<b?a+"|"+b:b+"|"+a;}
inline int wind(const json& w){
    const int month=integer(object(w,"date"),"month");
    return month>=5 && month<=9?-1:month>=11 || (month>=1 && month<=3)?1:0;
}
inline void connect(const json& w,json& route){
    if(!enabled(w) || route.contains("historic_name"))return;
    const auto source=str(route,"source",""),target=str(route,"target","");
    const bool reverse=target<source;
    const auto& ps=object(w,"provinces");
    for(const auto& lane:links){
        if((reverse?target:source)!=lane.a || (reverse?source:target)!=lane.b)continue;
        const bool sea=*lane.from;
        route["historic_name"]=lane.title;
        route["historic_sea"]=sea;
        if(flag(route,"blocked")){route["historic_status"]="Market closed by war or occupation";return;}
        double savings=.30;
        if(sea){
            const auto& p=object(ps,lane.from);const auto& q=object(ps,lane.to);
            // Several coastal pairs can serve one market. Keep looking if
            // one harbour is lost. No transshipment bonus is stacked.
            if(!port(p)||!port(q)||at_war(w,owner(p),owner(q))){
                route["historic_status"]="No open port pair. Ordinary exchange only";
                continue;
            }
            const int season=wind(w)*(reverse?-lane.south:lane.south);
            route["historic_status"]=season>0?"Following monsoon":season<0?"Against the monsoon":"Coastal passage";
            route["historic_ports"]=str(reverse?q:p,"name","")+" / "+str(reverse?p:q,"name","");
            savings=.54+.16*season;
        }else{
            if(!flag(route,"road_available")){route["historic_status"]="Interrupted land corridor";return;}
            route["historic_status"]="Maintained stages";
            if(source=="beiping" || target=="beiping"){
                if((source=="nanjing"||target=="nanjing") && integer(object(w,"date"),"year")>=1415){
                    route["historic_status"]="Grand Canal relay";savings=.48;
                }
            }
        }
        // Real freight and risk are discounted before offers are ranked.
        // No new goods, free merchants, or guaranteed positive margin.
        route["historic_freight_pct"]=100.*savings;
        route["historic_risk_pct"]=100.*savings*.75;
        route["transport_cost"]=num(route,"transport_cost")*(1.-savings);
        route["risk"]=num(route,"risk")*(1.-savings*.75);
        return;
    }
}
inline void record_lanes(json& world,const json& market){
    if(!enabled(world))return;
    auto lanes=json::object();
    for(const auto& r:object(object(market,"forecast"),"routes")){
        if(!flag(r,"historic_sea") || num(r,"historic_freight_pct")<=0.)continue;
        auto pair=key(str(r,"source",""),str(r,"target",""));
        lanes[pair]=std::max(integer(lanes,pair),flag(r,"historic_trading")?2:1);
    }
    // Distinct port pairs can serve the same market. Never animate a
    // blockaded berth just because its partner found another landing.
    auto closed=json::object();
    const auto& ps=object(world,"provinces");
    for(const auto& l:links)if(*l.from && lanes.contains(key(l.a,l.b))){
        const auto& p=object(ps,l.from);const auto& q=object(ps,l.to);
        if(!port(p)||!port(q)||at_war(world,owner(p),owner(q)))closed[key(l.from,l.to)]=true;
    }
    world["economy"]["historic_closed"]=std::move(closed);
    world["economy"]["historic_lanes"]=std::move(lanes);
}
template<class F> inline json visible_lanes(const json& world,F in_view){
    const auto& lanes=object(object(world,"economy"),"historic_lanes");
    auto out=json::object();
    if(lanes.empty())return out;
    for(const auto& link:links)if(*link.from && in_view(link.from)&&in_view(link.to)){
        auto pair=key(link.a,link.b);
        if(!lanes.contains(pair))continue;
        const auto leg=key(link.from,link.to);
        if(object(object(world,"economy"),"historic_closed").contains(leg))out["!"+leg]=0;
        else out[pair]=lanes.at(pair);
    }
    return out;
}
}
