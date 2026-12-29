#include "native_test_support.hpp"
#include <algorithm>
#include <iostream>

using namespace wc;

// Compare the AI's short list with the public planner, including the
// serialized goal tie-break used by military_ai_step.
static json preferred(const json& w,const json& choices) {
    for(const auto key:{"take_mandate","reconquest","conquest","religious","humiliation","no_cb"}){
        if(!choices.contains(key))continue;
        double best=-1.;json goal;
        for(const auto& candidate:choices.at(key).at("goals")){
            double value=0.;
            if(candidate[1].is_string()){
                const auto& site=w.at("provinces").at(candidate[1].get<std::string>());
                for(const auto& x:military_detail::object(site,"development"))if(x.is_number())value+=x.get<double>();
            }
            if(goal.is_null() || value>best || (value==best && candidate.dump()>goal.dump())){
                goal=candidate;best=value;
            }
        }
        return json::array({key,goal});
    }
    return nullptr;
}

int main()try{
    auto input=rules();
    input["map"]=read("data/scenarios/japan_1400/campaign_frontier.json");
    input["command"]="start";
    Simulation sim;
    auto opened=sim.request(input);
    check(opened.value("ok",false),"Frontier start");
    auto w=std::move(sim.request({{"command","save"}}).at("state"));
    const std::string human="JASH", emperor="JMNG";
    auto& provinces=w.at("provinces");
    const ProvinceOwners realms(provinces);
    bool met=false,hidden=false;
    for(const auto& [tag,c]:w.at("countries").items()){
        if(tag==human || tag=="Neutral" || realms.owned(tag).empty())continue;
        const bool baseline=diplomatic_knows(w,human,tag);
        met|=baseline;hidden|=!baseline;
        ContactScope scope(w,realms.entries());
        check(diplomatic_knows(w,human,tag)==baseline,"Indexed observer visibility");
        if(!baseline){
            // New discovery must be effective within the same planning pass.
            auto& observer=w.at("intelligence").at("observers").at(human);
            auto copy=observer;
            diplomatic_encounter(w,human,tag);
            if(!c.value("capital",std::string{}).empty() && provinces.contains(c.at("capital").get<std::string>()) &&
               province_owner(provinces.at(c.at("capital").get<std::string>()))==tag)
                check(diplomatic_knows(w,human,tag),"Encounter while indexed");
            observer=std::move(copy);
        }
    }
    check(met&&hidden,"Fixture includes revealed and hidden countries");
    check(ContactScope::owned(w,human)==nullptr,"Index expires with scope");
    check(military_summary(w,human)==military_summary(w,human,&realms.owned(human)),"Military census");
    const auto seat=w.at("countries").at(human).at("capital").get<std::string>();
    const auto& p=provinces.at(seat);
    check(construction_previews(w,input.at("economy_rules"),p,seat,human,input.at("construction_rules"))==
          construction_previews(w,input.at("economy_rules"),p,seat,human,input.at("construction_rules"),&realms.owned(human)),"Building trade totals");
    for(const auto& tag:{human,emperor}){
        for(const auto& kind:{"mercenary","ronin"}){
            const auto open=jp_service::pool_available(w,tag,kind);
            ContactScope scope(w,realms.entries());
            check(jp_service::pool_available(w,tag,kind)==open,"Regional hire rules");
        }
    }
    // Require a large coalition, equal-development ties and a valid/expired
    // pair of foreign claims. The shortcuts must pick the same title and goal.
    check(realms.owned(emperor).size()>=48,"Imperial fixture");
    auto& capital=provinces.at(w.at("countries").at(emperor).at("capital").get<std::string>());
    capital["claims"][human]={{"since_day",1},{"expires_day",200}};
    provinces.at(realms.owned(emperor).back())["claims"][human]={{"since_day",0},{"expires_day",1}};
    w["military"]["war_rules"]=read("data/content/casus_belli.json");
    military_detail::CapitalScope index(w);
    WarReview review;
    for(auto attacker:{"JASH","JUES","JM01","JJOS","JISS"}){
        if(!w.at("countries").contains(attacker))continue;
        for(auto defender:{"JMNG","JJOS","JASH"}){
            if(!w.at("countries").contains(defender) || std::string(attacker)==defender)continue;
            const auto full=military_war_options(w,attacker,defender);
            const auto ranked=military_war_options(w,attacker,defender,&review);
            check(preferred(w,full)==preferred(w,ranked),"Ranked war goal");
            if(std::string(attacker)==human && std::string(defender)==emperor)
                check(full.contains("conquest"),"Foreign claim retained");
        }
    }
    std::cout<<checks<<" planning checks passed\n";
    return 0;
}catch(const std::exception& e){std::cerr<<"FAIL after "<<checks<<" checks: "<<e.what()<<'\n';return 1;}

