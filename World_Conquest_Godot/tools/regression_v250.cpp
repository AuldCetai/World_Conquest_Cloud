#include "native_test_support.hpp"
using namespace wc::military_detail;
int main()try{
 auto cfg=rules();cfg["command"]="start";wc::Simulation sim;
 auto restricted=cfg;
 restricted["map"]["countries"]["JASH"]["playable"]=false;
 check(!sim.request(restricted).at("ok"),"campaign start respects a scenario's unplayable flag even on an inhabited country");
 check(sim.request(cfg).at("ok"),"v250 starts");auto w=sim.request({{"command","save"}})["state"];const auto cap=capital(w,"JASH");
 check(!w["countries"]["JASH"]["estates"]["crown"].contains("wealth")&&!w["countries"]["JASH"]["estates"]["crown"].contains("embellishment"),"Crown starts without private accounts");
 auto legacy=w;legacy["world_systems"].erase("estate_accounts_model");auto& c=legacy["countries"]["JASH"];c["estates"]["crown"]["wealth"]=80.;c["estates"]["crown"]["embellishment"]=40.;double treasury=c["treasury"];legacy["provinces"][cap]["unrest"]=-12.;
 auto input=cfg;input["command"]="load";input["save"]={{"format","world-conquest-godot-1"},{"state",legacy}};auto r=sim.request(input);if(!r.at("ok"))std::cerr<<r.dump()<<'\n';check(r.at("ok"),"legacy negative unrest and Crown accounts load with explicit upgrade");auto upgraded=sim.request({{"command","save"}})["state"];
 check(upgraded["provinces"][cap]["unrest"]==0.,"loaded unrest floors at zero");check(upgraded["countries"]["JASH"]["treasury"]==treasury+80.,"former Crown wealth returned to treasury once");check(!upgraded["countries"]["JASH"]["estates"]["crown"].contains("wealth"),"Crown wealth removed on upgrade");
 input["save"]["state"]=upgraded;check(sim.request(input).at("ok"),"upgraded save reloads");check(sim.request({{"command","save"}})["state"]["countries"]["JASH"]["treasury"]==treasury+80.,"reload does not pay twice");
 auto owned=w;owned["provinces"][cap]["unrest"]=-2.;owned["day"]=2;wc::nation_daily_ready(owned,cfg["nation_rules"],2);check(owned["provinces"][cap]["unrest"].get<double>()>=0.,"daily reductions cannot create negative unrest");check(wc::nation_detail::cultural_unrest(w["countries"]["JASH"],{{w["countries"]["JASH"]["primary_culture"].get<std::string>(),100.}})<0.,"legitimate unrest-reducing modifiers retained");
 auto estates=w;auto& e=estates["countries"]["JASH"];e["treasury"]=10000.;e["prestige"]=100.;auto before=estates;
 check(!wc::systems::estate_action(estates,"JASH","estates:crown","audit").at("ok")&&estates==before,"Crown audit rejects atomically");check(!wc::systems::estate_action(estates,"JASH","estates:crown","levy").at("ok")&&estates==before,"Crown levy rejects atomically");
 check(wc::systems::estate_action(estates,"JASH","estates:crown","gift").at("ok")&&!e["estates"]["crown"].contains("embellishment"),"Crown gift changes loyalty without embellishment");check(wc::systems::estate_action(estates,"JASH","","diet").at("ok")&&!e["estates"]["crown"].contains("embellishment"),"diet leaves Crown accounts absent");check(e["estates"]["nobility"].contains("embellishment"),"other estate accounts retained");
 wc::systems::estate_weights(e);check(!e["estate_diversion_weights"].contains("estates:crown"),"Crown excluded from income diversion");wc::systems::settle_estates(estates,"JASH",{{"estate_diversion",10.}});check(!e["estates"]["crown"].contains("wealth"),"monthly settlement cannot recreate Crown wealth");
 auto isolated=e;for(auto& x:isolated["estates"].items()){x.value()["loyalty"]=10.;if(x.key()!="crown")x.value()["wealth"]=0.;}isolated["foreign_estates"]=json::object();isolated["estates"]["crown"]["wealth"]=10000.;check(wc::systems::rebel_regiments(isolated,2)==2,"old Crown wealth cannot finance rebellion");
 // Native combat fixtures used by the UI lifecycle test; no scenario geometry edits.
 auto battle=w;battle["developer"]["reveal_map"]=true;battle["developer"]["accept_player_peace"]=true;
 auto declaration=wc::military_declare_war(battle,"JASH","JHOS","no_cb",json(),json::array());check(declaration.at("ok"),"fixture war declares through native action");
 battle["military"]["armies"]=json::object();auto a=create(battle,"JASH",cap,"infantry",14),b=create(battle,"JHOS",cap,"infantry",14);fight(battle,cap,{a,b});check(battle["military"]["battles"][cap]["status"]=="active","native active battle fixture");
 auto save=[&](const std::string& path,const json& state){std::ofstream(path)<<json({{"format","world-conquest-godot-1"},{"state",state}}).dump();};save("reports/v250_active_fixture.wcport",battle);
 auto resolved=battle;for(auto& regiment:resolved["military"]["armies"][b]["regiments"]){regiment["men"]=0;regiment["morale"]=0.;}resolved["day"]=resolved["day"].get<int>()+1;resolved["military"]["current_day"]=resolved["day"];fight(resolved,cap,{a,b});check(resolved["military"]["battles"][cap]["status"]=="resolved","native battle resolution fixture");save("reports/v250_resolved_fixture.wcport",resolved);
 std::cout<<"PASS "<<checks<<" focused v250 native checks\n";return 0;
}catch(const std::exception& e){std::cerr<<"FAIL after "<<checks<<": "<<e.what()<<'\n';return 1;}
