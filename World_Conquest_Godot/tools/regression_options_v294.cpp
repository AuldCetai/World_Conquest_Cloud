#include "native_test_support.hpp"
int main()try{
 auto input=rules();input["command"]="start";input["campaign_options"]={{"world_events","historical"},{"formables","historical"}};
 wc::Simulation sim;auto started=sim.request(input);check(started.value("ok",false),"Start with explicit options");
 check(started["campaign_options"]==input["campaign_options"],"Snapshot exposes immutable campaign choices");
 auto saved=sim.request({{"command","save"}});auto w=saved["state"];const auto decisions=w["country_rules"]["decisions"];
 for(const auto mode:{"historical","plausible","all"}){
  w["campaign_options"]["formables"]=mode;
  for(const auto id:{"form_japan","form_ryukyu","form_philippines","form_china","form_shangri_la","form_luggnagg"}){
   const auto& d=decisions[id];const auto level=wc::campaign_options::rank(d["formation_category"]);
   check(wc::campaign_options::allows(w,d)==(level<=wc::campaign_options::rank(mode)),"Cumulative category gate");
  }
  check(wc::campaign_options::allows(w,decisions["expand_agent_corps"]),"Non-formation decisions unaffected");
 }
 auto bad=wc::json{{"world_events","maybe"}};bool rejected=false;try{wc::campaign_options::normalize(bad);}catch(const std::exception&){rejected=true;}check(rejected,"Invalid menu option rejected");
 // Covered Historical regions suppress the random pool; uncovered regions now
 // fall back (v296). Random retains the exact previous pool.
 auto events=wc::json{{"secret_objectives",wc::json::array()},{"player_events",wc::json::array()},{"global_events",wc::json::array({{{"id","random_test"},{"title","Harvest"},{"effect",{{"treasury",5}}}}})},{"historical_world_events",wc::json::array()}};
 events["historical_regions"]=wc::json::array({w["provinces"][w["countries"]["JASH"]["capital"].get<std::string>()]["region"]});
 w["day"]=1801;w["date"]={{"year",1405},{"month",1},{"day",1}};
 w["campaign_options"]["world_events"]="historical";wc::campaign_events::initialize(w,events,235);const auto treasury=w["countries"]["JASH"]["treasury"];
 wc::campaign_events::advance(w,events,input["goods_rules"]["prices"]);check(w["events"]["pending"].empty(),"Historical produces no random World Event");check(w["countries"]["JASH"]["treasury"]==treasury,"Historical applies no random world effects");
 w["campaign_options"]["world_events"]="random";wc::campaign_events::initialize(w,events,235);wc::campaign_events::advance(w,events,input["goods_rules"]["prices"]);
 check(w["events"]["pending"].size()==1&&w["events"]["pending"][0]["heading"]=="World Event","Random retains global World Event");check(w["countries"]["JASH"]["treasury"].get<double>()>treasury.get<double>(),"Random applies original global effect");
 // Exercise actual formation, not only the classification helper.
 w=saved["state"];w["campaign_options"]["formables"]="historical";
 for(auto& p:w["provinces"])if(wc::military_detail::national_land(p))p["owner"]="JASH";
 auto& c=w["countries"]["JASH"];c["treasury"]=10000;c["prestige"]=100;c["governed_territories"]=10000;
 auto before=w;check(!wc::actors::decision(w,input["content_rules"],"JASH","form_japan")["ok"]&&w==before,"Historical blocks direct Japan command atomically");
 w["campaign_options"]["formables"]="plausible";
 auto result=wc::actors::decision(w,input["content_rules"],"JASH","form_japan");check(result["ok"],"Plausible permits Japan with existing shogun/land prerequisites");
 check(c["name"]=="Japan"&&c["short_name"]=="Japan"&&c["formed_nation"]=="JAPN","Formation changes display identity");check(c["color"]==decisions["form_japan"]["formed_color"]&&c["formed_color"]==c["color"],"Formation changes map color");
 check(w["countries"].size()==before["countries"].size()&&w["player_tag"]=="JASH","Stable campaign IDs, diplomacy and owner keys retained");
 check(!wc::actors::decision_block(w,"JASH","form_japan").empty(),"Completed formable cannot be repeated");
 // Saved options override current setup choices. Additive old-save handling is explicit.
 auto load=input;load["command"]="load";load["campaign_options"]={{"world_events","random"},{"formables","all"}};load["save"]=saved;
 check(sim.request(load)["campaign_options"]==saved["state"]["campaign_options"],"Load uses saved choices, not menu");
 load["save"]["state"].erase("campaign_options");auto legacy=sim.request(load);check(legacy.value("ok",false)&&legacy["campaign_options"]==wc::campaign_options::normalize(wc::json::object()),"Legacy defaults preserve Random/Plausible");
 std::cout<<checks<<" v294 options/formation checks passed\n";return 0;
}catch(const std::exception& e){std::cerr<<"FAIL after "<<checks<<": "<<e.what()<<"\n";return 1;}
