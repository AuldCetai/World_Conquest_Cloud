#include "native_test_support.hpp"
#include <cmath>
int main()try{
 using namespace wc::military_detail;
 auto in=rules();in["command"]="start";wc::Simulation sim;check(sim.request(in).value("ok",false),"Initialize isolated campaign");
 auto w=sim.request({{"command","save"}}).at("state");const std::string tag="JASH",enemy="JUES";const auto home=capital(w,tag);
 std::vector<std::string> ids{home};for(const auto& [id,p]:w["provinces"].items())if(id!=home&&land(p)&&ids.size()<4)ids.push_back(id);
 w["day"]=20;w["military"]["current_day"]=20;w["military"]["armies"]=json::object();w["military"]["wars"]=json::object();w["military"]["relations"]=json::object();w["military"]["declarations"]=json::object();w["nation"]["subjects"]=json::object();w["military"]["subjects"]=json::object();w["impress_area_until"]=json::object();
 w["military"]["wars"][pair(tag,enemy)]={{"a",tag},{"b",enemy},{"active",true},{"start_day",20},{"score",90.}};w["military"]["relations"][pair(tag,enemy)]["status"]="war";
 for(int i=0;i<4;++i){auto& p=w["provinces"][ids[i]];p["area"]="ORDER_TEST";p["owner"]=tag;p["controller"]=tag;p["rural"]=(i+1)*1000;p["urban"]=100;p["impassable"]=false;p["water"]=false;}
 const auto a=create(w,tag,home,"infantry",2),b=create(w,tag,home,"infantry",1);
 auto& armies=w["military"]["armies"];armies[a]["regiments"][0]["men"]=50;armies[a]["regiments"][1]["men"]=150;armies[b]["regiments"][0]["men"]=100;for(auto& x:armies)update(x);
 auto before=w;auto q=wc::mobilization::impress_plan(w,tag,home);check(q["ok"]&&q["missing"]==300&&w==before,"Read-only quote all stationary armies");
 auto result=wc::mobilization::raise(w,tag,home,true);check(result["ok"]&&result["recruits"]==300,"All Peasant regiments refill");
 for(const auto& id:ids)check(result["population_taken"][id]==75,"Equal recruits from unequal provincial populations");
 check(!wc::mobilization::raise(w,tag,home,true).value("ok",false),"Five-year Area cooldown preserved");
 auto moving=before;moving["military"]["armies"][a]["status"]="moving";moving["military"]["armies"][a]["movement"]={{"source",home},{"target",ids[1]}};
 check(wc::mobilization::impress_plan(moving,tag,home)["missing"]==100,"Moving army excluded while stationary formation remains eligible");moving["military"]["armies"].erase(b);check(!wc::mobilization::impress_plan(moving,tag,home).value("ok",false),"Only moving armies cannot impress");
 auto depleted=before;depleted["provinces"][ids[0]]["rural"]=2;auto scarce=wc::mobilization::raise(depleted,tag,home,true);int taken=0;for(const auto& n:scarce["population_taken"])taken+=n.get<int>();check(scarce.value("ok",false)&&taken==300&&depleted["provinces"][ids[0]]["rural"]==0,"Equal shares redistribute exhausted sources without negative population");
 auto merged=before;merged["military"]["armies"][a]["regiments"][0]["ronin_company"]="contract";auto untouched=merged;check(!wc::military_merge(merged,tag,{a,b}).value("ok",false)&&merged==untouched,"Contracted company cannot merge atomically");
 auto split=before;auto split_result=wc::military_split(split,tag,a,{{"infantry",1}});check(split_result.value("ok",false)&&men(split["military"]["armies"][a])+men(split["military"]["armies"][split_result["army_id"].get<std::string>()])==200,"Split preserves troops");
 auto trapped=before;auto& ar=trapped["military"]["armies"][a];ar["status"]="engaged";trapped["provinces"][home]["travel_neighbors"]=json::array();ar.erase("movement");int mp=number(trapped["countries"][tag],"manpower");check(wc::military_retreat(trapped,tag,a).value("ok",false)&&!live(ar)&&number(trapped["countries"][tag],"manpower")==mp+20,"Impossible voluntary retreat disbands and returns exactly ten percent");
 auto peace=before;auto offer=wc::peace_empty_offer(tag,enemy);offer["concessions"][enemy]["vassalization"]=true;check(wc::peace_preview(peace,offer).value("ok",false),"Independent defeated nation can be vassalized");
 auto short_war=wc::peace_preview(peace,offer);peace["day"]=380;peace["military"]["current_day"]=380;auto long_war=wc::peace_preview(peace,offer);check(long_war["acceptance_budget"].get<double>()>short_war["acceptance_budget"].get<double>()&&long_war["duration_desire"]==6.,"Longer war increases peace desire");
 peace["nation"]["subjects"][enemy]={{"overlord",tag},{"kind","vassal"}};check(!wc::peace_preview(peace,offer).value("ok",false),"Existing vassal cannot be vassalized");peace["nation"]["subjects"].erase(enemy);
 offer["concessions"][enemy]["tributary"]=true;check(!wc::peace_preview(peace,offer).value("ok",false),"Conflicting subject terms rejected");offer["concessions"][enemy]["tributary"]=false;
 auto commit=wc::peace_commit(peace,offer,1,true,true);check(commit.value("ok",false)&&peace["nation"]["subjects"][enemy]["overlord"]==tag&&peace["nation"]["subjects"][enemy]["kind"]=="vassal","Vassalization commits through shared subject system");
 // Actual player road command, including record()/finance refresh and snapshot.
 const auto state=sim.request({{"command","save"}})["state"];std::string road;
 for(const auto& [id,p]:state["provinces"].items())if(wc::japan_roads::quote(state,tag,id).value("can_upgrade",false)){road=id;break;}
 check(!road.empty(),"Real affordable connected road found");auto quote=sim.request({{"command","road_quote"},{"province",road}});const auto gold=sim.request({{"command","snapshot"}})["countries"][tag]["treasury"].get<double>();
 auto bought=sim.request({{"command","upgrade_road"},{"province",road},{"level",quote["next_level"]}});const auto after=sim.request({{"command","snapshot"}})["countries"][tag]["treasury"].get<double>();
 check(bought.value("ok",false)&&std::abs(gold-after-quote["cost"].get<double>())<1.e-7&&quote["cost"].get<double>()>0,"Road purchase deducts quoted gold in full simulation and public snapshot");
 auto repeat=sim.request({{"command","upgrade_road"},{"province",road},{"level",quote["next_level"]}});check(!repeat.value("ok",false)&&sim.request({{"command","snapshot"}})["countries"][tag]["treasury"]==after,"Duplicate road order neither upgrades nor charges");
 auto battle=in;battle["command"]="battle_simulate";battle["province"]=home;battle["days"]=1;battle["sides"]=json::array({{{"units",{{"infantry",20}}}},{{"units",{{"infantry",1}}}}});auto report=wc::battle_simulator::run(battle);check(report.value("ok",false)&&report["battle"].contains("overrun")&&report["summary"][1]["survivors"]==0,"Overrun disbands formation through shared battle resolver");
 check(report["summary"][1]["returned_manpower"]==20&&report["summary"][1]["losses"]==180,"Overrun returns ten percent and records only true losses");
 std::cout<<checks<<" orders/peace v302 checks passed\n";return 0;
}catch(const std::exception& e){std::cerr<<"FAIL after "<<checks<<": "<<e.what()<<"\n";return 1;}
