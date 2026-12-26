#pragma once
#include "intelligence.hpp"
#include "diplomatic_knowledge.hpp"
namespace wc::map_trade {
using systems::json;using systems::obj;using systems::text;using systems::num;
// Persistent chart knowledge, never developer reveal or current allied unit sight.
inline std::set<std::string> charts(const json& w,const std::string& tag){
    const auto& chart=obj(obj(obj(w,"intelligence"),"observers"),tag);
    auto known=intelligence_detail::strings(intelligence_detail::array(chart,"known"));
    if(chart.value("initialized",false))return known;
    const auto& c=obj(obj(w,"countries"),tag);const auto& ps=obj(w,"provinces");
    const auto home=text(obj(ps,text(c,"capital")),"region");
    const auto group=text(obj(w,"starting_chart_groups"),tag);
    const auto& shared=obj(w,"starting_shared_charts");
    if(shared.contains(group)&&shared.at(group).is_array())for(const auto& id:shared.at(group))if(id.is_string())known.insert(id.get<std::string>());
    const auto& initial=obj(w,"initial_visibility");
    for(const auto& [id,p]:ps.items()){
        const auto region=text(p,"region");bool visible=region==home;
        if(initial.contains(home)&&initial.at(home).is_array())for(const auto& value:initial.at(home))if(value.is_string()&&value==region)visible=true;
        if(text(p,"owner")==tag||visible)known.insert(id);
    }
    return known;
}
inline json options(const json& w,const std::string& buyer,const std::string& seller){
    json result={{"ok",true},{"regions",json::array()}};
    const auto& countries=obj(w,"countries");
    if(buyer==seller||!countries.contains(buyer)||!countries.contains(seller)||seller=="Neutral"||!diplomatic_knows(w,buyer,seller)){result["ok"]=false;result["message"]="Choose a discovered foreign nation.";return result;}
    const auto source=charts(w,seller),target=charts(w,buyer);
    struct Region {int total=0,charted=0,new_count=0;double development=0;bool domestic=false;};
    std::map<std::string,Region> regions;
    for(const auto& [id,p]:obj(w,"provinces").items()){
        const auto region=text(p,"region");if(region.empty())continue;
        auto& r=regions[region];++r.total;if(source.count(id))++r.charted;
        if(!target.count(id)){++r.new_count;for(const auto& value:obj(p,"development"))if(value.is_number())r.development+=value.get<double>();}
        r.domestic=r.domestic||text(p,"owner")==seller;
    }
    const double opinion=military_detail::opinion(w,seller,buyer);
    const bool allied=intelligence_detail::allied(w,buyer,seller);
    for(const auto& [name,r]:regions){
        if(!r.new_count||r.charted!=r.total)continue;
        const double price=state_finance::price(w,buyer,250.+r.new_count*8.+r.development*3.);
        const double score=opinion*.5+(allied?30.:0.)+std::min(35.,price/20.)-(r.domestic?35.:0.);
        std::string reason;
        if(military_detail::war(w,buyer,seller))reason="Maps cannot be purchased from a wartime enemy.";
        else if(opinion<50.)reason="Seller requires at least +50 opinion of the buyer.";
        else if(score<65.)reason="Seller refuses to surrender strategic charts: improve trust or establish an alliance.";
        else if(num(countries.at(buyer),"treasury")<price)reason="Insufficient treasury for these charts.";
        result["regions"].push_back({{"region",name},{"gold",price},{"new_locations",r.new_count},{"opinion",opinion},{"acceptance",score},{"reason",reason}});
    }
    return result;
}
inline json purchase(json& w,const std::string& buyer,const std::string& seller,const std::string& region){
    const auto quote=options(w,buyer,seller);if(!quote.value("ok",false))return quote;
    for(const auto& offer:quote.at("regions"))if(text(offer,"region")==region){
        if(!text(offer,"reason").empty())return systems::result(false,text(offer,"reason"));
        auto known=charts(w,buyer);const auto source=charts(w,seller);
        auto& chart=w["intelligence"]["observers"][buyer];if(!chart.is_object())chart=json::object();
        const auto& from=obj(obj(obj(w,"intelligence"),"observers"),seller);
        for(const auto& [id,p]:w.at("provinces").items())if(text(p,"region")==region&&source.count(id)){
            known.insert(id);for(const auto field:{"seen_owners","seen_controllers"})if(obj(from,field).contains(id))chart[field][id]=from[field][id];
        }
        chart["known"]=intelligence_detail::values(known);chart["revision"]=int(num(chart,"revision"))+1;
        const double price=num(offer,"gold");auto& a=w["countries"][buyer];auto& b=w["countries"][seller];
        a["treasury"]=state_finance::money(num(a,"treasury")-price);b["treasury"]=state_finance::money(num(b,"treasury")+price);
        intelligence_update(w,buyer);
        return systems::result(true,"Purchased maps of "+region+". Permanent chart knowledge gained; no live sight or army intelligence shared.");
    }
    return systems::result(false,"No fully charted region with new knowledge is available. Reopen Purchase Maps.");
}
// Called at most once per nation's staggered monthly domestic review.
inline json ai_purchase(json& w,const std::string& buyer,const std::set<std::string>& neighbours){
    const auto& c=obj(obj(w,"countries"),buyer);
    if(num(c,"treasury")<=600)return systems::result(false,"Keep a treasury reserve before buying charts.");
    for(const auto& seller:neighbours){
        if(seller==text(w,"player_tag")||!intelligence_detail::allied(w,buyer,seller))continue;
        const auto quotes=options(w,buyer,seller);
        for(const auto& offer:quotes.value("regions",json::array()))if(text(offer,"reason").empty()&&num(c,"treasury")-num(offer,"gold")>=300)
            return purchase(w,buyer,seller,text(offer,"region"));
    }
    return systems::result(false,"No trusted, affordable AI charts available.");
}
} // namespace wc::map_trade
