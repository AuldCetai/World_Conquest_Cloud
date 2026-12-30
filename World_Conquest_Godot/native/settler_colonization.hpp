#pragma once
#include "nation.hpp"
#include "frontier_goods.hpp"
namespace wc::settlers {
using systems::json;using systems::obj;using systems::num;using systems::text;
inline bool eligible(const json& p){return state_finance::land(p)&&!p.value("impassable",false)&&p.value("habitable",true)&&text(p,"owner")=="Neutral";}
inline std::string source(const json& w,const std::string& tag,const json& p){
 for(const auto& n:military_detail::array(p,"neighbors")){const auto id=n.get<std::string>();const auto& home=obj(obj(w,"provinces"),id);if(text(home,"owner")==tag&&text(home,"controller",tag)==tag&&state_finance::land(home))return id;}
 if(!p.value("coastal",false))return "";
 const double reach=num(obj(obj(obj(obj(w,"country_rules"),"actors"),"tasks"),"colonize"),"sea_range",500.);
 for(const auto& [id,home]:obj(w,"provinces").items())if(text(home,"owner")==tag&&text(home,"controller",tag)==tag&&home.value("coastal",false)&&num(obj(home,"buildings"),"Harbor")>0&&std::hypot(num(home,"x")-num(p,"x"),num(home,"y")-num(p,"y"))<=reach)return id;
 return "";
}
inline double power(const json& c){
 const auto& v=obj(c,"values");
 return std::max(.1,num(c,"expansion_speed",.1))*(1.+.08*std::max(0.,-num(v,"commerce"))+.06*std::max(0.,num(v,"progress"))+.04*std::max(0.,-num(v,"authority")));
}
// Settlers are moved, never conjured. Every origin retains at least 100 residents.
inline int transfer(json& w,const std::string& tag,json& destination,int wanted){
 int moved=0;const auto culture=text(w["countries"][tag],"primary_culture"),faith=text(w["countries"][tag],"primary_religion");
 const double before=num(destination,"urban")+num(destination,"rural");
 for(auto& p:w["provinces"]){if(moved>=wanted)break;if(text(p,"owner")!=tag||text(p,"controller",tag)!=tag||!state_finance::land(p))continue;
  const int count=std::min(wanted-moved,std::max(0,int(num(p,"rural"))-100));if(!count)continue;p["rural"]=int(num(p,"rural"))-count;refresh_social_status(p);moved+=count;
 }
 if(!moved)return 0;
 destination["rural"]=int(num(destination,"rural"))+moved;
 for(const auto& [kind,name]:std::vector<std::pair<std::string,std::string>>{{"cultures",culture},{"religions",faith}}){
  if(name.empty())continue;auto& shares=destination["demographics"][kind];if(!shares.is_object())shares=json::object();
  for(auto& part:shares)part=part.get<double>()*before/(before+moved);
  shares[name]=num(shares,name)+100.*moved/(before+moved);
 }
 refresh_social_status(destination);return moved;
}
inline bool tick(json& w,const std::string& tag,const std::string& id){
 auto& p=w["provinces"][id];if(!eligible(p))return true;
 auto& colony=p["colonization"];if(!colony.is_object())colony={{"native_population",int(num(p,"urban")+num(p,"rural"))},{"settlers",json::object()},{"credits",json::object()}};
 const double credit=num(obj(colony,"credits"),tag)+20.*power(w["countries"][tag]);
 const int moved=transfer(w,tag,p,int(credit));colony["credits"][tag]=credit-std::floor(credit);
 colony["settlers"][tag]=int(num(obj(colony,"settlers"),tag))+moved;
 const int threshold=std::max(100,2*int(num(colony,"native_population")));colony["required"]=threshold;
 std::string leader;int largest=0;for(const auto& [who,n]:colony["settlers"].items())if(n.get<int>()>largest){largest=n;leader=who;}
 if(largest<threshold)return false;
 frontier_goods::discover(w,id);
 p["owner"]=leader;p["controller"]=leader;p["cores"][leader]={{"since_day",w["day"]},{"expires_day",nullptr}};p["authority"]=0.;p["authority_recovering"]=true;p["authority_day"]=w["day"];
 colony["completed_day"]=w["day"];colony["winner"]=leader;w["countries"][leader]["religious_dirty"]=true;
 state_finance::log(w,leader,"Settlers established control and a core in "+text(p,"name",id)+".");return true;
}
inline void validate(const json& w){for(const auto& p:obj(w,"provinces"))if(p.contains("colonization")){
 const auto& c=p["colonization"];if(!c.is_object()||!c.contains("native_population")||!c["native_population"].is_number_integer()||num(c,"native_population")<0||!obj(c,"settlers").is_object())throw std::invalid_argument("Invalid settler population.");
 for(const auto& [tag,n]:obj(c,"settlers").items())if(!obj(w,"countries").contains(tag)||!n.is_number_integer()||n.get<int>()<0)throw std::invalid_argument("Invalid colonizing country/population.");
}}
}
