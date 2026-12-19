#pragma once
#include "people.hpp"
#include "intelligence.hpp"
namespace wc::agent_operations {
using systems::json;using systems::obj;using systems::num;using systems::text;
inline bool operation(const std::string& type){return type=="assassinate_ruler"||type=="steal_technology";}
inline double chance(const json& w,const std::string& person,const std::string& target){const auto& actor=obj(obj(obj(w,"people"),"records"),person);const auto& ruler=obj(obj(obj(w,"people"),"records"),text(obj(obj(obj(w,"countries"),target),"household_people"),"ruler"));return std::clamp(.3+.07*num(obj(actor,"skills"),"military")-.025*num(obj(ruler,"skills"),"military"),.1,.85);}
inline std::string block(const json& w,const std::string& tag,const std::string& type,const std::string& target){
 const auto& c=obj(obj(w,"countries"),target);if(target==tag||target=="Neutral"||c.empty()||num(c,"governed_territories")<=0)return "Choose another active country.";
 const auto capital=text(c,"capital");if(capital.empty()||!intelligence_explored(w,capital,tag))return "Explore the target capital first.";
 const auto& own=obj(obj(w,"countries"),tag);if(num(obj(own,"agent_operation_days"),type+":"+target,-10000)+365>num(w,"day"))return "This mission against this country is available once per year.";
 if(type=="assassinate_ruler"){const auto id=text(obj(c,"household_people"),"ruler");const auto& person=obj(obj(obj(w,"people"),"records"),id);if(person.empty()||!people::alive(person))return "No living ruler to target.";}
 if(type=="steal_technology"){
  if(!own.contains("jp_research"))return "No research institution available.";
  bool advanced=false;for(const auto& id:military_detail::array(c,"technologies"))if(std::find(military_detail::array(own,"technologies").begin(),military_detail::array(own,"technologies").end(),id)==military_detail::array(own,"technologies").end()){advanced=true;break;}
  if(!advanced)return "The target has no knowledge your country lacks.";
 }
 return "";
}
inline void complete(json& w,const json& task){
 const auto tag=text(task,"owner"),target=text(task,"target"),type=text(task,"type");auto& c=w["countries"][tag];
 const bool success=people::random(w)<chance(w,text(task,"person"),target);
 c["agent_operation_days"][type+":"+target]=w["day"];
 auto& relation=w["military"]["relations"][military_detail::pair(tag,target)];relation["opinion"]=std::max(-200.,num(relation,"opinion")-30.);systems::reputation(w,tag,0,2.);
 if(success){
  if(type=="assassinate_ruler"){people::kill(w,text(task,"target_person"));people::succession(w);people::sync_households(w);}
  else{auto& study=c["jp_research"];study["points"]=num(study,"points")+200.+50.*num(obj(obj(obj(obj(w,"people"),"records"),text(task,"person")),"skills"),"military");}
 }
 state_finance::log(w,tag,(frontier::external_realm(w,tag) ? (success?"Scout mission succeeded: ":"Scout mission failed: ") : (success?"Ninja mission succeeded: ":"Ninja mission failed: "))+type+" against "+text(w["countries"][target],"short_name",target)+".");
}
} // namespace wc::agent_operations
