#include "native_test_support.hpp"
using namespace wc::military_detail;
int main()try{
 auto in=rules();in["command"]="start";wc::Simulation sim;check(sim.request(in).value("ok",false),"Start");auto w=sim.request({{"command","save"}})["state"];
 const std::string a="JASH",b="JKAM";
 w["terra_incognita"]=true;w["fog_of_war"]=true;
 for(const auto& tag:{a,b}){w["nation"]["subjects"].erase(tag);w["military"]["subjects"].erase(tag);wc::intelligence_update(w,tag);}
 check(wc::military_declare_war(w,a,b,"no_cb",json::array({"battles",nullptr}),json::array()).value("ok",false),"War fixture");w["military"]["wars"][pair(a,b)]["score"]=100.;
 auto p=w["provinces"].begin().value();p["owner"]="Neutral";p["controller"]="Neutral";p["neighbors"]=json::array();p["travel_neighbors"]=json::array();
 for(const auto& id:{"TEST_LAND","TEST_WATER","TEST_UNKNOWN","TEST_RECIPIENT"})w["provinces"][id]=p;
 w["provinces"]["TEST_WATER"]["water"]=true;w["provinces"]["TEST_WATER"]["continent"]="Sea Zone";
 for(const auto& tag:{a,b}){auto& s=w["intelligence"]["observers"][tag];s["known"]=s["visible"];}
 auto& source=w["intelligence"]["observers"][b];source["known"].push_back("TEST_LAND");source["known"].push_back("TEST_WATER");source["seen_owners"]["TEST_LAND"]="JHOS";source["seen_controllers"]["TEST_LAND"]="JHOS";
 w["intelligence"]["observers"][a]["known"].push_back("TEST_RECIPIENT");
 auto offer=wc::peace_empty_offer(a,b);check(offer["concessions"][b]["demand_maps"]==false,"Default off");offer["concessions"][b]["demand_maps"]=true;
 auto before=w;auto preview=wc::peace_preview(w,offer,false,true);check(preview.value("ok",false)&&preview["costs"][b]["demand_maps"]==10.,"Ten warscore");check(w==before,"Preview read only");
 auto bad=offer;bad["concessions"][b]["demand_maps"]="yes";check(!wc::peace_commit(w,bad,1,false,true).value("ok",true)&&w==before,"Invalid maps rejected atomically");
 check(wc::peace_detail::useful_maps(w,b,a),"AI identifies useful maps");
 auto settled=w;auto result=wc::peace_commit(settled,offer,1,false,true);if(!result.value("ok",false))throw std::runtime_error(result.dump());check(true,"Map treaty commits");
 const auto& target=settled["intelligence"]["observers"][a];auto known=wc::intelligence_detail::strings(target["known"]);
 check(known.count("TEST_LAND")&&known.count("TEST_WATER"),"Explored land and water transferred");check(known.count("TEST_RECIPIENT")&&!known.count("TEST_UNKNOWN"),"Own knowledge retained and unknown not leaked");
 check(target["seen_owners"]["TEST_LAND"]=="JHOS","Remembered owner copied without live ownership leak");check(target["visible"]==w["intelligence"]["observers"][a]["visible"],"Fog sight not transferred");
 check(wc::intelligence_explored(settled,"TEST_LAND",a)&&!wc::intelligence_detail::strings(target["visible"]).count("TEST_LAND"),"Charted locations remain fogged");
 wc::intelligence_update(settled,a);check(wc::intelligence_explored(settled,"TEST_LAND",a),"Knowledge persists next visibility refresh");
 auto bilateral=w;offer["concessions"][a]["demand_maps"]=true;wc::peace_detail::exchange_maps(bilateral,offer,a,b);
 check(wc::intelligence_explored(bilateral,"TEST_RECIPIENT",b)&&wc::intelligence_explored(bilateral,"TEST_LAND",a),"Bilateral map exchange");
 auto legacy=wc::peace_empty_offer(a,b);for(auto& t:legacy["concessions"])t.erase("demand_maps");check(wc::peace_preview(w,legacy,false,true).value("ok",false),"Older offers without new key accepted");
 std::cout<<"v276 native: "<<checks<<" checks passed\n";
}catch(const std::exception& e){std::cerr<<"FAIL "<<e.what()<<"\n";return 1;}
