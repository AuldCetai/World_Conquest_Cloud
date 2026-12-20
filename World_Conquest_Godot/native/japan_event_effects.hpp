#pragma once
#include "economy.hpp"
#include "military.hpp"
#include "japan_research.hpp"
#include "japan_population.hpp"

// Effects are applied to the live campaign, with the same construction checks,
// technology graph and monthly income snapshot used by the choice previews.
namespace wc::jp_effects {
using systems::obj;
using systems::num;
using systems::text;
using std::string;

// A request may inspect multiple simulations on a worker. Bind only the
// caller's immutable configuration for this operation. No pointers in saves.
struct Scope {
    inline static thread_local const Scope* active=nullptr;
    const json& economy;
    const japan_tech::Catalog& research;
    const Scope* previous;
    Scope(const json& model,const japan_tech::Catalog& tech)
        :economy(model),research(tech),previous(active){active=this;}
    Scope(const Scope&)=delete;
    Scope& operator=(const Scope&)=delete;
    ~Scope(){active=previous;}
};

inline string building(const string& alias){
    static const std::map<string,string> ids={
        {"farm","Farm"},{"fishery","Fishery"},{"lumber_camp","Lumber Camp"},
        {"smithy","Smithy"},{"mine","Mine"},{"market","Market"},{"warehouse","Warehouse"},
        {"barracks","Barracks"},{"stable","Stable"},{"archery_school","Archery School"},
        {"spear_school","Yari School"},{"armory","Armory"},{"fort","Fort"},
        {"gunsmith","Gunsmith"},{"cannon_foundry","Cannon Foundry"},
        {"temple_school","Temple School"},{"library","Library"},{"printing_workshop","Printing House"},
        {"administration_office","Courthouse"},{"road_station","Post Station"}
    };
    auto it=ids.find(alias);
    return it==ids.end()?string{}:it->second;
}

inline bool knows(const json& c,const string& id){
    auto list=c.find("technologies");
    return !id.empty() && list!=c.end() && economy_detail::contains_tag(*list,id);
}

inline const json& nobility(const json& c){
    static const json missing=json::object();
    const auto& estate=obj(obj(c,"estates"),"nobility");
    return systems::active(c,"estates","nobility",estate)?estate:missing;
}

inline bool building_allowed(const json& w,const string& tag,const string& id,const string& alias,int delta=1){
    const auto key=building(alias);
    if(!Scope::active || key.empty() || text(w,"id")!="japan_1400")return false;
    const auto& model=Scope::active->economy;
    if(!obj(model,"buildings").contains(key))return false;
    if(key=="Gunsmith" && !knows(obj(obj(w,"countries"),tag),"JP_MIL_07"))return false;
    if(delta==-1)return construction_removal_blocker(w,id,key,tag).empty();
    return delta==1 && construction_check(w,model,id,key,tag,json(),true).value("ok",false);
}

inline bool innovation_allowed(const json& w,const string& tag,const string& id){
    return Scope::active && text(w,"id")=="japan_1400" &&
        Scope::active->research.can_innovate(obj(obj(w,"countries"),tag),id,int(num(obj(w,"date"),"year")));
}

inline int gold(const json& effect,double monthly){
    const auto kind=text(effect,"kind");
    const double v=num(effect,"value");
    if(kind=="gold_fixed")return int(std::round(v));
    if(kind!="gold_months" || v==0.)return 0;
    const double amount=std::round(std::abs(v)*std::max(0.,monthly));
    return (v<0.?-1:1)*int(std::clamp(amount,5.,150.));
}

inline bool numeric(const json& item,const string& key){
    const auto it=item.find(key);
    return it!=item.end() && it->is_number() && std::isfinite(it->get<double>());
}
inline bool populated(const json& p,const string& tag){
    return text(p,"owner")==tag && economy_detail::habitable(p) && numeric(p,"urban") &&
        numeric(p,"rural") && num(p,"urban")>=0. && num(p,"rural")>=0. && systems::population(p)>0.;
}

inline bool can_apply(const json& w,const string& tag,const json& effects,const json& context,double monthly,bool random=false){
    if(text(w,"id")!="japan_1400" || tag=="Neutral" || !effects.is_array())return false;
    const auto& c=obj(obj(w,"countries"),tag);
    if(c.empty() || c.value("eliminated",false))return false;
    const auto source=text(context,"province");
    const auto destination=text(context,"destination");
    const auto& ps=obj(w,"provinces");
    double cost=0.;
    std::set<string> changes;
    for(const auto& effect:effects){
        if(!numeric(effect,"value"))return false;
        const auto kind=text(effect,"kind");
        const auto ref=text(effect,"reference");
        const double value=num(effect,"value");
        if(kind=="gold_months" || kind=="gold_fixed"){
            if(!numeric(c,"treasury"))return false;
            cost+=std::max(0,-gold(effect,monthly));
        }else if(kind=="prestige" || kind=="corruption"){
            if(!numeric(c,kind))return false;
        }else if(kind=="stability"){
            if(!numeric(c,"stability"))return false;
        }else if(kind=="nobility_loyalty"){
            if(!numeric(nobility(c),"loyalty"))return false;
        }else if(kind=="manpower_fixed" || kind=="manpower_pct"){
            if(!numeric(c,"manpower") || !numeric(c,"manpower_capacity"))return false;
        }else if(kind=="research_points"){
            if(!numeric(obj(c,"jp_research"),"points") || value<0.)return false;
        }else if(kind=="population_pct" || kind=="population_transfer_pct"){
            if(!populated(obj(ps,source),tag))return false;
            if(kind=="population_transfer_pct"){
                if(value<=0. || destination==source || !populated(obj(ps,destination),tag))return false;
            }else if(value>=0.)return false;
        }else if(kind=="building_level"){
            if((value!=1. && value!=-1.) || !changes.insert("build:"+ref).second ||
                !building_allowed(w,tag,source,ref,int(value)))return false;
        }else if(kind=="innovation_unlock"){
            if(!changes.insert("tech:"+ref).second || !innovation_allowed(w,tag,ref))return false;
        }else if(kind=="imperial_favor"){
            const auto ruler=text(obj(c,"household_people"),"ruler");
            const auto home=obj(ps,text(c,"capital"));
            static const std::set<string> regions={"Hokkaido","Tohoku","Kanto","Chubu","Kansai","Chugoku","Shikoku","Kyushu and islands","Japan"};
            if(!regions.count(text(home,"region")) || text(c,"government_type")!="monarchy" || !obj(obj(w,"people"),"records").contains(ruler) || (value!=1.&&value!=-1.) || num(effect,"duration_months")<1.)return false;
        }else if(kind=="army_limit_flat" || kind=="trade_bonus_pp"){
            if(num(effect,"duration_months")<1.)return false;
        }else return false;
    }
    // A guaranteed reward in the same choice cannot finance an upfront cost.
    return random || cost==0. || num(c,"treasury")>=cost;
}

inline void recalculate(json& w,const string& tag,json& country){
    int army=0,trade=0;
    for(const auto& source:obj(country,"jp_event_modifiers")){
        army+=int(num(obj(source,"army_limit_flat"),"value"));
        trade+=int(num(obj(source,"trade_bonus_pp"),"value"));
    }
    if(army)country["jp_event_army_limit"]=army;
    else country.erase("jp_event_army_limit");
    if(trade)country["jp_event_trade_pp"]=trade;
    else country.erase("jp_event_trade_pp");
    // Falling below current strength only blocks fresh recruitment.
    country["army_capacity"]=military_detail::force_capacity(w,tag);
}

inline void expire(json& w,int month){
    if(text(w,"id")!="japan_1400")return;
    for(auto& [tag,country]:w.at("countries").items()){
        auto sources=country.find("jp_event_modifiers");
        if(sources==country.end() && !country.contains("jp_event_army_limit") && !country.contains("jp_event_trade_pp"))continue;
        if(sources!=country.end()){
            if(!sources->is_object())throw std::invalid_argument("Invalid Japan event modifiers");
            for(auto source=sources->begin();source!=sources->end();){
                if(!source->is_object())throw std::invalid_argument("Invalid Japan modifier source");
                for(auto item=source->begin();item!=source->end();){
                    if(num(*item,"expires_month")<=month)item=source->erase(item);
                    else ++item;
                }
                if(source->empty())source=sources->erase(source);
                else ++source;
            }
            if(sources->empty())country.erase(sources);
        }
        recalculate(w,tag,country);
    }
}

inline string delta_text(double n){
    n=std::round(n*100.)/100.;
    if(n==std::round(n))return (n>0.?"+":string{})+std::to_string(std::llround(n));
    auto value=json(n).dump();
    return (n>0.?"+":string{})+value;
}

// Round only once, before splitting the cost proportionally between urban
// and rural residents. Transfer the exact debits, including the remainder.
inline long long population_change(json& source,json* destination,double percent){
    const long long urban=source.at("urban"),rural=source.at("rural");
    const auto total=urban+rural;
    if(total<=100)return 0;
    const auto amount=100LL*std::min((total-100)/100,std::llround(total*std::abs(percent)/10000.));
    if(!amount)return 0;
    const auto town=std::clamp(std::llround(double(amount)*urban/total),std::max(0LL,amount-rural),std::min(urban,amount));
    source["urban"]=urban-town;
    source["rural"]=rural-(amount-town);
    refresh_social_status(source);
    if(destination){
        auto& to=*destination;
        to["urban"]=to.at("urban").get<long long>()+town;
        to["rural"]=to.at("rural").get<long long>()+(amount-town);
        refresh_social_status(to);
    }
    return amount;
}

inline string apply(json& w,const string& tag,const json& effects,const json& context,double monthly,
                    const string& event_id,int month,bool random=false){
    if(!can_apply(w,tag,effects,context,monthly,random))return "This choice is no longer available.";
    auto& c=w.at("countries").at(tag);
    const auto province=text(context,"province");
    string summary;
    auto add=[&](const string& text_en){
        if(!summary.empty())summary+=" · ";
        summary+=text_en;
    };
    bool totals_changed=false;
    for(const auto& effect:effects){
        const auto kind=text(effect,"kind");
        const auto ref=text(effect,"reference");
        const double value=num(effect,"value");
        if(kind=="gold_months" || kind=="gold_fixed"){
            const double before=num(c,"treasury");
            const double delta=std::max(-std::max(0.,before),double(gold(effect,monthly)));
            c["treasury"]=economy_money(before+delta);
            add(delta_text(delta)+" gold");
        }else if(kind=="prestige" || kind=="corruption"){
            const double before=num(c,kind);
            const double after=std::clamp(before+value,kind=="prestige"?-100.:0.,100.);
            c[kind]=after;
            add(delta_text(after-before)+" "+kind);
        }else if(kind=="stability" || kind=="nobility_loyalty"){
            const bool stability=kind=="stability";
            auto& target=stability?c.at("stability"):c.at("estates").at("nobility").at("loyalty");
            const auto before=target.get<double>();
            const auto after=std::clamp(before+value,0.,100.);
            target=after;
            add(delta_text(after-before)+(stability?" stability":" nobility loyalty"));
        }else if(kind=="manpower_fixed" || kind=="manpower_pct"){
            const int cap=std::max(0,int(num(c,"manpower_capacity")));
            const int before=int(num(c,"manpower"));
            const int amount=kind=="manpower_pct"?100*int(std::round(cap*value/10000.)):int(std::round(value));
            const int after=std::clamp(before+amount,0,cap);
            c["manpower"]=after;
            manpower::record_spending(c,int(num(w,"day")),before-after);
            add(delta_text(after-before)+" manpower");
        }else if(kind=="population_pct" || kind=="population_transfer_pct"){
            auto& ps=w.at("provinces");
            auto& from=ps.at(province);
            const bool transfer=kind=="population_transfer_pct";
            auto* to=transfer?&ps.at(text(context,"destination")):nullptr;
            const auto count=population_change(from,to,value);
            if(count){
                jp_population::event_change(from,month,-int(count));
                if(to){
                    json arrivals=json::object();
                    jp_population::accumulate(arrivals,from,int(count));
                    jp_population::mix(*to,arrivals,int(num(*to,"urban")+num(*to,"rural")-count));
                    jp_population::event_change(*to,month,int(count));
                    refresh_social_status(*to);
                }
            }
            if(count && Scope::active){
                japan_record_vacancies(w,Scope::active->economy,province);
                if(transfer)japan_record_vacancies(w,Scope::active->economy,text(context,"destination"));
                totals_changed=true;
            }
            if(transfer)add(text(from,"name",province)+" → "+text(*to,"name",text(context,"destination"))+"  "+std::to_string(count)+" residents");
            else add(text(from,"name",province)+"  "+delta_text(-count)+" residents");
        }else if(kind=="research_points"){
            auto& study=c.at("jp_research");
            study["points"]=japan_tech::rounded(num(study,"points")+value);
            add(delta_text(value)+" research points");
        }else if(kind=="innovation_unlock"){
            Scope::active->research.grant_innovation(c,ref,int(num(obj(w,"date"),"year")));
            add(text(effect,"text_en",ref));
        }else if(kind=="building_level"){
            auto& p=w.at("provinces").at(province);
            const auto key=building(ref);
            const int count=int(num(obj(p,"buildings"),key))+int(value);
            auto& order=p["building_order"];
            if(!order.is_array())order=json::array();
            if(count){
                p["buildings"][key]=count;
                if(!economy_detail::contains_tag(order,key))order.push_back(key);
            }else{
                p["buildings"].erase(key);
                order.erase(std::remove(order.begin(),order.end(),key),order.end());
            }
            totals_changed=true;
            add(text(p,"name",province)+"  "+delta_text(value)+" "+key);
        }else if(kind=="imperial_favor"){
            auto& modifiers=w["people"]["records"][text(obj(c,"household_people"),"ruler")]["modifiers"];
            if(!modifiers.is_object())modifiers=json::object();
            modifiers.erase(value>0?"ire_of_the_emperor":"favor_of_the_emperor");
            const auto id=value>0?"favor_of_the_emperor":"ire_of_the_emperor";
            modifiers[id]={{"name",value>0?"Favor of the Emperor":"Ire of the Emperor"},{"description",value>0?"Monthly imperial support +0.25":"Monthly imperial support -0.25"},{"value",value*.25},{"expires_month",month+int(num(effect,"duration_months"))},{"icon","council"}};
            add(text(effect,"text_en",id));
        }else if(kind=="trade_bonus_pp" || kind=="army_limit_flat"){
            const int duration=int(num(effect,"duration_months"));
            c["jp_event_modifiers"][event_id][kind]={{"value",int(value)},{"expires_month",month+duration}};
            totals_changed=true;
            const auto label=kind=="trade_bonus_pp"?" percentage points of trade income":" army limit";
            add(delta_text(value)+label+" ("+std::to_string(duration)+" months)");
        }
    }
    if(totals_changed)recalculate(w,tag,c);
    return summary;
}
} // namespace wc::jp_effects
