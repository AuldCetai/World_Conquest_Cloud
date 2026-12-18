// Real campaign plus disposable occupation, ownership and production fixtures.
// Compile as a native C++20 test. No files are modified by this executable.
#include "native_test_support.hpp"
#include <cmath>

static void equal_result(const json& fast,const json& full,const std::string& path){
    if(fast==full)return;
    if(fast.is_number()&&full.is_number()&&std::abs(fast.get<double>()-full.get<double>())<1.e-8)return;
    if(fast.type()!=full.type() || fast.size()!=full.size() || !full.is_structured())
        throw std::runtime_error(path+" "+fast.dump().substr(0,120)+" != "+full.dump().substr(0,120));
    if(full.is_array())for(size_t i=0;i<full.size();++i)equal_result(fast.at(i),full.at(i),path);
    else for(const auto& [key,v]:full.items())equal_result(fast.at(key),v,path+"/"+key);
}

int main() try {
    auto input=rules();
    input["map"]=read("data/scenarios/japan_1400/campaign.json");
    input["command"]="start"; input["country"]="JJOS";
    wc::Simulation sim;
    check(sim.request(input).value("ok",false),"Start Korea");
    const auto full=sim.request({{"command","finance"}});
    auto live=sim.request({{"command","finance"},{"compact",true}});
    check(live.at("finance").at("counties").size()==8,"Eight county rows");
    live["finance"].erase("counties");
    equal_result(live.at("finance"),full.at("finance"),"compact");
    const auto saved=sim.request({{"command","save"}});
    auto world=saved.at("state");
    auto config=input.at("economy_rules");
    wc::economy_japan_buildings(config);
    wc::CountyAccounts accounts;
    int forecasts=0;
    auto compare=[&]{
        const auto detailed=wc::economy_snapshot(world,config,true);
        const auto fast=wc::economy_snapshot(world,config,true,&accounts);
        for(const auto key:{"owners","forecast","centres","candidates"})
            equal_result(fast.at(key),detailed.at(key),std::string(key)+std::to_string(forecasts));
        ++forecasts;
        return accounts.view("JJOS");
    };
    const auto initial=compare();
    int count=0; for(const auto& area:initial)count+=area.at("count").get<int>();
    check(count==295&&initial.at("Gyeonggi").at("count")==30,"Area census");
    check(compare()==initial && accounts.work.priced==0 && accounts.work.bases==0,"Idle refresh does not reprice");
    auto& p=world["provinces"]["JPN-000701"];
    const auto original=p;
    const auto frozen=world.at("economy").at("frozen");
    p["controller"]="JASH";
    auto taken=compare();
    check(accounts.work.priced==1 && accounts.work.reassigned==1 && !accounts.work.bases,"One captured province");
    check(taken["Gyeonggi"]["occupied"]==1 && taken["Gyeonggi"]["upkeep"]==initial["Gyeonggi"]["upkeep"] &&
          taken["Gyeonggi"]["gross"]<initial["Gyeonggi"]["gross"],"Owner keeps costs and loses production");
    for(const auto& [key,a]:initial.items())if(key!="Gyeonggi")check(a==taken.at(key),"Neighbor unaffected");
    wc::freeze_economy_ready(world,config,world.at("economy").at("month"),&accounts);
    check(world.at("economy").at("frozen")==frozen,"Mid-month preview did not repay or reprice");
    p["controller"]="JJOS";
    check(compare()==initial && accounts.work.priced==1,"Liberation");
    p["owner"]=p["controller"]="JASH";
    check(compare()["Gyeonggi"]["count"]==29 && accounts.view("JASH")["Gyeonggi"]["count"]==1,"Split ownership");
    p["owner"]=p["controller"]="Neutral";
    compare();
    check(accounts.view("JASH").empty(),"Neutralized province removed");
    p=original; check(compare()==initial,"Restored holding");
    p["urban"]=p.at("urban").get<int>()+1450; compare();
    check(accounts.work.priced==1 && !accounts.work.bases,"Population delta");
    p["weather_effects"]["production"]=.63;
    p["authority"]=31.; p["levy_production_multiplier"]=.85; compare();
    check(accounts.work.priced==1 && !accounts.work.bases,"Weather, levy, authority delta");
    p["road_upgrade"]=2;p["buildings"]["Farm"]=0;p["market_attraction_bonus"]=.2;compare();
    check(accounts.work.priced==1 && accounts.work.bases==1,"Construction refreshes one basis");
    p["market"]="dongnae"; compare(); check(accounts.work.reassigned==1,"Market reassignment");
    p=original;p["rural"]=0;wc::japan_record_vacancies(world,config,"JPN-000701");compare();compare();
    check(accounts.work.priced==0 && !accounts.work.bases,"Static labor shortage reused");
    p=original;p["buildings"]["Artificial Island"]=1;p["dutch_settlement"]={{"founded",true},{"deals",3}};compare();
    auto& tech=world["countries"]["JJOS"]["jp_tech_effects"];
    tech["trade_income_pct"]=15.; compare();
    check(!accounts.work.bases,"Trade policy does not reprice buildings");
    tech["agriculture_output_pct"]=8.; compare();
    check(accounts.work.bases==295,"Only changed technology owner");
    world["player_tag"]="JASH";compare();
    auto& capital=world["provinces"]["JPN-000697"];capital["controller"]="JASH";compare();
    check(accounts.work.reassigned==1,"AI market seat occupation");
    capital["controller"]="JJOS";compare();
    input["command"]="load";input["save"]=saved;
    check(sim.request(input).value("ok",false),"Real save restore");
    auto restored=sim.request({{"command","finance"},{"compact",true}});
    check(restored.at("finance").at("counties").size()==8,"Restore builds county book");
    check(sim.request({{"command","save"}}).at("state").at("economy").at("frozen")==frozen,"Frozen unchanged after load");
    input.erase("save"); input["command"]="start";input["country"]="JASH";
    check(sim.request(input).value("ok",false),"Switch country");
    check(!sim.request({{"command","finance"},{"compact",true}}).at("finance").contains("counties"),"No foreign accounts");
    input["map"]=read("data/scenarios/japan_1400/map.json");
    check(sim.request(input).value("ok",false),"Switch to old Japan chart");
    check(!sim.request({{"command","finance"},{"compact",true}}).at("finance").contains("counties"),"No stale regions");
    std::cout<<checks<<" checks and "<<forecasts<<" detailed-vs-aggregated forecasts passed\n";
    return 0;
} catch(const std::exception& e){std::cerr<<"After "<<checks<<" checks: "<<e.what()<<'\n';return 1;}
