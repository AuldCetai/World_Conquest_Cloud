#include "../native/army_supply_report.hpp"
#include <fstream>
#include <iostream>
int main() try {
 using wc::json;int checks=0;
 auto check=[&](bool ok,const char* why){if(!ok)throw std::runtime_error(why);++checks;};
 auto read=[](const char* path){std::ifstream f(path);return json::parse(f);};
 json c={{"merchant_population",1},{"agent_capacity",{{"merchant",1}}}};
 check(wc::trade_merchants::capacity(c)==1,"Base merchant available");
 c["merchant_population"]=90000000;check(wc::trade_merchants::capacity(c)==1,"Population never grants extra merchants");
 c["agent_capacity"]["merchant"]=3;check(wc::trade_merchants::capacity(c)==3,"Explicit Merchant capacity preserved");
 c["trade_routes_used"]=1;c["agent_summary"]["merchant"]["next_population"]=150000;
 wc::trade_merchants::update_summary(c,1);check(c["agent_summary"]["merchant"]["available"]==1&&!c["agent_summary"]["merchant"].contains("next_population"),"Shared assignments subtract from fixed capacity and obsolete threshold is removed");
 auto config=read("data/content/trade_type_1.json");wc::economy_japan_buildings(config);
 json p={{"owner","A"},{"controller","A"},{"habitable",true},{"terrain","Plains"},{"resource","iron"},{"name","Test valley"},{"rural",10000},{"urban",10000},{"buildings",{{"Mine",1},{"Nitrary",1},{"Pasture",1},{"Smithy",1}}}};
 c["treasury"]=10000;c["technologies"]=json::array();c["weapon_stock"]={0.,0.,0.};c["weapon_iron"]=20.;c["weapon_saltpeter"]=10.;c["weapon_horses"]=0.;
 json w={{"id","japan_1400"},{"countries",{{"A",c}}},{"provinces",{{"P",p}}},{"date",{{"year",1400},{"month",1}}},{"weapons_model_version",1},{"weapons_rules",read("data/content/army_supplies.json")}};
 w["provinces"]["P"]["buildings"]=json::object();
 auto terms=read("data/content/construction.json");check(wc::construction_check(w,config,"P","Nitrary","A",terms).value("ok",false),"Nitrary needs no research");
 bool exclusions=true;for(const char* terrain:{"Tundra","Savanna","Savannah"}){w["provinces"]["P"]["terrain"]=terrain;exclusions&=!wc::construction_check(w,config,"P","Nitrary","A",terms).value("ok",false);}check(exclusions,"Nitrary retains frozen/savanna exclusions");
 w["provinces"]["P"]=p;
 const auto before=w;auto view=wc::army_supplies::report(w,config,"A");
 check(w==before,"Supply report does not mutate stock or state");
 bool sums=true;for(const auto* good:{"iron","saltpeter","horses"}){double sum=0;for(const auto& row:view["sources"][good])sum+=row["amount"].get<double>();const std::string key=std::string(good)=="horses"?"horse_income":std::string(good)+"_income";sums&=std::abs(sum-view[key].get<double>())<1.e-9;}check(sums,"Every resource tooltip source sum equals displayed monthly input");
 check(view["sources"]["iron"][0]["base"]==2.&&std::abs(view["sources"]["iron"][0]["deposit_bonus"].get<double>()-.2)<1.e-9&&view["sources"]["iron"][0]["building_output"]==.01,"Iron source separates primary deposit, staffed bonus and Mine output");
 auto occupied=p;occupied["controller"]="B";w["provinces"]["OCCUPIED"]=occupied;
 check(wc::army_supplies::report(w,config,"A")["sources"]["iron"].size()==1,"Occupied producers omitted");
 wc::army_supplies::monthly(w,config);const auto& monthly=w["countries"]["A"]["army_supplies"];
 check(std::abs(monthly["iron_used"].get<double>()-1.6)<1.e-9&&monthly["weapons_created"]==80.,"Recorded Iron use matches actual monthly weapon manufacture");
 check(config["buildings"]["Nitrary"]["max_level"]==3&&config["buildings"]["Nitrary"]["upkeep"]==.5,"Nitrary price and cap retained");
 std::cout<<checks<<" v301 focused native checks passed\n";return 0;
}catch(const std::exception& e){std::cerr<<e.what()<<"\n";return 1;}
