#pragma once
#include "province_ram.hpp"
#include <nlohmann/json.hpp>
#include <algorithm>
#include <cmath>
#include <limits>
#include <map>
#include <set>
#include <functional>
#include <stdexcept>
#include <string>
#include <string_view>
#include <vector>

// Shared by actions and AI; no UI dependency and no duplicate monthly service.
namespace wc::state_finance {
using json=nlohmann::json;
inline const json& obj(const json& j,std::string_view k){static const json empty=json::object();auto it=j.find(k);return it!=j.end()&&it->is_object()?*it:empty;}
inline double num(const json& j,std::string_view k,double d=0){auto it=j.find(k);return it!=j.end()&&it->is_number()?it->get<double>():d;}
inline std::string_view text_view(const json& j,std::string_view k,std::string_view fallback={}){
    const auto it=j.find(k);
    return it!=j.end()&&it->is_string()?std::string_view(it->get_ref<const std::string&>()):fallback;
}
inline std::string text(const json& j,std::string_view k,const std::string& d=""){return std::string(text_view(j,k,d));}
inline const json& rules(const json& w){return obj(obj(w,"world_systems_rules"),"governance");}
inline double setting(const json& w,const std::string& key,double fallback){return num(rules(w),key,fallback);}
inline double money(double v){return std::round(v*100.)/100.;}
inline int day(const json& w){return static_cast<int>(num(w,"day"));}
inline bool land(const json& p){return p.value("habitable",false)&&!p.value("water",false)&&!p.value("impassable",false);}
inline double development(const json& p){double v=0;for(const auto& n:obj(p,"development"))if(n.is_number())v+=n.get<double>();return v;}
inline double price(const json& w,const std::string& tag,double base){return money(base*(1.+std::clamp(num(obj(obj(w,"countries"),tag),"inflation"),0.,1000.)/100.));}
inline double power(const json& w,const std::string& tag,double base){const auto& c=obj(obj(w,"countries"),tag);return money(base*(1.+std::clamp(num(c,"corruption"),0.,100.)/100.+(num(c,"bankrupt_until",-1)>day(w)?.25:0.)));}
inline double interest(const json& c){double v=0;for(const auto& loan:obj(c,"loans"))v+=num(loan,"principal")*num(loan,"annual_rate",.15)/12.;return money(v);}
inline double interest_due(const json& w,const json& c){double v=0;for(const auto& l:obj(c,"loans"))v+=num(l,"principal")*num(l,"annual_rate",.15)*std::max(0.,static_cast<double>(day(w))-num(l,"last_interest_day",num(l,"start_day")))/365.;return money(v);}
inline double debt(const json& c){double v=0;for(const auto& loan:obj(c,"loans"))v+=num(loan,"principal");return money(v);}
inline void log(json& w,const std::string& tag,const std::string& message){if(tag!=text(w,"player_tag"))return;if(!w.contains("log"))w["log"]=json::array();w["log"].push_back(message);if(w["log"].size()>150)w["log"].erase(w["log"].begin());}
inline json result(bool ok,const std::string& message){return {{"ok",ok},{"message",message}};}

inline void initialize(json& w,bool new_campaign=false){
    auto& receipt=w["governance_finance"];
    if(receipt.is_null())receipt={{"version",1},{"last_month",-1},{"last_day",-1}};
    if(!receipt.is_object()||receipt.value("version",0)!=1)throw std::invalid_argument("Unsupported governance/finance model.");
    for(auto& c:w["countries"]){
        for(const auto key:{"corruption","inflation","credit"}){if(!c.contains(key))c[key]=0.;if(!c[key].is_number()||!std::isfinite(c[key].get<double>())||c[key].get<double>()<0||c[key].get<double>()>(std::string(key)=="inflation"?1000:100))throw std::invalid_argument("Invalid corruption/inflation/credit.");}
        for(const auto key:{"loans","timely_repayments"}){if(!c.contains(key))c[key]=json::object();if(!c[key].is_object())throw std::invalid_argument("Invalid debt ledger.");}
        if(!c.contains("next_loan"))c["next_loan"]=1;
        if(!c.contains("credit_year"))c["credit_year"]=num(obj(w,"date"),"year",1400);
        for(auto& loan:c["loans"]){if(!loan.is_object())throw std::invalid_argument("Invalid loan record.");for(const auto key:{"principal","annual_rate","due_day"})if(!loan.contains(key)||!loan[key].is_number()||!std::isfinite(loan[key].get<double>())||loan[key].get<double>()<0)throw std::invalid_argument("Invalid loan terms.");if(!loan.contains("last_interest_day"))loan["last_interest_day"]=static_cast<int>(num(loan,"start_day",day(w)));if(!loan["last_interest_day"].is_number_integer()||num(loan,"last_interest_day")>day(w))throw std::invalid_argument("Invalid last interest date.");if(num(loan,"principal")<=0||num(loan,"annual_rate")>1||!loan["due_day"].is_number_integer())throw std::invalid_argument("Invalid loan principal/rate/date.");}
        for(const auto group:{"estates","foreign_estates","dormant_foreign_estates"})for(auto& e:c[group]){
            if(!e.contains("loyalty_equilibrium_base"))e["loyalty_equilibrium_base"]=50.;
            if(new_campaign||!e.contains("loyalty"))e["loyalty"]=50.;
        }
    }
    for(auto& p:w["provinces"]){
        if(!p.contains("authority_owner")){p["authority_owner"]=text(p,"owner");p["authority_day"]=day(w);p["authority_recovering"]=false;}
        for(const auto key:{"authority","authority_target"})if(p.contains(key)&&(!p[key].is_number()||!std::isfinite(p[key].get<double>())||num(p,key)<0||num(p,key)>100))throw std::invalid_argument("Invalid saved Authority value.");
        if(!p["authority_day"].is_number_integer()||num(p,"authority_day")>day(w)||!p["authority_recovering"].is_boolean())throw std::invalid_argument("Invalid Authority recovery receipt.");
        if(!p.contains("base_authority"))p["base_authority"]=setting(w,"province_base_authority",100);
        if(!p.contains("authority_local_modifier"))p["authority_local_modifier"]=0.;
        if(!p.contains("authority_modifiers"))p["authority_modifiers"]=json::array();
        if(!p["base_authority"].is_number()||num(p,"base_authority")<0||num(p,"base_authority")>100||!p["authority_local_modifier"].is_number()||!p["authority_modifiers"].is_array())throw std::invalid_argument("Invalid province Authority.");
        for(const auto& m:p["authority_modifiers"])if(!m.is_object()||!m.contains("amount")||!m["amount"].is_number()||!m.contains("expires_day")||!m["expires_day"].is_number_integer())throw std::invalid_argument("Invalid local Authority modifier.");
    }
}

// O(provinces + provinces * own authority sources); called on structural changes
// or month ticks, not on camera/UI requests. No pathfinding or graph mutation.
inline void refresh_authority(json& w){
    auto& provinces = w.at("provinces");
    const auto& settings = rules(w);
    const int today = day(w);
    const double court_strength = num(settings,"courthouse_source_strength",85);
    const double base_capacity = num(settings,"administrative_base_capacity",50);
    const double development_capacity = num(settings,"administrative_capacity_per_development",.5);
    const double court_capacity = num(settings,"courthouse_capacity",5);
    const double distance_scale = num(settings,"distance_authority_scale",22);
    const double distance_exponent = num(settings,"distance_authority_exponent",4);
    const double corruption_penalty = num(settings,"corruption_authority_penalty",.5);
    const double diagonal=std::max(1.,std::hypot(num(w,"width",2000),num(w,"height",1200)));
    struct Source { double x, y, strength; };
    struct Location { json* province; double x, y; bool occupied; };
    struct CountryAuthority {
        std::vector<Source> sources;
        std::vector<Location> locations;
        double development = 0.;
        int courts = 0;
        double corruption = 0.;
        double religion = 0.;
    };
    std::map<std::string_view,CountryAuthority> countries;
    for (auto& entry : w.at("countries").items()) {
        auto& country = countries[entry.key()];
        const auto& state = entry.value();
        const auto capital = provinces.find(text_view(state,"capital"));
        if (capital != provinces.end() && text_view(*capital,"owner") == entry.key())
            country.sources.push_back({num(*capital,"x"),num(*capital,"y"),100.});
        country.corruption = -num(state,"corruption") * corruption_penalty;
        country.religion = (num(state,"effective_authority",100)-100.)*.15;
    }
    for (auto& province : provinces) {
        const auto owner = text_view(province,"owner");
        if (!land(province) || owner == "Neutral") {
            province["authority"] = 0.;
            continue;
        }
        auto& country = countries[owner];
        const double x = num(province,"x"), y = num(province,"y");
        const bool occupied = text_view(province,"controller",owner) != owner;
        const int courts = static_cast<int>(num(obj(province,"buildings"),"Courthouse"));
        country.locations.push_back({&province,x,y,occupied});
        country.development += development(province);
        country.courts += courts;
        if (courts > 0 && !occupied) country.sources.push_back({x,y,court_strength});
    }
    for (auto& entry : w.at("countries").items()) {
        const auto& country = countries.at(entry.key());
        auto& state = entry.value();
        state["governed_territories"] = country.locations.size();
        state["administrative_capacity"] = money(std::max(1.,base_capacity
            + country.development*development_capacity + country.courts*court_capacity
            + num(state,"administrative_capacity_modifier")));
        state["courthouse_count"] = country.courts;
    }
    for (const auto& [owner, country] : countries) for (const auto& location : country.locations) {
        auto& p = *location.province;
        double reach = 0.;
        for (const auto& source : country.sources) {
            const double d = std::hypot(location.x-source.x,location.y-source.y)/diagonal;
            reach = std::max(reach,source.strength-distance_scale*std::expm1(std::min(12.,d*distance_exponent)));
        }
        double temporary = 0.;
        if(auto list=p.find("authority_modifiers");list!=p.end()){
            for(const auto& modifier:*list)
                if(num(modifier,"expires_day")>today) temporary+=num(modifier,"amount");
        }
        const double base = num(p,"base_authority",100);
        const double local = num(p,"authority_local_modifier");
        const double distance = reach-100;
        const double occupation = location.occupied ? -30. : 0.;
        const double target = money(std::clamp(base+distance+country.corruption+occupation+country.religion+local+temporary,0.,100.));
        if (!p.contains("authority_owner")) {
            p["authority_owner"] = owner;
            p["authority_recovering"] = false;
            p["authority_day"] = today;
        }
        if (text_view(p,"authority_owner") != owner) {
            p["authority_owner"] = owner;
            p["authority"] = 0.;
            p["authority_recovering"] = true;
            p["authority_day"] = today;
        }
        p["authority_target"] = target;
        if (location.occupied) {
            p["authority"] = 0.;
            p["authority_recovering"] = true;
            p["authority_day"] = today;
        } else {
            p["authority"] = p.value("authority_recovering",false) ? std::min(num(p,"authority"),target) : target;
        }
        auto& details = p["authority_breakdown"];
        // Packed provinces already own the seven-double buffer. Update it
        // directly, keeping the expanded/modded object path below intact.
        if (details.is_binary()) {
            const std::array<double,7> values{base,money(distance),country.corruption,
                occupation,country.religion,local,temporary};
            static_assert(province_ram::authority_keys.size()==values.size());
            auto& data = details.get_binary();
            data.resize(values.size()*sizeof(double));
            std::memcpy(data.data(),values.data(),data.size());
            continue;
        }
        if (!details.is_object()) details = json::object();
        details["base"] = base;
        details["distance"] = money(distance);
        details["corruption"] = country.corruption;
        details["occupation"] = occupation;
        details["religious_unity"] = country.religion;
        details["local"] = local;
        details["temporary"] = temporary;
        if(province_ram::packed(p))province_ram::pack_numbers(details,province_ram::authority_keys);
    }
}

inline void recover_authority(json& p,int today,double rate){
    if(!p.value("authority_recovering",false))return;
    const int elapsed=std::max(0,today-static_cast<int>(num(p,"authority_day",today)));
    p["authority_day"]=today;
    const auto owner=text_view(p,"owner");
    if(text_view(p,"controller",owner)!=owner)return;
    const double target=num(p,"authority_target");
    const double value=money(std::min(target,num(p,"authority")+elapsed*rate));
    p["authority"]=value;
    if(value>=target)p["authority_recovering"]=false;
}

inline void daily_loans(json& w);

// Each province contributes to one signature in its original sorted order.
// On day ticks derive the active countries, population and recovery changes
// in this same traversal. Standalone refreshes must not advance any timers.
inline void refresh_inputs(json& w,bool daily_tick,std::set<std::string>* alive){
    const int today = day(w);
    const double rate=daily_tick?setting(w,"authority_recovery_per_day",.25):0.;
    std::size_t signature=0;
    std::map<std::string_view,long long> residents;
    auto mix=[&](std::size_t value){signature^=value+0x9e3779b9+(signature<<6)+(signature>>2);};
    auto word=[&](std::string_view value){mix(std::hash<std::string_view>{}(value));};
    auto scalar=[&](double value){mix(std::hash<double>{}(value));};
    for(auto& item:w.at("provinces").items()){
        auto& p=item.value();
        if(daily_tick)recover_authority(p,today,rate);
        if(!p.value("habitable",false))continue;
        const auto owner=text_view(p,"owner");
        // Victory counts all habitable land. Its test intentionally precedes
        // finance's additional water and impassable exclusions.
        const bool excluded=p.value("water",false)||p.value("impassable",false);
        if(owner!="Neutral"){
            auto& population=residents[owner];
            if(!excluded)population+=p.value("urban",0LL)+p.value("rural",0LL);
        }
        if(excluded)continue;
        word(item.key());word(owner);word(text_view(p,"controller",owner));
        scalar(num(p,"base_authority",100));scalar(num(p,"authority_local_modifier"));scalar(num(p,"x"));scalar(num(p,"y"));scalar(num(obj(p,"buildings"),"Courthouse"));scalar(development(p));
        const auto modifiers = p.find("authority_modifiers");
        if(modifiers != p.end()) for(const auto& m:*modifiers){const double expiry = num(m,"expires_day");if(expiry>today){scalar(num(m,"amount"));scalar(expiry);}}}
    if(alive)for(const auto& [owner,count]:residents)alive->emplace(owner);
    if(daily_tick)daily_loans(w);
    for(auto& item:w.at("countries").items()){
        auto& c=item.value();word(item.key());word(text_view(c,"capital"));scalar(num(c,"corruption"));scalar(num(c,"effective_authority",100));scalar(num(c,"administrative_capacity_modifier"));
        const auto found = residents.find(item.key());
        c["merchant_population"] = found == residents.end() ? 0LL : found->second;
    }
    auto& receipt=w["governance_finance"];
    if(!receipt.contains("authority_signature")||receipt["authority_signature"]!=signature){refresh_authority(w);receipt["authority_signature"]=signature;}
}
inline void refresh_if_needed(json& w){refresh_inputs(w,false,nullptr);}
inline void daily_and_refresh(json& w,std::set<std::string>* alive=nullptr){refresh_inputs(w,true,alive);}

inline json borrow(json& w,const std::string& tag){
    auto& c=w["countries"][tag];if(num(c,"bankrupt_until",-1)>day(w))return result(false,"Credit is closed during bankruptcy.");
    if(obj(c,"loans").size()>=static_cast<std::size_t>(setting(w,"maximum_loans",5)))return result(false,"Loan limit reached.");
    for(const auto& l:obj(c,"loans"))if(num(l,"due_day")<=day(w))return result(false,"Repay overdue debt before borrowing.");
    const double amount=setting(w,"loan_principal",100),rate=std::max(setting(w,"minimum_annual_rate",.05),setting(w,"annual_loan_rate",.15)-num(c,"credit")*setting(w,"rate_reduction_per_credit",.001));
    const auto id="loan-"+std::to_string(static_cast<int>(num(c,"next_loan",1)));c["next_loan"]=static_cast<int>(num(c,"next_loan",1))+1;
    c["loans"][id]={{"principal",amount},{"annual_rate",rate},{"start_day",day(w)},{"last_interest_day",day(w)},{"due_day",day(w)+365}};
    c["treasury"]=money(num(c,"treasury")+amount);c["inflation"]=std::min(1000.,num(c,"inflation")+setting(w,"loan_inflation",.1));
    log(w,tag,"Loan taken: "+std::to_string(static_cast<int>(amount))+" gold; 365-day term.");return result(true,"Loan taken. Interest is paid monthly; principal is due after 365 days.");
}
inline json repay(json& w,const std::string& tag,const std::string& id){
    auto& c=w["countries"][tag];if(!obj(c,"loans").contains(id))return result(false,"Unknown loan.");const auto loan=c["loans"][id];const double amount=money(num(loan,"principal")+num(loan,"principal")*num(loan,"annual_rate",.15)*std::max(0.,static_cast<double>(day(w))-num(loan,"last_interest_day",num(loan,"start_day")))/365.);
    if(num(c,"treasury")<amount)return result(false,"Insufficient treasury to repay principal.");
    c["treasury"]=money(num(c,"treasury")-amount);c["loans"].erase(id);
    if(day(w)<=num(loan,"due_day")){const auto year=std::to_string(static_cast<int>(num(obj(w,"date"),"year",1400)));c["timely_repayments"][year]=static_cast<int>(num(obj(c,"timely_repayments"),year))+1;}
    log(w,tag,"Loan principal repaid.");return result(true,"Principal repaid; timely repayment counts toward next year's credit review.");
}
inline json bankrupt(json& w,const std::string& tag){
    auto& c=w["countries"][tag];if(obj(c,"loans").empty()&&num(c,"treasury")>=0)return result(false,"No insolvent debt to discharge.");
    c["loans"]=json::object();c["treasury"]=0.;c["credit"]=std::max(0.,num(c,"credit")-25);c["inflation"]=std::min(1000.,num(c,"inflation")+5);c["stability"]=std::max(0.,num(c,"stability",75)-25);c["prestige"]=std::max(-100.,num(c,"prestige")-30);c["bankrupt_until"]=day(w)+1825;
    log(w,tag,"Bankruptcy: debt discharged; credit closed for five years, income -25%, power costs +25%.");return result(true,"Bankruptcy declared; five-year recovery begins.");
}
inline void month(json& w,int index){
    if(num(obj(w,"governance_finance"),"last_month",-1)>=index)return;w["governance_finance"]["last_month"]=index;
    for(auto& c:w["countries"].items())if(c.key()!="Neutral"&&num(c.value(),"governed_territories")>0){auto& v=c.value();const double cap=std::max(1.,num(v,"administrative_capacity",50)),excess=std::max(0.,num(v,"governed_territories")-cap)/cap;
        v["corruption_monthly_change"]=excess>0?std::min(5.,excess*setting(w,"over_capacity_corruption",1)):-setting(w,"corruption_recovery",.05)-num(v,"courthouse_count")*.01;
        v["corruption"]=std::clamp(num(v,"corruption")+num(v,"corruption_monthly_change"),0.,100.);
        if(num(v,"treasury")>0)v["inflation"]=std::max(0.,num(v,"inflation")-setting(w,"inflation_recovery",.01));
    }
    refresh_authority(w);
}
inline void settle(json& w,const std::string& tag){
    auto& c=w["countries"][tag];for(int attempt=0;num(c,"treasury")<0&&attempt<5;++attempt)if(!borrow(w,tag).value("ok",false))break;
    if(num(c,"treasury")<0)bankrupt(w,tag);
}
inline void daily_loans(json& w){
    if(num(obj(w,"governance_finance"),"last_day",-1)>=day(w))return;w["governance_finance"]["last_day"]=day(w);
    const int year=static_cast<int>(num(obj(w,"date"),"year",1400));
    for(auto& c:w["countries"].items())if(c.key()!="Neutral"){auto& v=c.value();
        if(num(v,"credit_year",year)<year){bool missed=false;for(const auto& l:obj(v,"loans"))missed|=num(l,"due_day")<day(w);if(!missed&&num(obj(v,"timely_repayments"),std::to_string(year-1))>0)v["credit"]=std::min(100.,num(v,"credit")+setting(w,"yearly_credit_gain",2));v["credit_year"]=year;}
        std::vector<std::string> due;for(const auto& l:obj(v,"loans").items())if(num(l.value(),"due_day")<=day(w))due.push_back(l.key());
        for(const auto& id:due){const int deadline=static_cast<int>(num(v["loans"][id],"due_day"));if(repay(w,c.key(),id).value("ok",false)){}else if(day(w)>=deadline+setting(w,"repayment_grace_days",30)){bankrupt(w,c.key());break;}else if(deadline==day(w))log(w,c.key(),"Loan overdue: repay within the 30-day grace period to avoid bankruptcy.");}
    }
}
inline void daily(json& w){
    const int today=day(w);
    const double rate=setting(w,"authority_recovery_per_day",.25);
    for(auto& p:w["provinces"])recover_authority(p,today,rate);
    daily_loans(w);
}
inline void ai(json& w,const std::string& tag,double monthly_net){
    auto& c=w["countries"][tag];if(tag==text(w,"player_tag"))return;
    std::vector<std::string> loans;for(const auto& loan:obj(c,"loans").items())if(num(c,"treasury")>=num(loan.value(),"principal")+50)loans.push_back(loan.key());for(const auto& id:loans)if(num(c,"treasury")>=num(c["loans"][id],"principal")+50)repay(w,tag,id);
    if(num(c,"treasury")<0)settle(w,tag);
    // No speculative debt spam: only the shared insolvency/maturity planners borrow.
    (void)monthly_net;
}
} // namespace wc::state_finance
