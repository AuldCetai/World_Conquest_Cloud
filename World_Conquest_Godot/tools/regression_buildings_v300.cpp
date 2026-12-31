#include "../native/economy.hpp"
#include <fstream>
#include <iostream>
int main() try {
 using wc::json;using namespace wc::economy_detail;
 auto read=[](const char* path){std::ifstream f(path);return json::parse(f);};
 auto config=read("data/content/trade_type_1.json");wc::economy_japan_buildings(config);
 const auto terms=read("data/content/construction.json");
 auto world=read("data/scenarios/japan_1400/campaign_frontier.json");
 const auto coasts=read("data/scenarios/japan_1400/coastal_ports.json");
 for(const auto& id:coasts["coastal_provinces"])config["_harbor_sites"][id.get<std::string>()]=true;
 const auto fishing=read("data/scenarios/japan_1400/fishery_sites.json");
 for(const auto& id:fishing["fishery_sites"])config["_fishery_sites"][id.get<std::string>()]=true;
 const auto techs=read("data/content/japan_technologies.json");
 json all=json::array();for(const auto& t:techs["entries"]){all.push_back(t["id"]);config["_technology_names"][t["id"].get<std::string>()]=t["name_en"];}
 world["countries"]["AUDIT"]={{"technologies",all},{"treasury",10000}};
 json sites=read("data/scenarios/japan_1400/irrigation.json")["sites"];sites.update(read("data/regions/korea/irrigation.json")["sites"]);
 int checks=0;auto check=[&](bool ok,const char* why){if(!ok)throw std::runtime_error(why);++checks;};
 auto p=world["provinces"]["JPN-000992"];p["buildings"]=json::object();p["owner"]=p["controller"]="AUDIT";p["terrain"]="Plains";p["vegetation"]="Grassland";p["resource"]="wood";p["rural"]=20000;p["urban"]=10000;
 world["provinces"]["SITE"]=p;
 bool parity=true;
 for(const auto& [name,spec]:config["buildings"].items())for(const auto& known:{json::array(),all}){
  json a,b;
  for(const auto* tag:{"JMNG","JASH"}){auto local=p;local["owner"]=local["controller"]=tag;world["countries"][tag]["technologies"]=known;world["countries"][tag]["treasury"]=10000;world["provinces"]["SITE"]=local;auto result=wc::construction_check(world,config,"SITE",name,tag,terms);if(std::string(tag)=="JMNG")a=result;else b=result;}
  parity=parity&&(a==b);
 }
 check(parity,"Ming and Japanese clans must use identical research/site/construction rules");
 world["provinces"]["SITE"]=p;
 world["countries"]["AUDIT"]["technologies"]=json::array();
 auto locked=wc::construction_check(world,config,"SITE","Gunsmith","AUDIT",terms);
 check(!locked.value("ok",false)&&locked["message"]=="Research Matchlock Adoption first.","Advanced unlock must use real research name");
 check(wc::construction_check(world,config,"SITE","Smithy","AUDIT",terms).value("ok",false),"Basic workshop must retain its established starting availability");
 world["countries"]["AUDIT"]["technologies"]=all;
 auto shown=[&](const std::string& building){return wc::building_visibility(world,config,p,"SITE",building,config["buildings"][building],"AUDIT").value("visible",false);};
 check(!shown("River Dam")&&!shown("Irrigated Rice"),"Unsuitable river site must hide both waterworks");
 p["jp_irrigation_limit"]=4;check(shown("River Dam")&&!shown("Irrigated Rice"),"Paddies require a completed local dam");
 p["buildings"]["River Dam"]=1;check(shown("Irrigated Rice"),"Surveyed dam allows paddies");
 check(!shown("Lumber Camp")&&shown("Pasture"),"Vegetation and terrain rules apply");
 p["terrain"]="Tundra";check(!shown("Nitrary")&&!shown("Pasture"),"Tundra rejects Nitrary and Pasture");p["terrain"]="Plains";
 check(!shown("Fishery"),"Exploration connections do not make an inland fishery");
 p["owner"]="JASH";p["buildings"]={{"Gunsmith",2}};
 world["provinces"]["SITE"]=p;
 auto foreign=wc::construction_previews(world,config,p,"SITE","JMNG",terms);
 check(foreign["Gunsmith"]["visible"]==true&&foreign["Gunsmith"]["read_only"]==true&&!foreign["Gunsmith"]["can_build"].get<bool>()&&foreign["Gunsmith"]["built"]==2,"Foreign completed buildings remain visible and read only");
 check(foreign["Farm"]["visible"]==false,"Foreign unbuilt choices must be hidden");
 bool valid=true;int land=0,quotes=0;json counts=json::object();
 for(const auto& [id,original]:world["provinces"].items()){
  if(id=="SITE"||!habitable(original))continue;
  ++land;auto local=original;local["owner"]="AUDIT";
  local.erase("jp_irrigation_limit");if(sites.contains(id))local["jp_irrigation_limit"]=sites[id]["capacity"];
  for(const auto& [building,spec]:config["buildings"].items()){
   ++quotes;const auto view=wc::building_visibility(world,config,local,id,building,spec,"AUDIT");
   if(!view.value("visible",false))continue;
   counts[building]=counts.value(building,0)+1;
   if(building=="Fishery")valid&=config["_fishery_sites"].contains(id);
   if(building=="River Dam"||building=="Irrigated Rice")valid&=sites.contains(id);
   if(building=="Irrigated Rice")valid&=num(object(local,"buildings"),"River Dam")==1;
   if(building=="Pasture")valid&=str(local,"terrain","")=="Plains";
   if(building=="Nitrary")valid&=str(local,"terrain","")!="Tundra"&&str(local,"terrain","")!="Savanna"&&str(local,"terrain","")!="Savannah";
   if(building=="Lumber Camp")valid&=str(local,"vegetation","")=="Forest";
  }
 }
 check(valid&&land==12003,"All land province/site combinations must obey constraints");
 std::ofstream("reports/v300_building_site_audit.json")<<json({{"land_provinces",land},{"building_site_checks",quotes},{"eligible_sites_with_all_research",counts},{"failures",0}}).dump(2)<<"\n";
 std::cout<<checks<<" focused building checks passed; "<<quotes<<" site checks across "<<land<<" land provinces\n";return 0;
}catch(const std::exception& e){std::cerr<<e.what()<<"\n";return 1;}
