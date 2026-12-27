#include "native_test_support.hpp"
bool near(double a,double b){return std::abs(a-b)<.00001;}
int main()try{
 using namespace wc::military_detail;
 json site={{"name","Field"},{"owner","B"},{"controller","B"},{"habitable",true},{"water",false},{"impassable",false},{"terrain","Plains"},{"vegetation","Grassland"},{"urban",1000},{"rural",9000},{"x",100},{"y",100},{"neighbors",json::array()},{"development",{{"Agriculture",2.},{"Commerce",2.},{"Infrastructure",2.}}},{"buildings",json::object()}};
 json input={{"map",{{"id","japan_1400"},{"provinces",{{"P",site}}}}},{"province","P"},{"battle_rules",read("data/content/battle_rules.json")},{"world_systems_rules",read("data/content/world_systems.json")},{"seed",283},{"days",4},{"sides",json::array({{{"units",{{"infantry",14},{"artillery",2}}}},{{"units",{{"infantry",14},{"artillery",2}}},{"technologies",json::array({"JP_MIL_04","JP_MIL_06"})}}})}};
 auto report=wc::battle_simulator::run(input);
 check(report["ok"],"Shared simulator resolves daily combat");
 const auto& b=report["battle"];
 check(b["sides"][0]["front"].size()==9&&b["sides"][1]["front"].size()==11,"Independent frontages 9 and 11; military 4 and 6 add one centre each");
 check(b["sides"][1]["center_width"]==7,"Flanks remain two slots; advanced centre seven");
 check(b["phase_length"]==1&&b["phase_day"]==1,"Exactly one phase per day");
 check(b["history"].size()==4,"Exactly one exchange recorded per day");
 int i=0;std::set<std::string> times;
 for(const auto& row:b["history"]){check(row["round"]==(i++%2?"Shock":"Fire"),"Fire and Shock alternate every day");const auto time=str(row,"time_of_day");check(time=="Morning"||time=="Noon"||time=="Dusk","Every exchange has a valid random time");times.insert(time);check(number(row,"time_roll")>=1&&number(row,"time_roll")<=10,"Time uses recorded D10 draw");}
 check(times.size()>1,"Time varies within seeded four-day battle");
 check(wc::battle_simulator::run(input)==report,"Seeded results and artwork time are deterministic");
 input["days"]=1;input["sides"][1]["technologies"]=json::array({"JP_MIL_04"});
 check(wc::battle_simulator::run(input)["battle"]["sides"][1]["front"].size()==10,"First width technology yields ten slots");
 input["days"]=180;input["sides"][0]["morale"]=20;input["sides"][1]["morale"]=100;
 auto ended=wc::battle_simulator::run(input);
 check(ended["status"]=="resolved"&&!ended["battle_history"].empty(),"Completed battles persist in declaration history");
 const auto log=ended["battle_history"].begin().value();
 check(log["province"]=="P"&&log.contains("attacker_won")&&log.contains("warscore_change"),"Result stores location, victor and actual warscore delta");
 check(number(log,"attacker_losses")==number(ended["summary"][0],"losses")&&number(log,"defender_losses")==number(ended["summary"][1],"losses"),"War history casualties include combat and pursuit without double counting");
 check(number(log["attacker_breakdown"],"LEFT")==number(log,"attacker_losses")&&number(log["defender_breakdown"],"RGHT")==number(log,"defender_losses"),"Per-tag casualty breakdown matches totals");
 json w={{"id","japan_1400"},{"player_tag","A"},{"day",1},{"width",1000},{"height",800},{"date",{{"year",1400},{"month",1},{"day",1}}},{"world_systems",json::object()},{"world_systems_rules",read("data/content/world_systems.json")},{"log",json::array()},{"military",{{"initial_armies_seeded",true},{"armies",json::object()},{"relations",json::object()}}},{"nation",{{"subjects",{{"A",{{"overlord","B"},{"kind","vassal"}}}}},{"receipts",json::object()}}}};
 for(const auto tag:{"A","B"})w["countries"][tag]={{"capital",tag==std::string("A")?"P":"Q"},{"treasury",10000.},{"governed_development",tag==std::string("A")?50.:30.},{"last_economy_report",{{"income",0.}}},{"technologies",json::array()},{"recruitment_queue",json::array()}};
 for(const auto id:{"P","Q","R"}){auto p=site;p["owner"]=p["controller"]=id==std::string("Q")?"B":"A";p["neighbors"]=json::array();w["provinces"][id]=p;}
 w["provinces"]["P"]["neighbors"]=json::array({"Q","R"});w["provinces"]["R"]["neighbors"]=json::array({"P"});w["provinces"]["Q"]["neighbors"]=json::array({"P"});
 const auto nr=read("data/content/nation_systems.json");
 check(near(wc::nation_liberty_desire(w,"A")["value"],50.),"Exactly 50 percent remains loyal");
 check(wc::nation_tribute_ready(w,nr,"A",1,100.)>0.,"Loyal subject pays tribute");
 check(!route(w,"P","Q","A").empty(),"Loyal subject can assist abroad");
 w["countries"]["A"]["governed_development"]=50.01;
 check(disloyal_subject(w,"A"),"Strictly over 50 percent becomes disloyal");
 const auto money=w["countries"]["A"]["treasury"];
 check(near(wc::nation_tribute_ready(w,nr,"A",2,100.),0.)&&w["countries"]["A"]["treasury"]==money,"Disloyal vassal withholds tribute without debit");
 check(route(w,"P","Q","A").empty()&&!route(w,"P","R","A").empty(),"Disloyal troops cannot leave homeland but can defend it");
 w["nation"]["subjects"]["A"]["kind"]="tributary";
 check(near(wc::nation_tribute_ready(w,nr,"A",3,100.),0.),"Disloyal tributary also withholds payment");
 check(wc::japan_units::find("light_infantry")==nullptr,"Light Infantry and regional aliases no longer recruitable");
 wc::military_initialize(w);auto army=create(w,"A","P","infantry",2);auto& reg=w["military"]["armies"][army]["regiments"][0];reg["unit"]="light_infantry";reg["men"]=123;const auto identity=reg["regiment_id"];w["military"].erase("light_infantry_retired");w["countries"]["A"]["recruitment_queue"]=json::array({{{"unit","light_infantry"},{"training_days",7},{"remaining",1}}});
 wc::military_initialize(w);check(reg["unit"]=="infantry"&&reg["men"]==123&&reg["regiment_id"]==identity,"Legacy retirement retains men and stable regiment identity");check(w["countries"]["A"]["recruitment_queue"][0]["unit"]=="infantry"&&w["countries"]["A"]["recruitment_queue"][0]["training_days"]==7,"Queued legacy training converts without resetting progress");
 auto p=site;p["owner"]="A";p["demographics"]={{"social_profile",{{"elite_share",.015},{"nomad_share",.1}}}};wc::refresh_social_status(p);const auto counts=p["demographics"]["social_counts"];int total=0;for(const auto& count:counts)total+=count.get<int>();check(total==10000&&number(counts,"Urban")<1000,"Exclusive census preserves total while separating Elite and Nomads");
 // Monthly training applies only completed, controlled levels, once per receipt.
 w["nation"]["subjects"]=json::object();wc::nation_initialize(w,nr);
 w["countries"]["A"]["tradition"]=10.;w["provinces"]["P"]["buildings"]["Training Ground"]=2;w["provinces"]["R"]["buildings"]["Training Ground"]=4;w["provinces"]["R"]["controller"]="B";
 auto monthly=wc::nation_monthly(w,nr,"A",10);
 check(monthly["ok"]&&near(w["countries"]["A"]["training_ground_tradition"],.02)&&near(w["countries"]["A"]["tradition"],9.52),"Controlled Training Grounds add 0.01 tradition per level alongside existing decay");
 wc::nation_monthly(w,nr,"A",10);check(near(w["countries"]["A"]["tradition"],9.52),"Monthly tradition settlement is idempotent");
 check(wc::japan_units::capacity("Training Ground")==0&&read("data/content/trade_type_1.json")["japan_buildings"]["Training Ground"]["army_capacity"]==0,"Training Grounds repurposed from force limit to tradition");
 json battle_world=w;battle_world["day"]=1;battle_world["battle_rules"]=read("data/content/battle_rules.json");battle_world["military"]["battles"]=json::object();battle_world["military"]["armies"]=json::object();battle_world["military"]["battle_history"]=json::object();battle_world["military"]["rng_state"]=283;
 battle_world["countries"]["C"]=battle_world["countries"]["A"];battle_world["countries"]["C"]["capital"]="R";
 battle_world["provinces"]["Q"]["owner"]=battle_world["provinces"]["Q"]["controller"]="B";
 std::vector<std::string> keys;
 for(const auto tag:{"A","C","B"}){auto key=create(battle_world,tag,"Q","infantry",tag==std::string("B")?3:2);keys.push_back(key);if(tag==std::string("B"))for(auto& r:battle_world["military"]["armies"][key]["regiments"])r["morale"]=.15;}
 for(const auto tag:{"A","C"}){auto key=pair(tag,"B");battle_world["military"]["relations"][key]={{"status","war"}};battle_world["military"]["wars"][key]={{"a",std::min(std::string(tag),std::string("B"))},{"b",std::max(std::string(tag),std::string("B"))},{"declaration_id","W"},{"active",true},{"battle_score",0.},{"casualties",{{"A",0},{"B",0},{"C",0}}}};}
 fight(battle_world,"Q",keys);auto saved=json::parse(battle_world.dump());validate_battle_formations(saved);check(true,"Active daily deployment round-trips through save validation");
 saved["military"]["battles"]["Q"]["phase_length"]=3;validate_battle_formations(saved);check(true,"Previous three-day battle saves remain accepted");
 for(int day=2;day<100&&str(battle_world["military"]["battles"]["Q"],"status")!="resolved";++day){battle_world["day"]=day;battle_world["military"]["current_day"]=day;fight(battle_world,"Q",keys);}
 check(str(battle_world["military"]["battles"]["Q"],"status")=="resolved","Multi-tag battle resolves");
 const auto result=battle_world["military"]["battle_history"]["W"].begin().value();
 check(result["attacker_breakdown"].contains("A")&&result["attacker_breakdown"].contains("C")&&result["defender_breakdown"].contains("B"),"All allied participants retained in battle casualty tooltips");
 check(number(result,"attacker_losses")==number(result["attacker_breakdown"],"A")+number(result["attacker_breakdown"],"C"),"Multi-tag casualties reconcile exactly");
 const auto history=battle_world["military"]["battle_history"];archive_battle_result(battle_world,battle_world["military"]["battles"]["Q"]);check(history==battle_world["military"]["battle_history"],"Repeated completion does not duplicate or change battle history");
 battle_world["military"]["battles"]=json::object();check(battle_world["military"]["battle_history"]==history,"History survives replacing current province battle");
 input["defended"]=false;auto neutral_battle=wc::battle_simulator::run(input);const auto neutral_report=neutral_battle["battle_history"].begin().value();
 check(number(neutral_report,"attacker_losses")>0&&number(neutral_report,"defender_losses")>0,"Neutral-ground contact still separates attacker and defender casualties");
 std::cout<<"v283: "<<checks<<" focused checks passed\n";
 return 0;
}catch(const std::exception& e){std::cerr<<"FAIL after "<<checks<<": "<<e.what()<<"\n";return 1;}
