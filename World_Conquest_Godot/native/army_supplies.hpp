#pragma once
#include <nlohmann/json.hpp>
#include <algorithm>
#include <cmath>
#include <map>
#include "japan_units.hpp"
#include "economy.hpp"
#include "resource_supply.hpp"
namespace wc::army_supplies {
using json=nlohmann::json;
inline double n(const json& j,const char* k,double d=0){auto i=j.find(k);return i!=j.end()&&i->is_number()?i->get<double>():d;}
inline const json& o(const json& j,const char* k){static const json empty=json::object();auto i=j.find(k);return i!=j.end()&&i->is_object()?*i:empty;}
inline void initialize(json& w,const json& rules,bool fresh=false){
 if(rules.empty())return;if(w.contains("weapons_model_version")&&w["weapons_model_version"]!=1)throw std::invalid_argument("Unsupported weapon model.");w["weapons_rules"]=rules;
 for(auto& c:w["countries"].items())if(c.key()!="Neutral"){
  if(!c.value().contains("weapon_stock")){double men=0;for(const auto& a:o(o(w,"military"),"armies"))if(a.value("owner",std::string{})==c.key())for(const auto& r:a.value("regiments",json::array()))men+=n(r,"men");c.value()["weapon_stock"]={men*.85,men*.15,0.};c.value()["weapon_iron"]=20.;c.value()["weapon_saltpeter"]=10.;c.value()["weapon_quality_target"]=1;c.value()["weapon_effectiveness"]=1.;}
  const auto& stock=c.value()["weapon_stock"];if(!stock.is_array()||stock.size()!=3)throw std::invalid_argument("Invalid weapon stock.");for(const auto& x:stock)if(!x.is_number()||!std::isfinite(x.get<double>())||x.get<double>()<0)throw std::invalid_argument("Invalid weapon stock quantity.");
 }
 const int revision=int(n(rules,"saltpeter_setup_revision",1));
 if(fresh||int(n(w,"saltpeter_setup_revision",0))<revision){
  const auto main=rules.value("saltpeter_main",json::array());
  if(!w.contains("weapon_resource_overrides"))w["weapon_resource_overrides"]=json::object();
  for(auto& [id,p]:w["provinces"].items())if(p.contains("resource_before_saltpeter")&&std::find(main.begin(),main.end(),id)==main.end()){
   if(p.value("resource",std::string{})=="saltpeter")p["resource"]=p["resource_before_saltpeter"];
   p.erase("resource_before_saltpeter");p["saltpeter_value"]=.005;w["weapon_resource_overrides"][id]=p.value("resource",std::string{});
  }
  for(const auto& id:main)if(w["provinces"].contains(id.get<std::string>())){auto& p=w["provinces"][id.get<std::string>()];if(p.value("owner",std::string{})=="Neutral")continue;if(p.value("resource",std::string{})!="saltpeter")p["resource_before_saltpeter"]=p.value("resource",std::string{});p["resource"]="saltpeter";p["saltpeter_value"]=1.5;w["weapon_resource_overrides"][id.get<std::string>()]="saltpeter";}
  w["saltpeter_setup_revision"]=revision;
  if(!fresh&&w.contains("log"))w["log"].push_back("Saltpeter production updated to the installed historical regional distribution.");
 }
 // Remove legacy trace deposits on both new campaigns and existing saves.
 for(auto& p:w["provinces"]) {
  if(p.value("resource",std::string{})=="saltpeter")p["saltpeter_value"]=n(p,"saltpeter_value",1.5);
  else p.erase("saltpeter_value");
 }
 for(auto& c:w["countries"].items())if(c.key()!="Neutral") {
  if(!c.value().contains("weapon_horses"))c.value()["weapon_horses"]=0.;
  if(!c.value()["weapon_horses"].is_number()||!std::isfinite(c.value()["weapon_horses"].get<double>())||n(c.value(),"weapon_horses")<0)throw std::invalid_argument("Invalid horse reserve.");
 }
 w["supply_rules_version"]=2;
 if(!w.contains("weapon_resource_overrides"))w["weapon_resource_overrides"]=json::object();
 for(const auto& id:rules.value("saltpeter_main",json::array()))if(w["provinces"].contains(id.get<std::string>())){const auto& p=w["provinces"][id.get<std::string>()];if(p.contains("resource_before_saltpeter"))w["weapon_resource_overrides"][id.get<std::string>()]=p.value("resource",std::string{});}
 w["weapons_model_version"]=1;
}
inline void monthly(json& w,const json& economy=json::object()){
 if(!w.contains("weapons_model_version"))return;
 const auto& rules=o(w,"weapons_rules");
 const int stamp=int(n(o(w,"date"),"year"))*12+int(n(o(w,"date"),"month"));if(int(n(w,"weapons_last_month",-1))==stamp)return;w["weapons_last_month"]=stamp;
 struct Row{double iron=0,salt=0,horses=0,smith=0,armory=0,guns=0,men=0,gunmen=0,effective_smith=0,effective_armory=0,effective_guns=0;};std::map<std::string,Row> rows;
 for(const auto& p:w["provinces"]){const auto owner=p.value("owner",std::string{});if(p.value("controller",owner)!=owner||p.value("water",false)||p.value("impassable",false))continue;auto& r=rows[owner];const auto& b=o(p,"buildings");const auto labor=economy.empty()?json::object():wc::labor_used(p,economy);
  auto staffing=[&](const char* name){const auto& spec=o(o(economy,"buildings"),name);const auto kind=spec.value("workforce",std::string("urban"));const double needed=n(labor,kind.c_str());return n(spec,"workers")>0&&needed>0?std::min(1.,wc::workforce_available(p,kind)/needed):1.;};
  r.effective_smith+=n(b,"Smithy")*staffing("Smithy");r.effective_armory+=n(b,"Armory")*staffing("Armory")+2*n(b,"Master Armory")*staffing("Master Armory");r.effective_guns+=n(b,"Gunsmith")*staffing("Gunsmith")+n(b,"Cannon Foundry")*staffing("Cannon Foundry");
  const auto supply=resource_supply::monthly(p,economy);r.iron+=supply.iron;r.salt+=supply.saltpeter;r.horses+=supply.horses;r.smith+=n(b,"Smithy");r.armory+=n(b,"Armory")+2*n(b,"Master Armory");r.guns+=n(b,"Gunsmith")+n(b,"Cannon Foundry");}
 for(const auto& a:o(o(w,"military"),"armies")){auto& r=rows[a.value("owner",std::string{})];for(const auto& unit:a.value("regiments",json::array())){const auto men=n(unit,"men");r.men+=men;const auto type=unit.value("unit",std::string{});if(japan_units::firearm(type)||japan_units::battery(type))r.gunmen+=men;}}
 for(auto& item:w["countries"].items()){auto& c=item.value();if(!c.contains("weapon_stock"))continue;const auto& r=rows[item.key()];auto& stock=c["weapon_stock"];
  c["weapon_horses"]=n(c,"weapon_horses")+r.horses;c["weapon_iron"]=n(c,"weapon_iron")+r.iron;c["weapon_saltpeter"]=n(c,"weapon_saltpeter")+r.salt;
  if(item.key()!=w.value("player_tag",std::string{}))c["weapon_quality_target"]=(r.armory>=3||r.guns>=2)?2:1;
  const int desired=std::clamp(int(n(c,"weapon_quality_target",1)),0,2);const int grade=desired==2&&(r.armory>=3||r.guns>=2||n(c,"value_weapon_quality")>0)?2:desired>0&&(r.armory+r.guns)>0?1:0;
  const double potential=(r.effective_smith*n(rules,"output_per_smithy",80)+r.effective_armory*n(rules,"output_per_armory",120)+r.effective_guns*100)*(1.+n(o(c,"idea_effects"),"weapon_output"));const double metal=std::max(.0001,n(rules,"iron_per_weapon",.02))*(grade+1);const double made=std::min(potential,n(c,"weapon_iron")/metal);
  c["weapon_iron"]=std::max(0.,n(c,"weapon_iron")-made*metal);stock[grade]=stock[grade].get<double>()+made;
  const double losses=std::max(0.,n(c,"military_losses")-n(c,"weapon_previous_losses"));c["weapon_previous_losses"]=n(c,"military_losses");double wear=r.men*std::clamp(n(rules,"monthly_wear",.005),0.,1.)+losses*.8;
  for(auto& q:stock){double amount=q.get<double>(),lost=std::min(amount,wear);q=amount-lost;wear-=lost;}
  const double ammo_need=r.gunmen*std::max(0.,n(rules,"saltpeter_per_gunpowder_soldier",.003)),ammo_used=std::min(ammo_need,n(c,"weapon_saltpeter"));c["weapon_saltpeter"]=std::max(0.,n(c,"weapon_saltpeter")-ammo_used);
  double used=0,quality=0;json mix=json::array({0.,0.,0.});for(int i=2;i>=0;--i){const double amount=std::min(stock[i].get<double>(),std::max(0.,r.men-used));mix[i]=amount;used+=amount;quality+=amount*(.9+i*.1);}
  const double coverage=r.men>0?std::min(1.,used/r.men):1.,q=used>0?quality/used:1.,ammo=ammo_need>0?ammo_used/ammo_need:1.;
  c["weapon_ammo_ratio"]=ammo;c["weapon_effectiveness"]=std::clamp((.25+.75*coverage)*q,.2,1.15);
  c["army_supplies"]={{"men",r.men},{"horse_income",r.horses},{"horse_reserve",c["weapon_horses"]},{"iron_income",r.iron},{"saltpeter_income",r.salt},{"saltpeter_demand",ammo_need},{"weapons_created",made},{"iron_used",made*metal},{"saltpeter_used",ammo_used},{"weapon_wear",r.men*std::clamp(n(rules,"monthly_wear",.005),0.,1.)+losses*.8},{"smithies",r.smith},{"armories",r.armory},{"gun_workshops",r.guns},{"coverage",coverage},{"effectiveness",c["weapon_effectiveness"]},{"quality_mix",mix},{"grade",grade},{"reserve",std::max(0.,stock[0].get<double>()+stock[1].get<double>()+stock[2].get<double>()-r.men)}};
 }
}
} // namespace wc::army_supplies
