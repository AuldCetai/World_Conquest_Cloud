#include "native_test_support.hpp"
#include <chrono>
namespace md=wc::military_detail;

static void campaign(const std::string& map,const std::string& tag) {
    auto in=rules();
    in["command"]="start";in["country"]=tag;
    in["map"]=read("data/scenarios/"+map+"/map.json");
    in["japan_technologies_json"]=read("data/content/japan_technologies.json").dump();
    in["regional_technologies"]=read("data/content/regional_technologies.json");
    in["regional_coasts"]=read("data/content/regional_coasts.json");
    wc::Simulation sim;
    auto view=sim.request(in);
    check(view.at("ok"),"Maintained campaign starts");
    const auto first=sim.request({{"command","save"}}).at("state");
    check(first.at("provinces").size()==in.at("map").at("provinces").size(),"Province IDs preserved");
    check(first.value("regional_model_version",0)==1,"Explicit regional model stamp");
    check(!first.contains("jp_house"),"No Japanese household system injected");
    auto study=sim.request({{"command","japan_research"}});
    check(study.at("ok") && study.at("entries").size()==120,"Full research and innovation catalogue");
    check(sim.request({{"command","research"},{"technology","JP_MIL_01"},{"sponsor","clan"}}).at("ok"),"Research selection uses shared command");
    const auto& roster=view.at("military").at("unit_roster");
    check(roster.size()==20,"Twenty regional units; Dutch settlement type is hidden");
    bool generic=false;
    for(const auto& row:roster)if(row.at("id")=="infantry")generic=row.at("name")=="Infantry";
    check(generic,"Region-neutral unit names");
    check(!md::unit_available(first,tag,"dutch_musketeers"),"Dutch island troops stay Japan-specific");
    const auto capital=first.at("countries").at(tag).at("capital").get<std::string>();
    check(wc::japan_roads::quote(first,tag,capital).at("ok"),"Road upgrade quote available");
    check(sim.request({{"command","maritime"}}).at("ok"),"Maritime command available outside Japan");
    auto port_world=first;
    port_world["countries"][tag]["treasury"]=5000.;
    port_world["provinces"][capital]["buildings"]["Harbor"]=1;
    auto port_rules=in.at("economy_rules");wc::economy_japan_buildings(port_rules);
    port_rules["_harbor_sites"]={{capital,true}};
    check(wc::jp_maritime::hire(port_world,tag,port_rules).at("ok"),"Admiral can be hired");
    const auto officers=wc::jp_maritime::officers(port_world,tag);
    check(!officers.empty(),"Admiral remains a tracked person");
    check(wc::jp_maritime::order(port_world,tag,port_rules,{{"action","post"},{"province",capital},{"person",*officers.begin()},{"mission","fishing"}}).at("ok"),"Port assignment works");
    check(wc::jp_maritime::totals(port_world,port_rules,tag).dues>0.,"Port assignment actually earns receipts");
    port_world["provinces"][capital]["controller"]="Neutral";
    check(wc::jp_maritime::totals(port_world,port_rules,tag).dues==0.,"Occupation removes port benefits");
    const auto started=std::chrono::steady_clock::now();
    int loops=0;
    while(view.value("day",0)<34 && loops++<80){
        view=sim.request({{"command","advance"},{"days",1},{"compact_snapshot",true}});
        if(!view.at("events").empty())view=sim.request({{"command","event"},{"option",0}});
        check(view.at("ok"),"Daily simulation completes");
    }
    check(view.at("day").get<int>()>=34,"Monthly census crossed");
    const auto saved=sim.request({{"command","save"}});
    const auto& state=saved.at("state");
    check(state.at("provinces").at(capital).contains("jp_population"),"Monthly population report exists");
    const auto& research=state.at("countries").at(tag).at("jp_research");
    double research_total=research.at("points").get<double>();
    for(const auto& points:research.at("progress"))research_total+=points.get<double>();
    check(research_total>0.,"Monthly research accrues or is invested");
    check(view.at("settlement_development").contains(capital),"Visible development reaches map adapter");
    auto load=in;load["command"]="load";load["save"]=saved;
    wc::Simulation restored;
    const auto loaded=restored.request(load);
    check(loaded.at("ok"),"Expanded campaign reloads");
    const auto after=restored.request({{"command","save"}}).at("state");
    check(after.at("provinces").at(capital).at("urban")==state.at("provinces").at(capital).at("urban"),"Reload preserves residents");
    auto legacy=saved;legacy["state"].erase("regional_model_version");
    load["save"]=legacy;const auto log_size=legacy["state"]["log"].size();
    check(restored.request(load).at("ok"),"Older save receives explicit regional upgrade");
    auto upgraded=restored.request({{"command","save"}});
    check(upgraded["state"]["regional_model_version"]==1 && upgraded["state"]["log"].size()==log_size+1,"Upgrade logs once and stamps model");
    // Independent small battlefield uses this map's feature policy, no Japan IDs.
    json battle={{"id",map},{"battle_rules",read("data/content/battle_rules.json")},{"day",1},
                 {"military",{{"initial_armies_seeded",true},{"ai_war_enabled",false}}}};
    for(const auto id:{"field","left","right"})battle["provinces"][id]={{"id",id},{"name",id},{"owner","Neutral"},{"controller","Neutral"},
        {"habitable",true},{"water",false},{"terrain","Plains"},{"vegetation","Grassland"},{"buildings",json::object()},
        {"development",{{"Agriculture",1},{"Commerce",1},{"Infrastructure",1}}},{"neighbors",json::array()},{"x",0},{"y",0}};
    battle["countries"]["A"]={{"capital","left"}};battle["countries"]["B"]={{"capital","right"}};
    wc::military_initialize(battle);
    battle["military"]["relations"]["A|B"]={{"status","war"}};
    battle["military"]["wars"]["A|B"]={{"a","A"},{"b","B"},{"active",true},{"attacker","A"},{"defender","B"}};
    md::create(battle,"A","field","infantry",3);md::create(battle,"B","field","infantry",3);
    md::fight(battle,"field",{"army-1","army-2"});
    check(battle["military"]["battles"]["field"].value("combat_mode",std::string{})=="japan_phases","Shared phased battle resolver activated");
    std::cout<<map<<" 33+ daily steps ms "<<std::chrono::duration<double,std::milli>(std::chrono::steady_clock::now()-started).count()<<std::endl;
}
int main(){try{campaign("world_1400","AUST");campaign("north_america","AZTE");std::cout<<"PASS "<<checks<<" regional checks\n";}catch(const std::exception& e){std::cerr<<"FAIL "<<e.what()<<"\n";return 1;}}
