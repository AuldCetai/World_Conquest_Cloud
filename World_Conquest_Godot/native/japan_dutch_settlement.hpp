#pragma once
#include <nlohmann/json.hpp>
#include <stdexcept>
#include <array>
#include <cmath>
#include <string>

// The new urban population is a one-off addition to the census. The town stores
// its charter, never a second population pool that could diverge from it.
namespace wc::dutch {
using nlohmann::json;
inline constexpr int wait_months=12;
inline constexpr int base_residents=600, base_merchants=60;
struct Offer {
    int month,cost,merchants;
    const char *title,*story,*free_label,*paid_label;
};
inline constexpr std::array<Offer,3> offers{{
    {3,300,20,"The Price of Passage",
     "The captain offers a group fare for merchants and their families. Apparently the sign promised free land but said nothing about the voyage.",
     "Let the travelers pay","Charter a second ship"},
    {6,500,30,"A Warehouse for Cheese",
     "A guild of cheesemongers requests a cool warehouse. Their spokesman has brought a wheel of cheese as large as the negotiating table.",
     "Offer them a shady spot","Build the guild warehouse"},
    {9,800,50,"The Tulip Clause",
     "The last delegation will bring its trading houses if we accept a flower bulb as collateral. The treasurer has requested a very long walk.",
     "Admire the flower","Guarantee their loans"}
}};
inline int extra_merchants(const json& p) {
    auto it=p.find("dutch_settlement");
    if(it==p.end() || !it->is_object())return 0;
    const int signed_deals=it->value("deals",0);
    int result=0;
    for(int i=0;i<int(offers.size());++i)if(signed_deals&(1<<i))result+=offers[i].merchants;
    return result;
}
inline int merchants(const json& p) {return base_merchants+extra_merchants(p);}
inline int settlers(const json& p) {return base_residents+6*extra_merchants(p);}
inline int bonus(const json& p) {return extra_merchants(p)/10;}
inline int tier(const json& p) {const int n=extra_merchants(p);return n>=60?3:n?2:1;}

inline bool founded(const json& p) {
    auto it=p.find("dutch_settlement");
    return it!=p.end() && it->is_object() && it->value("founded",false);
}

inline void validate(const json& p,int levels) {
    auto it=p.find("dutch_settlement");
    if(it==p.end())return;
    if(levels!=1 || !it->is_object() || !it->contains("months") || !it->at("months").is_number_integer() ||
       it->at("months")<0 || it->at("months")>wait_months || !it->contains("founded") ||
       !it->at("founded").is_boolean() || founded(p)!=(it->at("months")==wait_months) ||
       (it->contains("built_day") && (!it->at("built_day").is_number_integer() || it->at("built_day")<1)))
        throw std::invalid_argument("Invalid Dutch settlement or island charter");
    if(it->contains("deals") && (!it->at("deals").is_number_integer() || it->at("deals")<0 || it->at("deals")>=8))
        throw std::invalid_argument("Invalid Dutch settlement contracts");
    for(int n=0;n<int(offers.size());++n)
        if((it->value("deals",0)&(1<<n)) && it->at("months")<offers[n].month)
            throw std::invalid_argument("Early Dutch settlement contract");
}

// Called once per census after local migration. Occupied months don't
// count. In particular a project finished on the 1st can't tick instantly.
inline bool arrive(json& w,const std::string& id,json& p,int day,bool occupied) {
    if(occupied || founded(p))return false;
    auto& town=p["dutch_settlement"];
    if(town.is_null())town={{"months",0},{"founded",false}};
    if(day==town.value("built_day",-1))return false;
    const int elapsed=town.value("months",0)+1;
    town["months"]=elapsed;
    for(int i=0;i<int(offers.size());++i){
        const auto& offer=offers[i];
        if(elapsed!=offer.month)continue;
        const auto tag=p.at("owner").get<std::string>();
        if(tag==w.value("player_tag","")){
            // Only store the site and offer number. Resolve terms and current
            // funds from native rules, also after loading or postponement.
            w["events"]["pending"].push_back({{"type","dutch_offer"},{"province",id},{"offer",i}});
        }else{
            auto& country=w.at("countries").at(tag);
            const double gold=country.value("treasury",0.);
            if(gold>=offer.cost+800 && country.contains("last_economy_report") &&
               country.at("last_economy_report").value("net",0.)>=5.){
                country["treasury"]=std::round((gold-offer.cost)*100.)/100.;
                town["deals"]=town.value("deals",0)|(1<<i);
            }
        }
    }
    if(elapsed<wait_months)return false;
    town["founded"]=true;
    return true;
}
// Event cards are rebuilt from the live treasury. Another choice in the
// same month may have changed affordability since the offer was queued.
inline const json* current_site(const json& w,const json& item) {
    if(w.value("id","")!="japan_1400")return nullptr;
    const int i=item.value("offer",-1);
    if(i<0 || i>=int(offers.size()))return nullptr;
    const auto& ps=w.at("provinces");
    auto it=ps.find(item.value("province",""));
    if(it==ps.end() || !it->contains("dutch_settlement"))return nullptr;
    const auto& town=it->at("dutch_settlement");
    const auto player=w.value("player_tag","");
    if(it->value("owner","")!=player || it->value("controller",player)!=player ||
       it->at("buildings").value("Artificial Island",0)!=1 || town.value("months",0)!=offers[i].month ||
       (town.value("deals",0)&(1<<i)))return nullptr;
    return &*it;
}
inline json preview(const json& w,const json& item) {
    using std::to_string;
    const auto* p=current_site(w,item);
    if(!p)return {{"type","notice"},{"title","Offer withdrawn"},{"heading","Dutch traders"},
        {"description","Control of the island has changed. No gold was spent."}};
    const int i=item.at("offer");
    const auto& deal=offers[i];
    const auto gold=w.at("countries").at(w.at("player_tag").get<std::string>()).value("treasury",0.);
    const auto pledge=to_string(merchants(*p))+" merchants among "+to_string(settlers(*p))+" residents";
    json free={{"label",deal.free_label},{"enabled",true},{"effects",json::array({
        {{"text_en","No cost. Keep the current agreement."}},
        {{"text_en",pledge+"."}}})}};
    json paid={{"label",deal.paid_label},{"enabled",gold>=deal.cost},{"reason","Insufficient gold."},
        {"effects",json::array({
        {{"text_en","Pay "+to_string(deal.cost)+" gold now."},{"tone","negative"}},
        {{"text_en","+"+to_string(6*deal.merchants)+" residents, including "+to_string(deal.merchants)+" merchants."},{"tone","positive"}},
        {{"text_en","+"+to_string(deal.merchants/10)+" gold/month after arrival."},{"tone","positive"}}})}};
    return {{"type","jp_choice"},{"heading","Dutch traders"},{"category","economy"},{"offer_art",i},
        {"title",deal.title},{"place",p->value("name",item.at("province").get<std::string>())},
        {"description",std::string(deal.story)+"\n\nArrival in "+to_string(wait_months-deal.month)+" controlled months.\nTreasury  "+to_string(static_cast<long long>(std::floor(gold)))+" gold"},
        {"options",json::array({free,paid})}};
}
inline json answer(json& w,int choice) {
    using std::to_string;
    auto& queue=w.at("events").at("pending");
    const auto item=queue.front();
    const auto* p=current_site(w,item);
    if(!p){
        queue.erase(queue.begin());
        return {{"ok",true},{"message","Offer withdrawn."}};
    }
    if(choice<0 || choice>1)return {{"ok",false},{"message","Select a merchant agreement."}};
    const int i=item.at("offer");
    const auto& offer=offers[i];
    auto& country=w.at("countries").at(w.at("player_tag").get<std::string>());
    if(choice==1){
        const double gold=country.value("treasury",0.);
        if(gold<offer.cost)return {{"ok",false},{"message","Insufficient gold."}};
        auto& town=w.at("provinces").at(item.at("province").get<std::string>()).at("dutch_settlement");
        country["treasury"]=std::round((gold-offer.cost)*100.)/100.;
        town["deals"]=town.value("deals",0)|(1<<i);
    }
    queue.erase(queue.begin());
    return {{"ok",true},{"message",std::string(offer.title)+(choice==1?" funded. ":" declined. ")+
        to_string(merchants(*p))+" merchants pledged for "+p->value("name","the island")+"."}};
}
} // namespace wc::dutch
