#pragma once
#include "people.hpp"
// Read-only presentation of authoritative modifier stores. No duplicated
// balance arithmetic and no expiry/reapplication when a panel is reopened.
namespace wc::modifier_view {
using systems::json;using systems::obj;using systems::num;using systems::text;
inline json rows(const json& w,const std::string& scope,const std::string& id){
    const auto& entity=scope=="province"?obj(obj(w,"provinces"),id):scope=="character"?obj(obj(obj(w,"people"),"records"),id):obj(obj(w,"countries"),id);
    json out=json::array();const int today=int(num(w,"day")),month=(int(num(obj(w,"date"),"year",1400))-1400)*12+int(num(obj(w,"date"),"month",1));
    auto add=[&](const std::string& key,const json& item,const std::string& icon){
        if(!item.is_object()||num(item,"expires_day",1e9)<=today||num(item,"expires_month",1e9)<=month)return;
        auto row=item;row["id"]=key;row["name"]=text(item,"name",key);row["icon"]=text(item,"icon",icon);out.push_back(std::move(row));
    };
    for(const auto& [key,item]:obj(entity,"modifiers").items())add(key,item,"modifier");
    if(scope=="country"){
        for(const auto& [key,item]:obj(entity,"history_modifiers").items())add(key,item,"event");
        if(jp_shogunate::holder(w)==id)add("Shogun",{{"effects",{{"yearly_prestige",10},{"yearly_legitimacy",5},{"army_maintenance_pct",-15},{"yearly_infamy",-5}}},{"description","Applies while this nation holds the shogunate."}},"council");
        if(mandate_effects::fraction(w,id)>=0)add("Mandate of Heaven",{{"effects",mandate_effects::view(w,id)},{"description","Scales continuously with the Emperor's current Mandate."}},"council");
        for(const auto& [key,item]:obj(entity,"religious_modifiers").items())add(key,item,"faith");
        for(const auto& [source,items]:obj(entity,"jp_event_modifiers").items())for(const auto& [kind,item]:items.items()){auto row=item;row["name"]=source+" / "+kind;add(source+"/"+kind,row,"event");}
        auto council=people::house::council(w,id).values();
        if(!people::house::japan(w)){
            if(num(entity,"advisor_income_multiplier",1)!=1)council["Income multiplier"]=num(entity,"advisor_income_multiplier",1);
            if(num(entity,"advisor_army_upkeep_multiplier",1)!=1)council["Army upkeep multiplier"]=num(entity,"advisor_army_upkeep_multiplier",1);
            if(num(entity,"advisor_infamy_decay")!=0)council["Monthly infamy reduction"]=num(entity,"advisor_infamy_decay");
        }
        for(const auto& [key,value]:council.items())if(value.is_number()&&value.get<double>()!=0)add("Council / "+key,{{"value",value}},"council");
        const auto& court=obj(obj(w,"ronin_court"),"court");
        if(text(court,"sponsor")==id)add("Imperial sponsor",{{"description","Monthly imperial support +0.05"},{"value",.05}},"council");
        if(num(entity,"corruption")>0)add("Corruption",{{"value",num(entity,"corruption")},{"description","Increases power costs."}},"modifier");
        if(num(entity,"inflation")>0)add("Inflation",{{"value",num(entity,"inflation")},{"description","Increases monetary costs."}},"modifier");
    }else if(scope=="province"){
        if(entity.contains("weather_effects") && (entity["weather_effects"].is_binary()||!obj(entity,"weather_effects").empty()))
            add(text(entity,"weather","Weather"),{{"effects",province_ram::weather_view(entity)}},"weather");
        int i=0;for(const auto& item:military_detail::array(entity,"authority_modifiers"))add("Local authority "+std::to_string(++i),item,"authority");
        if(num(entity,"authority_local_modifier")!=0)add("Local authority",{{"value",num(entity,"authority_local_modifier")}},"authority");
    }
    return out;
}
inline json person(const json& w,const std::string& id){
    const auto& records=obj(obj(w,"people"),"records");if(!records.contains(id))return systems::result(false,"Person not found.");
    json related=json::object(),children=json::array(),retainers=json::array();const auto& p=records[id];
    const auto partner=text(p,"partner");if(records.contains(partner))related[partner]=people::view_person(w,records[partner]);
    std::set<std::string> explicit_retainers;for(const auto& rid:military_detail::array(p,"retainers"))if(rid.is_string())explicit_retainers.insert(rid.get<std::string>());
    const auto tag=text(p,"country");const bool ruler=text(obj(obj(obj(w,"countries"),tag),"household_people"),"ruler")==id;
    for(const auto& [other,row]:records.items()){
        if(std::find(row["parents"].begin(),row["parents"].end(),id)!=row["parents"].end()){children.push_back(other);related[other]=people::view_person(w,row);}
        bool office=false;for(const auto& role:row["roles"])office|=role=="general"||role=="advisor"||role=="agent"||role=="admiral";
        if(other!=id&&people::alive(row)&&(explicit_retainers.count(other)||(ruler&&office&&text(row,"country")==tag))){retainers.push_back(other);related[other]=people::view_person(w,row);}
    }
    auto current=people::view_person(w,p);if(!current.contains("life_goal"))current["life_goal"]="Leave a respected legacy";
    return {{"ok",true},{"person",current},{"related",related},{"children",children},{"retainers",retainers},{"modifiers",rows(w,"character",id)}};
}
} // namespace wc::modifier_view
