// Run from the game directory. Two visitors share a supplied third-party province.
#include "native_test_support.hpp"
#include <cmath>

namespace md = wc::military_detail;

static void near(double got,double want,const char* label) {
    if(std::abs(got-want)>1e-9)std::cerr<<label<<" got "<<got<<" expected "<<want<<'\n';
    check(std::abs(got-want)<1e-9,label);
}

static json fixture(const std::string& kind="matchlock") {
    json w={{"id","japan_1400"},{"day",1},{"military",{{"initial_armies_seeded",true},{"rng_state",235}}}};
    for(const std::string tag:{"A","B","C"}){
        w["countries"][tag]={{"capital",tag}};
        w["provinces"][tag]={{"owner",tag},{"controller",tag},{"terrain","Plains"},{"habitable",true},
            {"buildings",{{"Farm",1}}},{"neighbors",json::array({"C"})}};
    }
    w["provinces"]["C"]["neighbors"]={"A","B"};
    w["provinces"]["C"]["agent_supply_bonus"]=.5; // 200 * 1.5 = 300 before technology
    wc::military_initialize(w);
    for(const std::string tag:{"A","B"}){
        w["military"]["relations"][md::pair(tag,"C")]={{"status","alliance"}};
        md::create(w,tag,"C",tag=="A"?kind:"infantry");
    }
    return w;
}

static void supply() {
    auto base=fixture();
    base["countries"]["A"]["jp_tech_effects"]={{"supply_capacity_pct",30}};
    auto w=base;
    md::attrition(w);
    const auto& units=w.at("military").at("armies");
    near(units.at("army-1").at("last_attrition_rate"),.005*10./390.,"A multiplies adjusted capacity by 1.30");
    near(units.at("army-2").at("last_attrition_rate"),.005*100./300.,"B shares the load but not A's research");

    w=base;
    auto& a=w["military"]["armies"]["army-1"];
    a["regiments"][0]["men"]=190;
    md::update(a);
    md::attrition(w);
    near(a.at("last_attrition_rate"),0.,"Capacity boundary has no overload penalty");
    check(a.at("exposure").at("days")==0,"Technology prevents unsafe exposure at the boundary");
    check(w.at("military").at("armies").at("army-2").at("exposure").at("days")==1,"B still accrues exposure");

    w=base;
    w["id"]="world_1400";
    md::attrition(w);
    near(w.at("military").at("armies").at("army-1").at("last_attrition_rate"),.005*100./300.,"No Japanese bonus on other maps");
}

// Keep the same seed and remove passive pressure to isolate the unrounded
// per-hit morale term. At 75% funding and zero tradition its denominator is 1.
static json resolve(const std::string& kind,const json& effects) {
    auto w=fixture(kind);
    static const json ruleset=read("data/content/battle_rules.json");
    w["battle_rules"]=ruleset;
    w["battle_rules"]["japan_phases"]["daily_pressure"]=0.;
    w["countries"]["A"]["jp_tech_effects"]=effects;
    auto& m=w["military"];
    const auto key=md::pair("A","B");
    m["relations"][key]={{"status","war"}};
    m["wars"][key]={{"a","A"},{"b","B"},{"attacker","A"},{"defender","B"},{"declaration_id",key},
        {"active",true},{"battle_score",0.},{"casualties",{{"A",0},{"B",0}}}};
    md::fight(w,"C",{"army-1","army-2"});
    md::validate_battle_formations(json::parse(w.dump()));
    return m.at("battles").at("C").at("daily_damage");
}

int main() try {
    supply();
    const json tech={{"army_attack_pct",8},{"firearm_attack_pct",5},{"army_morale_pct",5},{"army_defense_pct",5}};
    for(const std::string kind:{"infantry","matchlock"}){
        const auto plain=resolve(kind,json::object()),improved=resolve(kind,tech);
        const double dealt=plain.at("reg-2").at("morale"),taken=plain.at("reg-1").at("morale");
        check(dealt>0. && taken>0.,"Both regiments fought");
        near(improved.at("reg-2").at("morale"),dealt*(kind=="matchlock"?1.13:1.08),"Only matchlocks add the firearm bonus");
        near(improved.at("reg-1").at("morale"),taken/(1.05*1.05),"Defense and morale resistance affect separate terms");
    }
    std::cout<<"Japan military research: "<<checks<<" checks passed\n";
    return 0;
} catch(const std::exception& e) {
    std::cerr<<e.what()<<'\n';
    return 1;
}
