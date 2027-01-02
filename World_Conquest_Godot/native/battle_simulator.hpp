#pragma once
#include "military.hpp"

namespace wc::battle_simulator {
// A disposable world: never references or mutates Simulation::state.
inline json run(const json& input) {
    using namespace military_detail;
    auto decode=[&](const char* key)->json {
        const auto text_key=std::string(key)+"_json";
        return input.contains(text_key)?json::parse(input.at(text_key).get<std::string>()):input.at(key);
    };
    const auto map=decode("map"),rules=decode("battle_rules"),weather_rules=decode("world_systems_rules");
    if(str(map,"id")!="japan_1400")return result(false,"The simulator uses the Japan combat model.");
    const std::string field=input.value("province",std::string("JPN-000632"));
    if(!object(map,"provinces").contains(field)||!land(map["provinces"][field]))return result(false,"Choose passable land.");
    const auto& sides=input.at("sides");
    if(!sides.is_array()||sides.size()!=2)return result(false,"Configure exactly two sides.");
    const int limit=input.value("days",120);
    if(limit<1||limit>180)return result(false,"Choose 1 to180 combat days.");
    auto bounded=[](const json& value,const char* key,double fallback,double low,double high){
        const double n=value.value(key,fallback);
        if(!std::isfinite(n)||n<low||n>high)throw std::invalid_argument(std::string("Invalid simulator ")+key);
        return n;
    };
    json w={{"id","japan_1400"},{"player_tag","LEFT"},{"day",1},{"battle_rules",rules},
        {"log",json::array()},{"military",{{"initial_armies_seeded",true},{"ai_war_enabled",false}}}};
    auto p=map["provinces"][field];
    // The test battlefield connects only to its two synthetic camps.
    p.erase("travel_neighbors");
    p["neighbors"]=json::array();
    p["owner"]=p["controller"]=input.value("defended",true)?"RGHT":"Neutral";
    p["terrain"]=input.value("terrain",str(p,"terrain"));
    p["vegetation"]=input.value("vegetation",str(p,"vegetation"));
    const int weather=input.value("weather",4);
    if(weather<0||weather>=static_cast<int>(weather_rules.at("weather_names").size()))return result(false,"Invalid weather.");
    p["weather"]=weather_rules["weather_names"][weather];
    p["weather_effects"]=weather_rules["weather_effects"][weather];
    p["buildings"]=input.value("fort",false)?json{{"Fort",1}}:json::object();
    w["provinces"][field]=p;
    for(int n=0;n<2;++n){
        const std::string tag=n?"RGHT":"LEFT",home=n?"sim-right-home":"sim-left-home";
        auto base=p;base["id"]=home;base["owner"]=base["controller"]=tag;
        base["neighbors"]=json::array({field});w["provinces"][home]=base;
        w["provinces"][field]["neighbors"].push_back(home);
        const auto& cfg=sides[n];
        w["countries"][tag]={{"capital",home},{"technologies",cfg.value("technologies",json::array())},
            {"professionalism",bounded(cfg,"professionalism",0,0,100)},{"tradition",bounded(cfg,"tradition",0,0,100)},
            {"budget",{{"army_maintenance",bounded(cfg,"maintenance",75,0,100)}}}};
    }
    military_initialize(w);
    w["military"]["rng_state"]=input.value("seed",std::uint64_t(252));
    const auto key=pair("LEFT","RGHT");
    w["military"]["relations"][key]={{"status","war"}};
    w["military"]["wars"][key]={{"a","LEFT"},{"b","RGHT"},{"attacker","LEFT"},{"defender","RGHT"},
        {"declaration_id",key},{"active",true},{"battle_score",0.},{"casualties",{{"LEFT",0},{"RGHT",0}}}};
    std::vector<std::string> armies;
    for(int n=0;n<2;++n){
        const std::string tag=n?"RGHT":"LEFT";
        const auto& cfg=sides[n];
        int total=0;std::string army;
        for(const auto& item:cfg.at("units").items()){
            if(!japan_units::find(item.key())||!item.value().is_number_integer()||item.value().get<int>()<0)return result(false,"Invalid unit composition.");
            total+=item.value().get<int>();
            if(total>60)return result(false,"Maximum60 regiments per side.");
        }
        if(!total)return result(false,"Each side needs at least one regiment.");
        for(const auto& item:cfg.at("units").items())if(item.value().get<int>()>0){
            const auto part=create(w,tag,field,item.key(),item.value().get<int>());
            if(army.empty())army=part;
            else{for(const auto& r:w["military"]["armies"][part]["regiments"])w["military"]["armies"][army]["regiments"].push_back(r);w["military"]["armies"].erase(part);}
        }
        auto& a=w["military"]["armies"][army];
        for(auto& regiment:a["regiments"]){
            regiment["men"]=static_cast<int>(bounded(cfg,"strength",200,1,200));
            regiment["morale"]=bounded(cfg,"morale",100,0,100)/100.;
            regiment["fortitude"]=bounded(cfg,"fortitude",100,1,200)/100.;
        }
        const std::string leader="sim-general-"+tag;
        json skills={{"fire",bounded(cfg,"fire",0,0,6)},{"shock",bounded(cfg,"shock",0,0,6)},{"maneuver",bounded(cfg,"maneuver",0,0,6)}};
        for(auto& v:skills)v=static_cast<int>(v.get<double>());
        w["nation"]["leaders"][leader]={{"owner",tag},{"name",n?"Right general":"Left general"},{"retired",false},{"until_day",10000},{"skills",skills}};
        a["general_id"]=leader;a["leader_skills"]=skills;update(a);armies.push_back(army);
    }
    const auto initial=w["military"]["armies"];
    for(int day=1;day<=limit;++day){
        w["day"]=day;w["military"]["current_day"]=day;
        fight(w,field,armies);
        if(str(w["military"]["battles"][field],"status")=="resolved")break;
    }
    const auto& battle=w["military"]["battles"][field];
    json summary=json::array();
    for(const auto& id:armies){const auto& army=w["military"]["armies"][id];summary.push_back({{"owner",str(army,"owner")},
        {"initial",men(initial.at(id))},{"survivors",men(army)},{"losses",men(initial.at(id))-men(army)-number(army,"manpower_returned")},{"returned_manpower",number(army,"manpower_returned")},
        {"routed",routed(army)},{"regiments",army["regiments"]}});}
    return {{"ok",true},{"model","japan_phases"},{"seed",input.value("seed",std::uint64_t(252))},
        {"battle_history",object(object(w["military"],"battle_history"),key)},{"days",w["day"]},{"status",battle["status"]},{"battle",battle},{"summary",summary},
        {"rules",rules},{"terrain",p["terrain"]},{"weather",p["weather"]}};
}
}
