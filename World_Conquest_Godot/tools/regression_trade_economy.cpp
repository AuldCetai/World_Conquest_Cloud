#include "native_test_support.hpp"
#include <chrono>
using namespace wc;
using namespace wc::economy_detail;

int main() try {
 auto config=read("data/content/trade_type_1.json");
 json model={{"format","value-economy-1"},{"month",0},{"rules",config["rules"]},{"buildings",config["buildings"]},
  {"nations",json::object()},{"regions",json::object()},{"provinces",json::object()},{"routes",json::object()},{"player_tag","A"}};
 for(const std::string tag:{"A","B","C"})model["nations"][tag]={{"treasury",1000.}};
 for(const std::string region:{"S","T","U"})model["regions"][region]={{"player_controlled",true}};
 int i=0;for(const std::string region:{"S","T","U"})model["provinces"][region]={{"owner",std::string(1,'A'+i++)},{"region",region},{"urban",3000},{"rural",200000},{"buildings",{{"Farm",200},{"Market",10}}}};
 auto route=[](const std::string& target,double share){return json{{"source","S"},{"target",target},{"share",share},{"direction_bonus",.25},{"transport_cost",0.},{"risk",0.},{"blocked",false},{"merchant_owner","A"},{"merchant_capacity",1},{"road_bonus_rate",0.}};};
 model["routes"]["S>T"]=route("T",100);
 const auto original=economy_forecast(model);
 model["routes"]["S>T"]["road_bonus_rate"]=.05;
 const auto paved=economy_forecast(model);
 check(num(paved["routes"]["S>T"],"profit")>num(original["routes"]["S>T"],"profit"),"paving adds actual positive source profit");
 check(std::abs(num(paved["routes"]["S>T"],"road_bonus_income")-num(original["routes"]["S>T"],"profit")*.05)<.011,"5% scales profit, not returned export principal");
 check(num(paved["income"],"A")>num(original["income"],"A"),"road bonus reaches source owner income");
 model["routes"]["S>T"]["risk"]=.5;
 const auto loss=economy_forecast(model);
 check(num(loss["routes"]["S>T"],"profit")<0&&num(loss["routes"]["S>T"],"road_bonus_income")==0,"negative route profit remains a real loss with no fabricated bonus");
 check(num(loss["income"],"A")<num(original["regions"]["S"],"net"),"negative trade reduces owner income");
 model["routes"]["S>T"]=route("T",50);model["routes"]["S>U"]=route("U",50);
 const auto scarce=economy_forecast(model);
 check(scarce["merchant_usage"]["A"]==1&&flag(scarce["routes"]["S>U"],"merchant_limited"),"one merchant permits one active manual route");
 for(auto& row:model["routes"])row["merchant_capacity"]=2;
 check(economy_forecast(model)["merchant_usage"]["A"]==2,"two merchants permit two partial routes");
 for(auto& region:model["regions"])region["player_controlled"]=false;
 for(auto& row:model["routes"])row["merchant_capacity"]=1;
 check(economy_forecast(model)["merchant_usage"]["A"]==1,"automatic routing uses the same merchant limit");

 json world={{"id","fixture"},{"player_tag","A"},{"day",1},{"countries",json::object()},{"provinces",json::object()},
  {"market_centres",{{"S","p"},{"T","q"},{"U","r"}}},{"actors",{{"tasks",json::object()}}}};
 i=0;for(const std::string region:{"S","T","U"}) {
  const std::string tag(1,'A'+i),pid(1,'p'+i++);
  world["countries"][tag]={{"treasury",1000.},{"merchant_population",149999},{"agent_capacity",{{"merchant",1}}},{"budget",{{"taxation",50},{"army_maintenance",0},{"cultural",0},{"diplomatic",0}}}};
  world["provinces"][pid]={{"owner",tag},{"controller",tag},{"habitable",true},{"market",region},{"x",double(i*10)},{"y",0.},
    {"urban",3000},{"rural",200000},{"buildings",{{"Farm",200},{"Market",10}}},{"development",{{"Agriculture",0},{"Commerce",0},{"Infrastructure",0}}},{"economy_seeded",true}};
 }
 seed_economy(world,config);
 config["_trade_roads"]={{"map_id","fixture"},{"has_physical_roads",true},{"market_centres",world["market_centres"]},
   {"routes",{{"S|T",{{"available",true},{"total_length",10.},{"province_lengths",{{"p",2.},{"q",8.}}}}}}}};
 check(num(trade_road_bonus(world,config,"S","T","p","q"),"road_bonus_rate")==0,"no paved sections means zero bonus");
 world["provinces"]["p"]["development"]["Agriculture"]=6;
 auto infrastructure=trade_road_bonus(world,config,"S","T","p","q");
 check(std::abs(num(infrastructure,"road_paved_fraction")-.2)<1e-12&&std::abs(num(infrastructure,"road_bonus_rate")-.018)<1e-12,"weighted physical length gives 20% paving and 1.8% income bonus");
 world["provinces"]["q"]["development"]["Infrastructure"]=6;
 check(num(trade_road_bonus(world,config,"S","T","p","q"),"road_bonus_rate")==.05,"all paved physical sections gives 5%");
 check(!flag(trade_road_bonus(world,config,"S","T","r","q"),"road_available"),"moved market centre cannot reuse a stale physical route");
 check(economy_set_trade_preferences(world,"S","A",true,{{"T",100}},config)["ok"],"manual single route fits one merchant");
 auto before=world;
 check(!flag(economy_set_trade_preferences(world,"S","A",true,{{"T",50},{"U",50}},config),"ok")&&world==before,"overcapacity policy rejects atomically");
 auto report=economy_snapshot(world,config,true);
 check(report["candidates"].contains("S>U")&&!flag(report["candidates"]["S>U"],"active"),"inactive selectable destination has a real candidate forecast");
 check(report["candidates"]["S>U"].contains("forecast_player_profit")&&report["candidates"]["S>U"].contains("road_bonus_rate"),"inactive forecast exposes player income and road provenance");
 economy_refresh_trade_route_usage(world,config);
 check(world["countries"]["A"]["trade_routes_used"]==1,"country usage matches the actual engine allocation");
 world["actors"]["tasks"]["busy"]={{"owner","A"},{"role","merchant"}};
 economy_refresh_trade_route_usage(world,config,false);
 check(world["countries"]["A"]["trade_routes_used"]==0,"merchant task removes the same route slot without overspending");
 world["actors"]["tasks"]=json::object();world["countries"]["A"]["merchant_population"]=150000;
 check(flag(economy_set_trade_preferences(world,"S","A",true,{{"T",50},{"U",50}},config),"ok"),"population threshold creates the second usable route slot");
 auto legacy=world;legacy["countries"]["A"]["merchant_population"]=149999;
 check(economy_snapshot(legacy,config)["forecast"]["merchant_usage"]["A"]==1&&legacy["economy"]["preferences"]["S"]["shares"].size()==2,"legacy overcommitted policy is preserved but cannot create extra active routes");
 check(flag(economy_set_trade_preferences(world,"S","A",true,json::object(),config),"ok"),"empty manual shares deactivate all outbound routes");
 economy_refresh_trade_route_usage(world,config);check(world["countries"]["A"]["trade_routes_used"]==0,"manual all-off releases merchant reservations");
 world["economy_routes"]={{"S>T",route("T",100)}};
 world["economy_routes"]["S>T"]["direction_bonus"]=.4;
 check(flag(economy_set_trade_preferences(world,"S","A",true,{{"T",100}},config),"ok"),"explicit imported route accepts effective manual share changes");
 report=economy_snapshot(world,config,true);
 check(!report["candidates"].contains("S>U")&&num(report["candidates"]["S>T"],"direction_bonus")==.4,"fixed imported links expose no phantom destination and preserve factor overrides");
 auto zero_config=config;zero_config.erase("_trade_roads");
 auto baseline=world,paved_world=world;
 settle_economy(baseline,zero_config,1);settle_economy(paved_world,config,1);
 check(num(paved_world["countries"]["A"],"treasury")>num(baseline["countries"]["A"],"treasury"),"bonus reaches the actual frozen monthly treasury settlement");
 const auto treasury=paved_world["countries"]["A"]["treasury"];
 settle_economy(paved_world,config,1);check(paved_world["countries"]["A"]["treasury"]==treasury,"frozen monthly income cannot be paid twice");
 auto negative=world;negative["economy_routes"]["S>T"]["risk"]=.9;
 const auto negative_report=economy_snapshot(negative,config);
 check(num(negative_report["owners"]["A"],"trade")<0&&num(negative_report["owners"]["A"],"cost")>num(negative_report["owners"]["A"],"upkeep"),"negative trade is an expense, not erased by max(0,trade)");
 auto automatic=world;automatic.erase("economy_routes");automatic["economy"]["preferences"]=json::object();
 economy_refresh_trade_route_usage(automatic,config);
 const auto default_signature=economy_trade_usage_signature(automatic);
 automatic["economy"]["preferences"]["S"]={{"owner","A"},{"manual",false},{"shares",json::object()}};
 check(economy_trade_usage_signature(automatic)==default_signature,"persisting the same automatic default never invalidates daily trade selection");
 automatic["countries"]["A"]["merchant_population"]=10000000;
 economy_refresh_trade_route_usage(automatic,config);
 const auto ample_signature=economy_trade_usage_signature(automatic);
 automatic["countries"]["A"]["merchant_population"]=9000000;
 check(economy_trade_usage_signature(automatic)==ample_signature,"unused excess merchant slots do not require a whole-world income report");
 automatic["countries"]["NOSEAT"]={{"merchant_population",300000},{"agent_capacity",{{"merchant",1}}}};
 automatic["actors"]["tasks"]["offgraph"]={{"owner","NOSEAT"},{"role","merchant"}};
 check(economy_trade_usage_signature(automatic)==ample_signature,"off-network country tasks never invalidate unrelated trade routes");
 auto no_money=automatic;no_money["provinces"]["p"]["buildings"]=json::object();
 economy_refresh_trade_route_usage(no_money,config);
 const auto empty_signature=economy_trade_usage_signature(no_money);
 no_money["actors"]["tasks"]["empty_source"]={{"owner","A"},{"role","merchant"}};
 check(no_money["countries"]["A"]["trade_routes_used"]==0&&economy_trade_usage_signature(no_money)==empty_signature,"unfunded sources reserve no merchants and ignore irrelevant free-slot changes");
 const auto start=std::chrono::steady_clock::now();
 for(int n=0;n<1000;++n)economy_refresh_trade_route_usage(world,config,false);
 std::cout<<"PASS "<<checks<<" trade economics checks; 1000 cached usage checks "<<std::chrono::duration<double,std::milli>(std::chrono::steady_clock::now()-start).count()<<" ms\n";
 return 0;
}catch(const std::exception& e){std::cerr<<"FAIL after "<<checks<<": "<<e.what()<<'\n';return 1;}
