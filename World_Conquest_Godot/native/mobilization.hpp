#pragma once
#include "military.hpp"
#include "economy.hpp"
#include "social_status.hpp"
// Optional, additive personnel provenance. Rules and effects remain outside UI.
namespace wc::mobilization {
using systems::json;using systems::obj;using systems::text;using systems::num;
inline bool fighting(const json& w,const std::string& tag,const std::set<std::string>& ended={}){for(const auto& item:obj(obj(w,"military"),"wars").items()){const auto& war=item.value();if(!ended.count(item.key())&&war.value("active",false)&&(text(war,"a")==tag||text(war,"b")==tag))return true;}return false;}
inline std::string area(const json& p,const std::string& id){return text(p,"area",id);}
// Read-only quote shared by the sidebar, command and AI. All own armies at
// the clicked location are refilled; no new regiments or reserve manpower appear.
inline json impress_plan(const json& w,const std::string& tag,const std::string& id){
 json out={{"ok",false},{"reason",""},{"missing",0},{"available",0},{"armies",json::array()},{"sources",json::array()}};
 auto reject=[&](const char* reason){out["reason"]=reason;return out;};
 const auto& provinces=obj(w,"provinces");const auto& p=obj(provinces,id);
 if(p.empty()||!military_detail::national_land(p)||p.value("water",false)||p.value("impassable",false))return reject("Requires habitable land with your Peasant regiments present.");
 if(!fighting(w,tag))return reject("Peasants may be impressed only during war.");
 const auto region=area(p,id);out["area"]=region;
 if(num(obj(w,"impress_area_until"),region,-1)>num(w,"day"))return reject("This Area has supplied peasants within the last five years.");
 int missing=0;
 for(const auto& [aid,a]:obj(obj(w,"military"),"armies").items()){
  if(text(a,"owner")!=tag||!military_detail::live(a)||military_detail::routed(a)||military_detail::physical(a)!=id||a.contains("movement")||(text(a,"status")!="stationed"&&text(a,"status")!="visiting"))continue;
  int need=0;for(const auto& r:military_detail::array(a,"regiments"))if(manpower::peasant(r)&&num(r,"men")>0)need+=std::max(0,manpower::regiment_capacity(r)-int(num(r,"men")));
  if(need){out["armies"].push_back(aid);missing+=need;}
 }
 out["missing"]=missing;if(!missing)return reject("No understrength Peasant regiments at this location.");
 int available=0;for(const auto& [pid,source]:provinces.items())if(area(source,pid)==region&&!source.value("water",false)){
  out["sources"].push_back(pid);available+=std::max(0,int(num(source,"rural")));
 }
 out["available"]=available;
 if(available<missing)return reject("This Area does not have enough rural population to restore all Peasant regiments.");
 out["ok"]=true;return out;
}
inline std::string block(const json& w,const std::string& tag,const std::string& id,bool impress){
 return impress?text(impress_plan(w,tag,id),"reason"):"Calling core peasants is no longer available. Impress peasants to replenish existing regiments.";
}
// A monthly Japanese census already counts absent soldiers in the total
// shortfall. Between censuses, move an existing rural gap by the *delta*
// only. Adding both counters during validation would count levies twice.
inline void rural_service(json& p,int called){
 p["rural"]=int(num(p,"rural"))-called;
 const int absent=int(num(obj(p,"service_vacancies"),"rural"));
 p["service_vacancies"]["rural"]=std::max(0,absent+called);
 const int missing=int(num(obj(p,"jp_vacancies"),"rural"));
 if(missing<=0){refresh_social_status(p);return;}
 auto& gaps=p["jp_vacancies"];
 if(missing+called>0)gaps["rural"]=missing+called;
 else gaps.erase("rural");
 if(gaps.empty())p.erase("jp_vacancies");
 refresh_social_status(p);
}
inline json raise(json& w,const std::string& tag,const std::string& id,bool impress,const json& economy=json::object()){
 if(!impress)return systems::result(false,block(w,tag,id,false));
 const auto plan=impress_plan(w,tag,id);if(!plan.value("ok",false))return systems::result(false,text(plan,"reason"));
 const int expiry=int(num(w,"day"))+1825,needed=int(num(plan,"missing"));
 // Equal shares, capped by each province's available rural population.
 // Redistribute exhausted shares and deterministic integer remainders exactly.
 struct Source{std::string id;int count;int available;};std::vector<Source> allocation;
 for(const auto& pid:plan["sources"]){const auto key=pid.get<std::string>();allocation.push_back({key,0,std::max(0,int(num(w["provinces"][key],"rural")))});}
 int unassigned=needed;
 while(unassigned>0){
  int open=0;for(const auto& s:allocation)if(s.count<s.available)++open;
  if(!open)return systems::result(false,"Area population changed; request impressment again.");
  const int share=std::max(1,unassigned/open);
  for(auto& s:allocation){const int take=std::min({share,s.available-s.count,unassigned});s.count+=take;unassigned-=take;if(!unassigned)break;}
 }
 std::set<std::string> participants{tag},declarations;
 for(const auto& war:obj(obj(w,"military"),"wars"))if(war.value("active",false)&&(text(war,"a")==tag||text(war,"b")==tag)){participants.insert(text(war,"a"));participants.insert(text(war,"b"));if(!text(war,"declaration_id").empty())declarations.insert(text(war,"declaration_id"));}
 for(const auto& war:obj(obj(w,"military"),"wars"))if(war.value("active",false)&&declarations.count(text(war,"declaration_id"))){participants.insert(text(war,"a"));participants.insert(text(war,"b"));}
 json losses=json::object(),penalties=json::object();
 if(!w.contains("peasant_service_provinces"))w["peasant_service_provinces"]=json::array();auto& tracked=w["peasant_service_provinces"];
 for(const auto& source:allocation){auto& p=w["provinces"][source.id];
  p["rural"]=int(num(p,"rural"))-source.count;losses[source.id]=source.count;
  if(!economy.empty())japan_record_vacancies(p,economy,source.id,w);
  else if(source.count>0)p["jp_vacancies"]["rural"]=int(num(obj(p,"jp_vacancies"),"rural"))+source.count;
  refresh_social_status(p);
  p["impress_production_until"]=expiry;p["impress_production_multiplier"]=.9;
  p["modifiers"]["area_impressment"]={{"name","Area impressment"},{"description","Production -10% for five years after local peasants were impressed."},{"effects",{{"production_pct",-10}}},{"expires_day",expiry},{"icon","manpower"}};
  if(std::find(tracked.begin(),tracked.end(),source.id)==tracked.end())tracked.push_back(source.id);
  const auto owner=text(p,"owner");if(!participants.count(owner)&&!military_detail::neutral(owner)&&obj(w,"countries").contains(owner))penalties[owner]=int(num(penalties,owner))-25;
 }
 for(const auto& [owner,loss]:penalties.items()){auto& rel=w["military"]["relations"][military_detail::pair(owner,tag)];rel["impress_opinions"][owner]=int(num(obj(rel,"impress_opinions"),owner))+loss.get<int>();}
 // Keep provenance for replacements of legacy temporary levies so their
 // survivors return to the correct Area at peace, rather than a different home.
 size_t next=0;int remaining=allocation.empty()?0:allocation[0].count;
 for(const auto& aid:plan["armies"]){auto& army=w["military"]["armies"][aid.get<std::string>()];
  for(auto& r:army["regiments"]){if(!manpower::peasant(r)||num(r,"men")<=0)continue;int need=std::max(0,manpower::regiment_capacity(r)-int(num(r,"men")));const int refill=need;
   if(refill&&r.contains("impress_origins"))for(auto& count:r["impress_origins"])count=int(num(r,"men"))*count.get<int>()/manpower::regiment_capacity(r);
   while(need>0){while(remaining==0){++next;remaining=allocation.at(next).count;}const int take=std::min(need,remaining);if(r.contains("levy_home")){auto& origins=r["impress_origins"];origins[allocation[next].id]=int(num(origins,allocation[next].id))+take;w["provinces"][allocation[next].id]["service_vacancies"]["rural"]=int(num(obj(w["provinces"][allocation[next].id],"service_vacancies"),"rural"))+take;w["provinces"][allocation[next].id]["levy_cooldown_until"]=expiry;}remaining-=take;need-=take;}
   r["men"]=int(num(r,"men"))+refill;
  }military_detail::update(army);
 }
 w["impress_area_until"][text(plan,"area")]=expiry;
 auto out=systems::result(true,"Peasant regiments restored from the local Area. Production -10% for five years.");out["recruits"]=needed;out["population_taken"]=losses;out["opinion_penalties"]=penalties;out["armies"]=plan["armies"];return out;
}
inline void daily(json& w,const std::set<std::string>& ended={}){
 if(obj(w,"peasant_service_tags").empty()&&military_detail::array(w,"peasant_service_provinces").empty())return;
 const int today=int(num(w,"day"));
 auto& sources=w["peasant_service_provinces"];if(!sources.is_array())sources=json::array();
 for(auto it=sources.begin();it!=sources.end();){const auto id=it->get<std::string>();if(w["provinces"].contains(id)){auto& p=w["provinces"][id];if(num(p,"levy_cooldown_until",-1)<=today)p.erase("levy_production_multiplier");if(num(p,"impress_production_until",-1)<=today){p.erase("impress_production_multiplier");p["modifiers"].erase("area_impressment");}}if(!w["provinces"].contains(id)||std::max(num(w["provinces"][id],"levy_cooldown_until",-1),num(w["provinces"][id],"impress_production_until",-1))<=today){if(w["provinces"].contains(id))w["provinces"][id].erase("levy_production_multiplier");it=sources.erase(it);}else ++it;}
 std::set<std::string> returning;for(const auto& item:obj(w,"peasant_service_tags").items())if(!fighting(w,item.key(),ended))returning.insert(item.key());
 if(returning.empty())return;
 for(auto& a:w["military"]["armies"]){if(!military_detail::live(a)||!returning.count(text(a,"owner")))continue;
  bool changed=false;json kept=json::array();
  for(const auto& r:military_detail::array(a,"regiments")){
   const auto home=text(r,"levy_home");
   if(home.empty()){kept.push_back(r);continue;}
   changed=true;
   const int survivors=std::max(0,int(num(r,"men")));int sent=0;
   for(const auto& [source,n]:obj(r,"impress_origins").items()){const int count=survivors*n.get<int>()/manpower::regiment_capacity(r);if(w["provinces"].contains(source))rural_service(w["provinces"][source],-count);sent+=count;}
   if(w["provinces"].contains(home))rural_service(w["provinces"][home],-(survivors-sent));
  }
  if(changed){a["regiments"]=std::move(kept);military_detail::update(a);if(military_detail::men(a)==0){a["status"]="disbanded";w["nation"]["assignments"].erase(text(a,"army_id"));}}
 }
 for(const auto& tag:returning)w["peasant_service_tags"].erase(tag);
}

inline void validate(const json& w){
 const auto& provinces=obj(w,"provinces");
 if(w.contains("peasant_service_tags")){if(!w["peasant_service_tags"].is_object())throw std::invalid_argument("Invalid temporary service countries.");for(const auto& item:w["peasant_service_tags"].items())if(!obj(w,"countries").contains(item.key())||!item.value().is_boolean())throw std::invalid_argument("Invalid temporary service country.");}
 if(w.contains("peasant_service_provinces")){if(!w["peasant_service_provinces"].is_array())throw std::invalid_argument("Invalid temporary service sources.");std::set<std::string> seen;for(const auto& id:w["peasant_service_provinces"]){if(!id.is_string()||!provinces.contains(id.get<std::string>())||!seen.insert(id.get<std::string>()).second)throw std::invalid_argument("Invalid temporary service source.");}}
 if(w.contains("impress_area_until")){if(!w["impress_area_until"].is_object())throw std::invalid_argument("Invalid Area service cooldowns.");for(const auto& expiry:w["impress_area_until"])if(!expiry.is_number_integer()||expiry.get<int>()<0)throw std::invalid_argument("Invalid Area service date.");}
 for(const auto& p:provinces){
  if(p.contains("impress_production_until")&&(!p["impress_production_until"].is_number_integer()||num(p,"impress_production_until")<0))throw std::invalid_argument("Invalid impressment expiry.");
  if(p.contains("impress_production_multiplier")&&(!p["impress_production_multiplier"].is_number()||num(p,"impress_production_multiplier")!=.9||!p.contains("impress_production_until")))throw std::invalid_argument("Invalid impressment production modifier.");
 }
 for(const auto& a:obj(obj(w,"military"),"armies"))for(const auto& r:military_detail::array(a,"regiments"))if(r.contains("impress_origins")){
  if(!r["impress_origins"].is_object()||!r.contains("levy_home"))throw std::invalid_argument("Invalid impressed recruit provenance.");int total=0;
  for(const auto& [id,count]:r["impress_origins"].items()){if(!provinces.contains(id)||!count.is_number_integer()||count.get<int>()<0)throw std::invalid_argument("Invalid impressed recruit origin.");total+=count.get<int>();}
  if(total>manpower::regiment_capacity(r))throw std::invalid_argument("Too many impressed recruit origins.");
 }
 for(const auto& [id,rel]:obj(obj(w,"military"),"relations").items())if(rel.contains("impress_opinions")){
  if(!rel["impress_opinions"].is_object())throw std::invalid_argument("Invalid impressment opinions.");
  for(const auto& [tag,value]:rel["impress_opinions"].items())if(!obj(w,"countries").contains(tag)||!value.is_number_integer()||value.get<int>()>0)throw std::invalid_argument("Invalid impressment opinion penalty.");
 }
 for(const auto& p:provinces){if(p.contains("levy_cooldown_until")&&(!p["levy_cooldown_until"].is_number_integer()||num(p,"levy_cooldown_until")<0))throw std::invalid_argument("Invalid provincial service date.");if(p.contains("service_vacancies")){if(!p["service_vacancies"].is_object())throw std::invalid_argument("Invalid service workforce shortage.");for(const auto& n:p["service_vacancies"])if(!n.is_number_integer()||n.get<int>()<0)throw std::invalid_argument("Invalid service workforce count.");}}
 for(const auto& a:obj(obj(w,"military"),"armies"))for(const auto& r:military_detail::array(a,"regiments"))if(r.contains("levy_home")){const int cap=manpower::regiment_capacity(r);if(!r["levy_home"].is_string()||!provinces.contains(text(r,"levy_home"))||!manpower::peasant(r)||!r.contains("levy_capacity")||!r["levy_capacity"].is_number_integer()||(cap!=100&&cap!=200)||num(r,"levy_capacity")!=cap||num(r,"men")>cap)throw std::invalid_argument("Invalid temporary regiment provenance.");}
}
inline void ai(json& w,const std::string& tag,const ProvinceIds* holdings=nullptr,const json& economy=json::object()){
 if(tag==text(w,"player_tag")||!fighting(w,tag)||num(w["countries"][tag],"manpower")>=400)return;
 std::set<std::string> candidates;
 for(const auto& army:obj(obj(w,"military"),"armies"))if(text(army,"owner")==tag&&military_detail::live(army))candidates.insert(military_detail::physical(army));
 for(const auto& id:candidates){const auto quote=impress_plan(w,tag,id);if(!quote.value("ok",false))continue;
  // Same population, cooldown and diplomatic consequences as the player.
  raise(w,tag,id,true,economy);return;
 }
}
} // namespace wc::mobilization
