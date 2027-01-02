#pragma once
#include "japan_roads.hpp"
namespace wc::japan_roads {
inline bool connected(const json& w,const json& p){
    if(!settled(p))return false;
    const auto& ps=military_detail::object(w,"provinces");
    for(const auto& id:military_detail::travel_neighbors(p))
        if(id.is_string() && ps.contains(id.get_ref<const std::string&>()) &&
           !military_detail::object(p,"ferry_neighbors").contains(id.get_ref<const std::string&>()) &&
           settled(ps.at(id.get_ref<const std::string&>())))return true;
    return false;
}
inline json quote(const json& w,const std::string& tag,const std::string& id){
    using namespace military_detail;
    const auto& p=object(object(w,"provinces"),id);
    const auto& country=object(object(w,"countries"),tag);
    if(str(w,"id")!="japan_1400" || p.empty() || !land(p) || country.empty())
        return result(false,"Select a road in Japan.");
    const int current=level(p),next=std::min(2,current+1);
    const bool stone=state_finance::development(p)>=6;
    json options=json::array();
    for(int n=0;n<3;++n){
        const bool improved=n>0||stone;
        options.push_back({{"name",n==2?"Imperial Highway":n==1?"Post Road":stone?"Stone Road":"Dirt Road"},
            {"level",n},{"cost",state_finance::price(w,tag,cost(n))},{"upkeep",upkeep(n)},
            {"speed_percent",speed(n,stone)},{"supply_percent",capacity(n,stone)},
            {"trade_percent",improved?5+static_cast<int>(std::lround(100.*extra_trade(n))):0}});
    }
    const double price=current==2?0.:state_finance::price(w,tag,cost(next));
    std::string reason;
    if(str(p,"owner")!=tag)reason="You do not own this province.";
    else if(controller(p)!=tag)reason="Restore control before upgrading the roads.";
    else if(!connected(w,p))reason="A road requires inhabited, governed land on both sides of a land connection.";
    else if(current==2)reason="These roads are already at the highest level.";
    else if(real(country,"treasury")<price)reason="Insufficient gold for this upgrade.";
    return {{"ok",true},{"province",id},{"level",current},{"next_level",next},{"can_upgrade",reason.empty()},
        {"reason",reason},{"cost",price},{"upkeep",upkeep(current)},{"extra_upkeep",state_finance::money(upkeep(next)-upkeep(current))},
        {"tiers",std::move(options)}};
}
inline json purchase(json& w,const std::string& tag,const std::string& id,int requested){
    const auto q=quote(w,tag,id);
    if(!q.at("ok").get<bool>())return q;
    if(!q.at("can_upgrade").get<bool>())return military_detail::result(false,q.at("reason"));
    if(requested!=q.at("next_level"))return military_detail::result(false,"Road level changed. Reopen this road to review the next upgrade.");
    auto& country=w["countries"][tag];
    const double paid=q["cost"].get<double>(),before=military_detail::real(country,"treasury");
    if(paid<=0.||before<paid)return military_detail::result(false,"Invalid or unaffordable road quote.");
    country["treasury"]=state_finance::money(before-paid);
    auto& p=w["provinces"][id];
    p["road_upgrade"]=requested;
    return {{"ok",true},{"level",requested},{"cost",paid},{"treasury_before",before},{"treasury_after",country["treasury"]},
        {"message",military_detail::str(p,"name",id)+" upgraded to "+q["tiers"][requested]["name"].get<std::string>()+"."}};
}
inline void plan(json& w,const std::string& tag,const std::vector<std::string>& owned){
    using namespace military_detail;
    const auto& nation=w["countries"][tag];
    if(day(w)<60 || real(nation,"treasury")<600. || real(object(nation,"last_economy_report"),"net")<5.)return;
    std::string best;
    int score=0,request=0;
    for(const auto& id:owned){
        const auto& p=w["provinces"].at(id);
        const int next=level(p)+1;
        if(next>2 || controller(p)!=tag || !land(p) || real(nation,"treasury")<state_finance::price(w,tag,cost(next))*3.)continue;
        const int value=state_finance::development(p)+static_cast<int>(travel_neighbors(p).size())+
            (id==str(nation,"capital")?8:0)+(next==1?4:0);
        if(value>score && connected(w,p)){best=id;score=value;request=next;}
    }
    if(!best.empty())purchase(w,tag,best,request);
}
} // namespace wc::japan_roads
