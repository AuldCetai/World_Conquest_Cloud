// Standalone native check. Takes an optional pre-change state.json and never
// writes to the original. Build from the project root using optimized C++20.
#include "native_test_support.hpp"
#include <iostream>

static bool ordinary_json(const json& v) {
    if(v.is_binary()||v.is_discarded())return false;
    if(v.is_structured())for(const auto& item:v)if(!ordinary_json(item))return false;
    return true;
}
static json safe_save(wc::Simulation& sim) {
    auto saved=sim.request({{"command","save"}});
    check(ordinary_json(saved),"binary escaped save");
    check(saved.dump()==sim.save_text(),"engine save must exactly match native public save");
    return saved;
}
int main(int argc,char** argv) try {
    auto input=rules();
    input["map"]=read("data/scenarios/japan_1400/campaign.json");
    input["country"]="JJOS";input["command"]="start";
    input["japan_technologies_json"]=read("data/content/japan_technologies.json").dump();
    input["trade_roads"]=read("data/content/trade_road_routes.json");
    input["japan_events_json"]=read("data/events/japan_events_1400_1600.json").dump();
    input["event_rules"]=read("data/events/events.json");
    wc::Simulation sim;
    check(sim.request(input).value("ok",false),"campaign start");
    auto saved=safe_save(sim);
    const auto rows=saved.at("state").at("provinces");
    for(const auto& src:rows){
        auto row=src;
        wc::province_ram::pack(row);
        check(wc::province_ram::packed(row),"not packed");
        for(const auto* metric:{"battle","production","movement","supply","attrition","other"})
            check(wc::systems::effect(src,metric)==wc::systems::effect(row,metric),"weather read");
        wc::province_ram::pack(row);
        wc::province_ram::unpack(row);
        check(row.dump()==src.dump(),"roundtrip");
    }
    const std::string id="JPN-000697";
    auto sample=rows.at(id);
    sample["jp_population"]={{"month",19},{"carry",0.000123456789},{"event_delta",4}};
    sample["weather_effects"]["custom"]=23;
    sample["authority_breakdown"]["extra"]=33;
    sample["cores"]["custom"]={{"since_day",1},{"expires_day",200}};
    sample["buildings"]["Farm"]=1;
    auto packed=sample;
    wc::province_ram::pack(packed);
    check(wc::province_ram::population_carry(packed)==.000123456789,"fractional carry");
    for(auto* row:{&sample,&packed}){
        wc::jp_population::event_change(*row,19,11);
        (*row)["development_focus"]="Commerce";
        (*row)["authority_modifiers"].push_back({{"amount",-3},{"expires_day",800}});
        (*row)["claims"]["JASH"]={{"quality",3}};
        (*row)["rural"]=200;
        wc::refresh_social_status(*row);
        (*row)["rural"]=100;
    }
    wc::province_ram::unpack(packed);
    check(packed.dump()==sample.dump(),"events, custom fields, claim or social ledger changed");
    if(argc>1)saved=read(argv[1]);
    input["command"]="load";
    input["save_json"]=saved.dump();
    auto result=sim.request(input);
    check(result.value("ok",false),"load pre-change campaign");
    for(int i=0;i<10;++i){
        for(int e=0;e<30&&!result.at("events").empty();++e)
            result=sim.request({{"command","event"},{"option",0}});
        result=sim.request({{"command","advance"},{"days",7},{"compact_snapshot",true}});
        check(result.value("ok",false)&&ordinary_json(result),"advance or leaked snapshot");
        const auto inspect=sim.request({{"command","inspect"},{"province",id},{"building_previews",true}});
        check(inspect.value("ok",false)&&ordinary_json(inspect),"inspection");
        check(inspect["province"].contains("authority_breakdown")&&!inspect["province"].contains(wc::province_ram::marker),"missing detail");
    }
    for(auto cmd:{"finance","modifiers","society","snapshot"}){
        auto response=sim.request({{"command",cmd},{"scope","province"},{"id",id}});
        check(response.value("ok",false)&&ordinary_json(response),"binary leaked to UI");
    }
    auto after=safe_save(sim);
    input["save_json"]=after.dump();
    check(sim.request(input).value("ok",false),"second restore");
    auto next=safe_save(sim);
    check(next.at("state").at("day")==after.at("state").at("day"),"lost date");
    std::cout<<"PASS "<<checks<<" RAM checks, "<<rows.size()<<" provinces\n";
    return 0;
} catch(const std::exception& e){std::cerr<<"After "<<checks<<" checks: "<<e.what()<<'\n';return 1;}
