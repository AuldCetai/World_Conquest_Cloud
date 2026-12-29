#include "native_test_support.hpp"
int main()try{
 auto in=rules();in["command"]="start";in["japan_history"]=read("data/events/japan_timeline.json");in["campaign_options"]={{"world_events","historical"},{"formables","plausible"}};
 wc::Simulation sim;check(sim.request(in).value("ok",false),"Start merged campaign");auto w=sim.request({{"command","save"}})["state"];
 json er={{"historical_regions",in["japan_history"]["capital_regions"]},{"global_events",json::array({{{"id","random_test"},{"title","Fallback"},{"description","Test"},{"effect",{{"treasury",1}}}}})},{"historical_world_events",json::array()},{"secret_objectives",json::array()},{"player_events",json::array()}};
 check(!wc::campaign_options::random_world_events(w,er,"JASH"),"Japan has historical coverage");
 const auto capital=w["countries"]["JASH"]["capital"].get<std::string>();auto old=w["provinces"][capital]["region"];w["provinces"][capital]["region"]="Uncovered region";
 check(wc::campaign_options::random_world_events(w,er,"JASH"),"Uncovered capital falls back to Random");
 w["date"]={{"year",1405},{"month",1},{"day",1}};w["day"]=1827;w["events"]["last_anniversary"]=-1;w["events"]["pending"]=json::array();wc::campaign_events::advance(w,er,read("data/content/trade_goods.json")["prices"]);
 check(w["events"]["pending"].size()==1&&w["events"]["pending"][0]["id"]=="random_test","Actual scheduler emits fallback World Event");
 w["provinces"][capital]["region"]=old;w["events"]["pending"]=json::array();w["events"]["last_anniversary"]=-1;wc::campaign_events::advance(w,er,read("data/content/trade_goods.json")["prices"]);check(w["events"]["pending"].empty(),"Covered capital does not get fallback event");
 w["campaign_options"]["world_events"]="random";check(wc::campaign_options::random_world_events(w,er,"JASH"),"Explicit Random remains Random");
 w=sim.request({{"command","save"}})["state"];std::string id;
 for(const auto& item:w["military"]["armies"].items())if(wc::military_detail::str(item.value(),"owner")=="JASH"&&wc::military_detail::live(item.value())){id=item.key();break;}
 check(!id.empty(),"Own army fixture");auto& a=w["military"]["armies"][id];a["province"]=capital;
 std::string enemy;for(const auto& item:w["provinces"].items())if(wc::military_detail::land(item.value())&&wc::military_detail::str(item.value(),"owner")!="JASH"){enemy=item.key();break;}
 a["status"]="moving";a["movement"]={{"target",enemy},{"source",capital}};
 check(!wc::military_detail::reinforcement_transit(w,enemy,"JASH"),"Enemy destination is unsafe");
 w["provinces"][capital]["buildings"]["Barracks"]=10;
 auto queued=wc::military_queue_army_recruits(w,"JASH",id,{{"infantry",1}});if(!queued.value("ok",false))std::cerr<<queued.dump()<<"\n";
 check(queued.value("ok",false),"Recruit for army marching from friendly land toward hostile destination");
 check(w["countries"]["JASH"]["recruitment_queue"][0]["reinforce_army"]==id,"Order retains specific receiving army");
 check(w["countries"]["JASH"]["recruitment_queue"][0]["province"]==capital,"Nearest safe training site chosen");
 a["status"]="stationed";a.erase("movement");const auto initial=wc::military_detail::men(a);w["countries"]["JASH"]["treasury"]=10000;w["countries"]["JASH"]["manpower"]=10000;
 for(int i=0;i<15;++i){w["day"]=int(w["day"])+1;wc::military_tick(w,w["day"]);}
 check(wc::military_detail::men(w["military"]["armies"][id])>=initial+200,"Completed regiment joins the requested army");
 for(int i=0;i<5;++i)w["countries"]["JASH"]["recruitment_queue"].push_back({{"province",capital},{"unit","infantry"},{"remaining",1}});
 const auto q=w["countries"]["JASH"]["recruitment_queue"];
 check(!wc::military_queue_army_recruits(w,"JASH",id,{{"infantry",1}}).value("ok",false),"Full queue refuses extra order");
 check(w["countries"]["JASH"]["recruitment_queue"]==q,"Failed full-queue order preserves existing orders");
 std::cout<<checks<<" v296 native checks passed\n";return 0;
}catch(const std::exception& e){std::cerr<<"FAIL after "<<checks<<": "<<e.what()<<"\n";return 1;}
