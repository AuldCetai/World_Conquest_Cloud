#pragma once
#include "military.hpp"
// Optional, additive personnel provenance. Rules and effects remain outside UI.
namespace wc::mobilization {
using systems::json;using systems::obj;using systems::text;using systems::num;
inline bool fighting(const json& w,const std::string& tag,const std::set<std::string>& ended={}){for(const auto& item:obj(obj(w,"military"),"wars").items()){const auto& war=item.value();if(!ended.count(item.key())&&war.value("active",false)&&(text(war,"a")==tag||text(war,"b")==tag))return true;}return false;}
inline std::string area(const json& p,const std::string& id){return text(p,"area",id);}
inline std::string block(const json& w,const std::string& tag,const std::string& id,bool impress){
 const auto& p=obj(obj(w,"provinces"),id);if(!military_detail::national_land(p)||military_detail::controller(p)!=tag)return "Requires a controlled, habitable land province.";
 if(!fighting(w,tag))return "Temporary peasants may be called only during war.";
 if(num(p,"levy_cooldown_until",-1)>num(w,"day"))return "This province has supplied peasants within the last five years.";
 if(impress){if(text(p,"owner")==tag||text(p,"owner")=="Neutral"||!military_detail::war(w,tag,text(p,"owner")))return "Requires occupied enemy land.";if(num(obj(w,"impress_area_until"),area(p,id),-1)>num(w,"day"))return "This Area has supplied its temporary regiment within the last five years.";}
 else if(text(p,"owner")!=tag||!military_detail::title(w,p,"cores",tag))return "Requires your owned core province.";
 if(num(p,"rural")<(impress?100:200))return "Not enough rural inhabitants.";
 return "";
}
// A monthly Japanese census already counts absent soldiers in the total
// shortfall. Between censuses, move an existing rural gap by the *delta*
// only. Adding both counters during validation would count levies twice.
inline void rural_service(json& p,int called){
 p["rural"]=int(num(p,"rural"))-called;
 const int absent=int(num(obj(p,"service_vacancies"),"rural"));
 p["service_vacancies"]["rural"]=std::max(0,absent+called);
 const int missing=int(num(obj(p,"jp_vacancies"),"rural"));
 if(missing<=0)return;
 auto& gaps=p["jp_vacancies"];
 if(missing+called>0)gaps["rural"]=missing+called;
 else gaps.erase("rural");
 if(gaps.empty())p.erase("jp_vacancies");
}
inline json raise(json& w,const std::string& tag,const std::string& id,bool impress){
 const auto why=block(w,tag,id,impress);if(!why.empty())return systems::result(false,why);
 const int today=int(num(w,"day")),expiry=today+1825,men=impress?100:200;auto& p=w["provinces"][id];
 const auto aid=military_detail::create(w,tag,id,text(w,"id")=="japan_1400"?"militia":"infantry",1);auto& army=w["military"]["armies"][aid];auto& r=army["regiments"][0];
 r["men"]=men;r["peasant"]=true;r["levy_home"]=id;r["levy_capacity"]=men;r["levy_employer"]=tag;r["impressed"]=impress;
 army["name"]=std::string(impress?"Impressed peasants of ":"Peasant levy of ")+text(p,"name",id);military_detail::update(army);
 w["peasant_service_tags"][tag]=true;
 if(!w.contains("peasant_service_provinces"))w["peasant_service_provinces"]=json::array();auto& sources=w["peasant_service_provinces"];if(std::find(sources.begin(),sources.end(),id)==sources.end())sources.push_back(id);
 rural_service(p,men);
 p["levy_cooldown_until"]=expiry;p["levy_production_multiplier"]=.85;
 if(!p.contains("authority_modifiers"))p["authority_modifiers"]=json::array();p["authority_modifiers"].push_back({{"name","Peasant service"},{"amount",-15},{"expires_day",expiry}});
 p["modifiers"]["peasant_service"]={{"name","Peasant service"},{"description","Production -15%, local Authority -15. Neither local levy nor impressment may be repeated for five years."},{"expires_day",expiry},{"icon","manpower"}};
 if(impress)w["impress_area_until"][area(p,id)]=expiry;
 auto out=systems::result(true,"Temporary peasants called; survivors return home at peace.");out["army_id"]=aid;return out;
}
inline void daily(json& w,const std::set<std::string>& ended={}){
 if(obj(w,"peasant_service_tags").empty()&&military_detail::array(w,"peasant_service_provinces").empty())return;
 const int today=int(num(w,"day"));
 auto& sources=w["peasant_service_provinces"];if(!sources.is_array())sources=json::array();
 for(auto it=sources.begin();it!=sources.end();){const auto id=it->get<std::string>();if(!w["provinces"].contains(id)||num(w["provinces"][id],"levy_cooldown_until",-1)<=today){if(w["provinces"].contains(id))w["provinces"][id].erase("levy_production_multiplier");it=sources.erase(it);}else ++it;}
 std::set<std::string> returning;for(const auto& item:obj(w,"peasant_service_tags").items())if(!fighting(w,item.key(),ended))returning.insert(item.key());
 if(returning.empty())return;
 for(auto& a:w["military"]["armies"]){if(!military_detail::live(a)||!returning.count(text(a,"owner")))continue;
  bool changed=false;json kept=json::array();
  for(const auto& r:military_detail::array(a,"regiments")){
   const auto home=text(r,"levy_home");
   if(home.empty()){kept.push_back(r);continue;}
   changed=true;
   if(w["provinces"].contains(home))rural_service(w["provinces"][home],-std::max(0,int(num(r,"men"))));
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
 for(const auto& p:provinces){if(p.contains("levy_cooldown_until")&&(!p["levy_cooldown_until"].is_number_integer()||num(p,"levy_cooldown_until")<0))throw std::invalid_argument("Invalid provincial service date.");if(p.contains("service_vacancies")){if(!p["service_vacancies"].is_object())throw std::invalid_argument("Invalid service workforce shortage.");for(const auto& n:p["service_vacancies"])if(!n.is_number_integer()||n.get<int>()<0)throw std::invalid_argument("Invalid service workforce count.");}}
 for(const auto& a:obj(obj(w,"military"),"armies"))for(const auto& r:military_detail::array(a,"regiments"))if(r.contains("levy_home")){const int cap=manpower::regiment_capacity(r);if(!r["levy_home"].is_string()||!provinces.contains(text(r,"levy_home"))||!manpower::peasant(r)||!r.contains("levy_capacity")||!r["levy_capacity"].is_number_integer()||(cap!=100&&cap!=200)||num(r,"levy_capacity")!=cap||num(r,"men")>cap)throw std::invalid_argument("Invalid temporary regiment provenance.");}
}
inline void ai(json& w,const std::string& tag,const ProvinceIds* holdings=nullptr){
 if(tag==text(w,"player_tag")||!fighting(w,tag)||num(w["countries"][tag],"manpower")>=400)return;
 const auto& provinces=obj(w,"provinces");const auto owned=holdings?*holdings:owned_province_ids(provinces,tag);std::set<std::string> candidates;
 for(const auto& id:owned){candidates.insert(id);for(const auto& neighbor:military_detail::array(provinces.at(id),"neighbors"))if(neighbor.is_string())candidates.insert(neighbor.get<std::string>());}
 // Include distant occupied fronts without rescanning the entire world per AI.
 for(const auto& army:obj(obj(w,"military"),"armies"))if(text(army,"owner")==tag&&military_detail::live(army))candidates.insert(military_detail::physical(army));
 for(const auto& id:candidates){const auto& p=obj(provinces,id);const bool impress=text(p,"owner")!=tag;if(block(w,tag,id,impress).empty()){raise(w,tag,id,impress);return;}}
}
} // namespace wc::mobilization
