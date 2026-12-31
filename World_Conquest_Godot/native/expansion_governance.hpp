#pragma once
#include "actors.hpp"
#include "ming.hpp"
namespace wc::expansion {
using systems::json;using systems::obj;using systems::num;using systems::text;
inline const json& rules(const json& w){return obj(obj(w,"country_rules"),"mandate");}
inline bool coastal(const json& w,const json& p){if(!state_finance::land(p)||p.value("impassable",false)||!p.value("habitable",true))return false;for(const auto& n:military_detail::array(p,"neighbors"))if(obj(obj(w,"provinces"),n.get<std::string>()).value("water",false))return true;return false;}
inline void seed(json& w,const json& config){
 w["expansion_model_version"]=1;
 for(auto& [id,p]:w["provinces"].items()){
  p["coastal"]=(!config.value("_physical_coasts",false)&&coastal(w,p))||obj(config,"_harbor_sites").contains(id);
  // A surveyed southern landing is a building lot. Only the authored
  // trading ports have a working harbor at the campaign start.
  // An unclaimed shoreline is a construction site, not a free port.
  const bool neutral_start=w.contains("southern_expansion_version") && text(p,"owner")=="Neutral";
  if(!neutral_start&&p["coastal"]==true&&text(p,"region_pack")!="southern"){p["buildings"]["Harbor"]=std::max(1,int(num(obj(p,"buildings"),"Harbor")));people::add(p["building_order"],"Harbor");}
 }
 if(ming::realm(w,ming::throne))w["mandate_state"]={{"holder",ming::throne},{"value",50.},{"reforms",0},{"last_month",-1},{"tributary_provinces",json::object()}};
}
inline std::string fishing_block(const json& w,const std::string& tag,const std::string& sea){
 const auto& c=obj(obj(w,"countries"),tag);if(text(obj(c,"reforms"),"1")!="fishing_mechanism"||text(c,"government_type")!="tribal")return "Requires Fishing mechanism, a tier-one Kamchatkan tribal reform.";
 if(obj(w,"fishing_expeditions").contains(tag))return "An expedition is already at sea.";
 const auto& p=obj(obj(w,"provinces"),sea);if(!p.value("water",false)||!intelligence_explored(w,sea,tag))return "Choose an explored neighbouring sea zone.";
 bool adjacent=false;for(const auto& n:military_detail::array(p,"neighbors")){const auto& shore=obj(obj(w,"provinces"),n.get<std::string>());if(text(shore,"owner")==tag&&text(shore,"controller",tag)==tag)adjacent=true;}
 if(!adjacent)return "Requires a controlled coast bordering this sea zone.";
 if(num(c,"treasury")<state_finance::price(w,tag,5))return "Requires 5 gold.";return "";
}
inline json fish(json& w,const std::string& tag,const std::string& sea){const auto why=fishing_block(w,tag,sea);if(!why.empty())return systems::result(false,why);auto& c=w["countries"][tag];c["treasury"]=state_finance::money(num(c,"treasury")-state_finance::price(w,tag,5));w["fishing_expeditions"][tag]={{"sea",sea},{"start_day",w["day"]},{"end_day",int(num(w,"day"))+90}};return systems::result(true,"Fishing expedition commissioned for 90 days.");}
inline void daily(json& w){
 if(!w.contains("fishing_expeditions"))return;
 for(auto it=w["fishing_expeditions"].begin();it!=w["fishing_expeditions"].end();){if(num(w,"day")<num(it.value(),"end_day")){++it;continue;}auto& c=w["countries"][it.key()];const int reward=int(people::random(w)*3);
  if(reward==0)c["treasury"]=state_finance::money(num(c,"treasury")+20.+int(people::random(w)*21));
  else if(reward==1)systems::reputation(w,it.key(),5.,0.);
  else c["stability"]=std::min(100.,num(c,"stability")+3.);
  state_finance::log(w,it.key(),reward==0?"Fishing expedition returned with valuable catches (20-40 gold).":reward==1?"Fishing expedition returned with prestige (+5).":"Fishing expedition secured coastal livelihoods (+3 stability).");it=w["fishing_expeditions"].erase(it);
 }
}
inline void growth_reserves(json& w,int month,const json& economy_config){
 if(num(w,"last_growth_reserves_month",-1)>=month)return;w["last_growth_reserves_month"]=month;
 // The census just grew: use its new limit, not last month's full reserve.
 // Recalculate in one pass, without a country-by-province nested scan.
 std::map<std::string,int> capacities;
 for(const auto& p:w["provinces"]){const auto tag=text(p,"owner");if(tag!="Neutral"&&text(p,"controller",tag)==tag&&state_finance::land(p)&&text(p,"resource")!="none")capacities[tag]+=manpower::population_capacity(p,w["countries"][tag]);}
 for(auto& [tag,c]:w["countries"].items())if(tag!="Neutral")c["manpower_capacity"]=capacities[tag];
 for(auto& [tag,c]:w["countries"].items()){if(tag=="Neutral")continue;c["growth_manpower_last_month"]=0;}
 for(auto& [id,p]:w["provinces"].items()){const auto tag=text(p,"owner");if(tag=="Neutral"||!obj(w,"countries").contains(tag))continue;auto& c=w["countries"][tag];
  json report;const auto it=p.find("jp_population");if(it==p.end())continue;report=it->is_binary()?json::from_msgpack(it->get_binary()):*it;
  if(num(report,"month",-1)!=month||num(report,"manpower_month",-1)==month||num(report,"natural")<=0)continue;
  const double credit=num(c,"growth_manpower_credit")+num(report,"natural")*manpower::conscription_rate(c)*std::clamp(num(p,"authority")/100.,0.,1.);
  const int room=std::max(0,int(num(c,"manpower_capacity")-num(c,"manpower")));
  const double local_rate=manpower::conscription_rate(c)*std::clamp(num(p,"authority")/100.,0.,1.);
  int gain=std::min({std::max(0,int(std::floor(room/(1.+local_rate)))),int(credit),int(num(p,"rural"))});
  const int before=manpower::population_capacity(p,c);
  while(gain>0&&num(c,"manpower")+gain>num(c,"manpower_capacity")-before+int(std::floor((num(p,"urban")+num(p,"rural")-gain)*local_rate)))--gain;
  c["growth_manpower_credit"]=credit-std::floor(credit);c["manpower"]=int(num(c,"manpower"))+gain;c["growth_manpower_last_month"]=int(num(c,"growth_manpower_last_month"))+gain;
  p["rural"]=int(num(p,"rural"))-gain;
  // The census vacancy receipt predates the transfer into national reserves.
  // Reconcile existing jobs and reservations with the remaining residents.
  if(gain>0)japan_record_vacancies(p,economy_config,id,w);
  c["manpower_capacity"]=int(num(c,"manpower_capacity"))-before+manpower::population_capacity(p,c);refresh_social_status(p);report["manpower_month"]=month;report["gross_natural"]=report["natural"];report["natural"]=int(num(report,"natural"))-gain;report["manpower_diverted"]=gain;p["jp_population"]=report;if(province_ram::packed(p))province_ram::pack_report(p["jp_population"]);
 }
}
#include "ming_council.inc.hpp"
#include "ming_reserves.inc.hpp"

// Read-only projection, requested by the court UI; ordinary snapshots retain the
// last settlement and do not scan provinces. The monthly settlement uses this
// same calculation, so opening a tooltip cannot consume tributary growth.
inline json mandate_projection(const json& w){
 const auto& m=obj(w,"mandate_state");const auto holder=text(m,"holder");const auto& c=obj(obj(w,"countries"),holder);
 const auto ruler=text(obj(c,"household_people"),"ruler");const double legitimacy=num(obj(obj(obj(w,"people"),"records"),ruler),"legitimacy");
 double authority=0;int count=0;for(const auto& p:obj(w,"provinces"))if(text(p,"owner")==holder&&state_finance::land(p)){authority+=num(p,"authority");++count;}
 json parts={{"Legitimate emperor",legitimacy>=75?.25+(legitimacy-75)*.01:-.25},{"Effective provincial Authority",count&&authority/count>=60?(authority/count-50)*.01:0.},{"Loyal tributaries",0.},{"Growing tributaries",0.}};
 for(const auto& [tag,s]:obj(obj(w,"nation"),"subjects").items())if(text(s,"overlord")==holder&&text(s,"kind")=="tributary"){
  const auto& subject=obj(obj(w,"countries"),tag);
  if(commissions::internal(w,tag)){
   if(num(subject,"governed_territories")<=0)continue;
   const double pressure=num(military_detail::subject_liberty(w,tag),"value");
   const auto& seat=obj(obj(w,"provinces"),text(subject,"capital"));
   const bool challenged=pressure>50. || (!seat.empty() && military_detail::controller(seat)!=tag);
   const char* cause=challenged?"Withholding or occupied districts":"Provincial cooperation";
   parts[cause]=num(parts,cause)+(challenged?-.035:pressure<=35?.035:.015);
   if(commissions::crisis(w,tag))parts["Jingnan succession struggle"]=-.15;
   continue;
  }
  if(military_detail::opinion(w,tag,holder)>=50)parts["Loyal tributaries"]=num(parts,"Loyal tributaries")+.05;
  const int size=int(num(subject,"governed_territories")),old=int(num(obj(m,"tributary_provinces"),tag,size));if(size>old)parts["Growing tributaries"]=num(parts,"Growing tributaries")+.1*(size-old);
 }
 int lost_wall=0;std::set<std::string> keys;
 for(const auto& id:rules(w).value("great_wall_key_provinces",json::array()))if(id.is_string())keys.insert(id.get<std::string>());
 for(const auto& id:keys){const auto& p=obj(obj(w,"provinces"),id);if(p.empty())continue;const auto controller=military_detail::controller(p);
  if(controller!=holder&&!nation_subject_of(w,controller,holder))++lost_wall;
 }
 parts["Great Wall key provinces"]=-.05*lost_wall;
 double gain=0;for(const auto& n:parts)gain+=n.get<double>();
 if(c.empty()||num(c,"governed_territories")<=0){for(auto& part:parts)part=0.;gain=0.;}
 return {{"monthly_gain",gain},{"breakdown",parts},{"unheld_wall_keys",lost_wall}};
}
inline void month(json& w,int month){
 auto& m=w["mandate_state"];if(!m.is_object()||num(m,"last_month",-1)>=month)return;m["last_month"]=month;const auto holder=text(m,"holder");
 if(num(obj(obj(w,"countries"),holder),"governed_territories")<=0)return;
 const military_detail::MilitaryPlanningIndex command_index(w);
 const auto projection=mandate_projection(w);
 for(const auto key:{"monthly_gain","breakdown","unheld_wall_keys"})m[key]=projection[key];
 m["value"]=std::clamp(num(m,"value")+num(projection,"monthly_gain"),0.,100.);
 for(const auto& [tag,s]:obj(obj(w,"nation"),"subjects").items())if(text(s,"overlord")==holder&&text(s,"kind")=="tributary")m["tributary_provinces"][tag]=int(num(obj(obj(w,"countries"),tag),"governed_territories"));
}
inline json mandate_view(const json& w,const std::string& tag){if(!mandate_effects::access(w,tag))return json::object();auto v=ming::mandate(w);if(v.empty())return v;const auto& m=obj(w,"mandate_state");v["mandate"]=num(m,"value");v["effects"]=mandate_effects::view(w,text(m,"holder"));v["reforms"]=num(m,"reforms");v["monthly_gain"]=num(m,"monthly_gain");v["breakdown"]=obj(m,"breakdown");v["unheld_wall_keys"]=num(m,"unheld_wall_keys");v["tributaries"]=json::array();for(const auto& [who,s]:obj(obj(w,"nation"),"subjects").items())if(text(s,"overlord")==text(m,"holder")&&text(s,"kind")=="tributary")v["tributaries"].push_back(who);v["reform_options"]=rules(w).value("reforms",json::array());v["can_reform"]=text(m,"holder")==tag&&num(m,"value")>=75&&num(m,"reforms")<7;return v;}
inline json reform(json& w,const std::string& tag,int tier){auto& m=w["mandate_state"];if(text(m,"holder")!=tag||tier!=int(num(m,"reforms"))+1||tier<1||tier>7||num(m,"value")<75)return systems::result(false,"Only the Emperor may enact the next reform, for 75 Mandate.");m["value"]=num(m,"value")-75;m["reforms"]=tier;
 // Final reform harmonises the registers. Local governments retain
 // their lands and forces. The law bonus and liberty effect are live.
 country_law_effects(w,tag);systems::refresh_religion(w);return systems::result(true,"Imperial reform enacted.");}
inline void ai(json& w,const std::string& tag){if(tag==text(w,"player_tag"))return;reserve_ai(w,tag);commission_ai(w,tag);if(text(obj(w,"mandate_state"),"holder")==tag&&num(obj(w,"mandate_state"),"value")>=85)reform(w,tag,int(num(obj(w,"mandate_state"),"reforms"))+1);
 if(text(obj(w["countries"][tag],"reforms"),"1")!="fishing_mechanism")return;for(const auto& [id,p]:obj(w,"provinces").items())if(p.value("water",false)&&fishing_block(w,tag,id).empty()){fish(w,tag,id);break;}}
}
