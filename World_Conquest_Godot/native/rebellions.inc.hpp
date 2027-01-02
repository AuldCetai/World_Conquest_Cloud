// Included inside wc after nation_detail and privilege helpers.
// Typed revolts are additive to nation.rebellions; geography and save IDs stay intact.
namespace revolt {
using namespace nation_detail;
inline json& estate(json& w,const json& r){return w["countries"][str(r,"owner","")][str(r,"estate_group","estates")][str(r,"estate","commoners")];}
inline std::string faction(const json& r){return str(r,"owner","")+":"+str(r,"type","")+":"+str(r,"beneficiary",str(r,"estate_group","")+":"+str(r,"estate",""));}
inline std::string national_target(json& w,const json& p,const std::string& tag,int day){
 std::vector<std::string> candidates;
 for(const auto& [id,c]:object(p,"cores").items())if(id!=tag&&known(w,id)&&title(p,"cores",id,day))candidates.push_back(id);
 if(candidates.empty())return {};
 for(const auto key:{"previous_owner","last_owner","former_owner"}){const auto id=str(p,key,"");if(std::find(candidates.begin(),candidates.end(),id)!=candidates.end())return id;}
 const auto& history=military_detail::array(p,"ownership_history");
 for(auto it=history.rbegin();it!=history.rend();++it){const auto id=it->is_string()?it->get<std::string>():str(*it,"owner","");if(std::find(candidates.begin(),candidates.end(),id)!=candidates.end())return id;}
 return candidates[military_detail::random_bits(w)%candidates.size()];
}
inline json make(json& w,const json& rules,const std::string& tag,const std::string& id,int day,bool funding=true){
 auto& c=w["countries"][tag];auto& p=w["provinces"][id];
 json r={{"owner",tag},{"start_day",day},{"army_id",nullptr},{"occupation_since",nullptr},{"type","peasant"}};
 double score=-1.;
 for(const auto group:{"estates","foreign_estates"})for(const auto& [key,e]:object(c,group).items()){
  const auto kind=std::string(group)=="estates"?key:str(e,"type","");
  const bool enabled=std::string(group)=="estates"?active(c,kind):active_foreign(c,e);
  const double weight=(40.-num(e,"loyalty",50))*std::max(0.,num(e,"power"));
  if(kind!="crown"&&enabled&&num(e,"loyalty",50)<40&&weight>score){score=weight;r["type"]="estate";r["estate_group"]=group;r["estate"]=key;r["estate_kind"]=kind;}
 }
 if(str(r,"type","")=="peasant"){
  const auto target=national_target(w,p,tag,day);
  if(!target.empty()){r["type"]="nationalist";r["beneficiary"]=target;r["demand"]="Restore "+str(w["countries"][target],"short_name",str(w["countries"][target],"name",target));}
  else {r["estate_group"]="estates";r["estate"]="commoners";r["estate_kind"]="commoners";}
 }
 int extra=0;
 if(str(r,"type","")!="nationalist"){
  auto& e=estate(w,r);if(!e.is_object())e={{"power",0.},{"loyalty",50.},{"wealth",0.},{"privileges",json::array()}};r["original_privileges"]=e.value("privileges",json::array());
  r["initial_tax"]=num(object(c,"budget"),"taxation",50.);
  r["tax_target"]=std::max(0.,std::min(50.,num(r,"initial_tax")-10.));
  bool slot=object(rules,"estate_privileges").contains(str(r,"estate_kind",""))&&r["original_privileges"].size()<static_cast<size_t>(std::max(0,4+integer(c,"estate_privilege_slots_bonus")+integer(e,"privilege_slots_bonus")));
  r["demand_kind"]=slot?"privilege":"tax_relief";
  if(slot){for(const auto& [privilege,spec]:object(object(rules,"estate_privileges"),str(r,"estate_kind","")).items())if(std::find(r["original_privileges"].begin(),r["original_privileges"].end(),privilege)==r["original_privileges"].end()){r["suggested_privilege"]=privilege;r["privilege_name"]=str(spec,"name",privilege);break;}}
  if(!r.contains("suggested_privilege"))r["demand_kind"]="tax_relief";
  r["demand"]=str(r,"demand_kind","")=="privilege"?"Grant "+str(r,"privilege_name","a new privilege")+" to the leading estate (another new privilege also satisfies the demand).":"Guarantee taxation at or below "+std::to_string(int(num(r,"tax_target")))+"% for ten years.";
  if(str(r,"type","")=="estate"&&funding){extra=std::min(10,int(num(e,"wealth")/100.));e["wealth"]=std::max(0.,num(e,"wealth")-extra*100.);}
 }
 r["regiments"]=std::clamp(2+static_cast<int>(development(p)/5.),3,10)+extra;
 // A documented infantry ladder, one step below the highest researched rank.
 const std::vector<std::string> ladder={"militia","infantry","spearmen","pikemen","heavy_infantry","elite_infantry","matchlock","musketeers","pike_and_shot"};
 int highest=0;for(int n=0;n<int(ladder.size());++n)if(military_detail::unit_available(w,tag,ladder[n]))highest=n;
 std::string unit="militia";for(int n=highest-1;n>=0;--n)if(military_detail::unit_available(w,tag,ladder[n])){unit=ladder[n];break;}
 r["unit"]=unit;r["faction"]=faction(r);return r;
}
inline void upgrade(json& w,const json& rules){
 auto& n=w["nation"];const int model=integer(n,"revolt_model_version",1);if(model>2||model<1)throw std::invalid_argument("Unsupported revolt model.");
 bool changed=false;for(auto& [id,r]:n["rebellions"].items()){
  if(!r.contains("type")){auto info=make(w,rules,str(r,"owner",""),id,integer(r,"start_day",integer(w,"day")),false);for(const auto& [k,v]:info.items())if(!r.contains(k))r[k]=v;changed=true;}
  const auto type=str(r,"type","");if(type!="peasant"&&type!="estate"&&type!="nationalist")throw std::invalid_argument("Invalid revolt type.");
  if(!known(w,str(r,"owner",""))||(type=="nationalist"&&!known(w,str(r,"beneficiary",""))))throw std::invalid_argument("Invalid revolt allegiance.");
 }
 n["revolt_model_version"]=2;if(changed)w["log"].push_back("Active rebellions upgraded to typed demands; armies and occupation timers preserved.");
}
inline void maintain(json& w,int day){
 for(auto& c:w["countries"]){
  if(c.contains("revolt_tax_cap_until")&&(!c["revolt_tax_cap_until"].is_number_integer()||integer(c,"revolt_tax_cap_until")<0||!c.contains("revolt_tax_cap")||!c["revolt_tax_cap"].is_number()||num(c,"revolt_tax_cap")<0||num(c,"revolt_tax_cap")>50))throw std::invalid_argument("Invalid revolt taxation cap.");
  auto it=c.find("revolt_power_modifiers");if(it!=c.end()){
   if(!it->is_array())throw std::invalid_argument("Invalid revolt power modifiers.");
   for(auto m=it->begin();m!=it->end();){if(!m->is_object()||!(*m).contains("expires_day")||!(*m)["expires_day"].is_number_integer()||num(*m,"amount")!=20.||integer(*m,"expires_day")<0)throw std::invalid_argument("Invalid revolt power expiry.");
    if(integer(*m,"expires_day")<=day){const auto group=str(*m,"group",""),key=str(*m,"estate","");if(object(c,group).contains(key)){auto& e=c[group][key];e["power"]=std::max(0.,num(e,"power")-20.);systems::estate_weights(c);}m=it->erase(m);}else ++m;
   }
  }
  if(num(c,"revolt_tax_cap_until")>day)c["budget"]["taxation"]=std::min(num(object(c,"budget"),"taxation",50.),num(c,"revolt_tax_cap",50.));
 }
}
inline void power(json& w,const json& r,int day){
 auto& e=estate(w,r);e["power"]=num(e,"power")+20.;auto& c=w["countries"][str(r,"owner","")];
 if(!c["revolt_power_modifiers"].is_array())c["revolt_power_modifiers"]=json::array();
 c["revolt_power_modifiers"].push_back({{"group",str(r,"estate_group","estates")},{"estate",str(r,"estate","commoners")},{"amount",20.},{"expires_day",day+3650}});
 systems::estate_weights(c);
}
inline void tax_promise(json& w,const std::string& tag,int day,double cap){
 auto& c=w["countries"][tag];const bool active=num(c,"revolt_tax_cap_until")>day;
 c["revolt_tax_cap"]=active?std::min(cap,num(c,"revolt_tax_cap",50.)):cap;
 c["revolt_tax_cap_until"]=std::max(day+3650,integer(c,"revolt_tax_cap_until"));
 c["budget"]["taxation"]=std::min(num(object(c,"budget"),"taxation",50.),num(c,"revolt_tax_cap"));
}
inline bool met(const json& w,const json& r,int day){
 if(str(r,"type","")=="nationalist")return false;
 const auto& c=object(object(w,"countries"),str(r,"owner",""));const auto& e=object(object(c,str(r,"estate_group","estates")),str(r,"estate","commoners"));
 const auto original=r.value("original_privileges",json::array());
 for(const auto& privilege:military_detail::array(e,"privileges"))if(std::find(original.begin(),original.end(),privilege)==original.end())return true;
 return (num(r,"initial_tax")>num(r,"tax_target")&&num(object(c,"budget"),"taxation",50.)<=num(r,"tax_target"))||
  (num(c,"revolt_tax_cap_until")>day&&num(c,"revolt_tax_cap_until")>=num(r,"start_day")+3650&&num(c,"revolt_tax_cap",100.)<=num(r,"tax_target"));
}
inline void clear_army(json& w,const json& r){const auto aid=str(r,"army_id","");if(object(object(w,"military"),"armies").contains(aid)){auto& a=w["military"]["armies"][aid];for(auto& reg:a["regiments"])reg["men"]=0;a.erase("movement");military_detail::update(a);}}
inline void legitimacy(json& w,const std::string& tag){auto& c=w["countries"][tag];const auto who=str(object(c,"household_people"),"ruler","");if(object(object(w,"people"),"records").contains(who)){auto& p=w["people"]["records"][who];p["legitimacy"]=std::max(0.,num(p,"legitimacy",100.)-10.);}if(c.contains("legitimacy"))c["legitimacy"]=std::max(0.,num(c,"legitimacy",100.)-10.);}
inline void settlement(json& w,const json& rules,const json& r,int day,bool enforce){
 const auto tag=str(r,"owner","");auto& c=w["countries"][tag];
 if(str(r,"type","")!="nationalist"){
  if(enforce&&!met(w,r,day)){
   if(str(r,"demand_kind","")=="privilege"&&r.contains("suggested_privilege")){
    auto& e=estate(w,r);if(!e["privileges"].is_array())e["privileges"]=json::array();
    // Enforced settlement can replace the last privilege when the ruler filled
    // the final slot during the revolt; it never silently exceeds the limit.
    const int limit=std::max(1,4+integer(c,"estate_privilege_slots_bonus")+integer(e,"privilege_slots_bonus"));
    if(e["privileges"].size()>=static_cast<size_t>(limit))e["privileges"].erase(e["privileges"].end()-1);
    e["privileges"].push_back(r["suggested_privilege"]);
   }else tax_promise(w,tag,day,num(r,"tax_target",50.));
  }
  if(str(r,"type","")=="peasant")tax_promise(w,tag,day,50.);
  power(w,r,day);
 }
 c["stability"]=std::max(0.,num(c,"stability",75.)-25.);legitimacy(w,tag);
}
inline void suppress(json& w,const json& r,const std::string& id,int day,const json& economy=json{},bool estate_penalty=true){
 auto& p=w["provinces"][id];const int u=integer(p,"urban"),v=integer(p,"rural"),total=u+v;
 const double elite_share=num(object(object(p,"demographics"),"social_profile"),"elite_share",.015);
 const int elite=int(total*elite_share),extra=str(r,"type","")=="estate"?int(elite*.05):0;
 const int base=u/10+v/10,loss=std::min(total,base+extra),urban=total?std::min(u,int((static_cast<long long>(loss)*u)/total)):0;
 p["urban"]=u-urban;p["rural"]=std::max(0,v-(loss-urban));
 if(total>loss&&str(r,"type","")=="estate")p["demographics"]["social_profile"]["elite_share"]=std::clamp((elite*.9-extra)/(total-loss),0.,.015);
 refresh_social_status(p);if(!economy.empty())japan_record_vacancies(p,economy,id,w);p["recent_rebellion_until"]=day+1825;
 p["modifiers"]["recent_rebellion"]={{"name","Recent Rebellion"},{"description","Local unrest -10 for five years after a suppressed uprising."},{"effects",{{"unrest",-10}}},{"expires_day",day+1825},{"icon","army"}};
 p["unrest"]=std::max(0.,num(p,"unrest")-30.);p.erase("ai_unrest");
 if(str(r,"type","")=="estate"&&estate_penalty){auto& e=estate(w,r);e["power"]=std::max(0.,num(e,"power")-10.);systems::estate_weights(w["countries"][str(r,"owner","")]);}
}
inline json resolve(json& w,const json& rules,int day,const json& economy=json{}){
 using military_detail::controller;json events=json::array();auto& rows=w["nation"]["rebellions"];std::set<std::string> finished;
 for(auto& [id,r]:rows.items()){
  if(finished.count(id)||!w["provinces"].contains(id))continue;auto& p=w["provinces"][id];const auto tag=str(r,"owner",""),type=str(r,"type","");
  const bool restored=type=="nationalist"&&owner(p)==str(r,"beneficiary","");
  if(restored||(type!="nationalist"&&owner(p)!=tag)){
   clear_army(w,r);if(controller(p)=="Neutral")p["controller"]=owner(p);finished.insert(id);events.push_back({{"type","rebellion_satisfied"},{"province",id}});continue;
  }
  const auto aid=str(r,"army_id","");if(aid.empty())continue;
  const auto& a=object(object(object(w,"military"),"armies"),aid);const bool alive=!a.empty()&&military_detail::live(a)&&military_detail::men(a)>0;
  const bool occupied=controller(p)=="Neutral";
  if(occupied){if(!r.contains("occupation_since")||r["occupation_since"].is_null())r["occupation_since"]=day;}else r["occupation_since"]=nullptr;
  if(!alive&&controller(p)==owner(p)){
   bool last=true;const auto key=str(r,"faction",faction(r));
   for(const auto& [other,related]:rows.items())if(other!=id&&!finished.count(other)&&str(related,"faction",faction(related))==key){last=false;break;}
   suppress(w,r,id,day,economy,last);finished.insert(id);events.push_back({{"type","rebellion_defeated"},{"province",id},{"owner",tag}});continue;
  }
  const bool enforced=alive&&occupied&&day-integer(r,"occupation_since")>=integer(rules,"rebellion_secession_days",360);
  if(!enforced&&!met(w,r,day))continue;
  settlement(w,rules,r,day,enforced);
  const auto key=str(r,"faction",faction(r));
  for(const auto& [other,related]:rows.items())if(str(related,"faction",faction(related))==key&&!finished.count(other)){
   auto& site=w["provinces"][other];
   if(type=="nationalist"){
    if(controller(site)!="Neutral"||!alive)continue;
    site["previous_owner"]=owner(site);site["owner"]=r["beneficiary"];site["controller"]=r["beneficiary"];site["authority"]=0.;site["authority_recovering"]=true;refresh_social_status(site);
    w["countries"][str(r,"beneficiary","")]["eliminated"]=false;
   }else if(controller(site)=="Neutral")site["controller"]=owner(site);
   clear_army(w,related);finished.insert(other);events.push_back({{"type",type=="nationalist"?"national_restoration":"rebel_demands_met"},{"province",other},{"owner",tag}});
  }
 }
 for(const auto& id:finished){rows.erase(id);w["nation"]["rebel_progress"][id]=0.;}
 if(!events.empty()){military_reconcile_capitals(w);systems::refresh_religion(w);}
 return events;
}
inline json concede(json& w,const json& rules,const std::string& tag,const std::string& id,int day){
 const auto& rows=object(object(w,"nation"),"rebellions");if(!rows.contains(id)||str(rows[id],"owner","")!=tag)return result(false,"Choose one of your active revolts.");
 const auto r=rows[id];if(str(r,"type","")=="nationalist")return result(false,"Nationalist rebels do not negotiate. Restore their homeland or defeat them.");
 settlement(w,rules,r,day,true);
 const auto key=str(r,"faction",faction(r));std::vector<std::string> done;
 for(const auto& [pid,related]:rows.items())if(str(related,"faction",faction(related))==key){clear_army(w,related);if(military_detail::controller(w["provinces"][pid])=="Neutral")w["provinces"][pid]["controller"]=owner(w["provinces"][pid]);done.push_back(pid);}
 for(const auto& pid:done){w["nation"]["rebellions"].erase(pid);w["nation"]["rebel_progress"][pid]=0.;}
 return result(true,"Rebel demands granted. Stability -25, ruler legitimacy -10; estate power +20 for ten years.");
}
inline json view(const json& w,const std::string& tag,const ProvinceIds* owned=nullptr){
 json out=json::array();const auto& progress=object(object(w,"nation"),"rebel_progress");const auto& rebellions=object(object(w,"nation"),"rebellions");const int day=integer(w,"day");
 const auto& provinces=object(w,"provinces");
 auto append=[&](const std::string& id,const json& p){if(owner(p)==tag&&(num(p,"unrest")>=45||num(progress,id)>0||rebellions.contains(id))){
  auto row=object(rebellions,id);row["province"]=id;row["name"]=str(p,"name",id);row["unrest"]=num(p,"unrest");row["progress"]=num(progress,id);row["active"]=rebellions.contains(id);
  row["enforce_days"]=row.contains("occupation_since")&&row["occupation_since"].is_number()?std::max(0,360-(day-integer(row,"occupation_since"))):-1;
  out.push_back(std::move(row));
 }};
 if(owned){for(const auto& id:*owned)if(provinces.contains(id))append(id,provinces[id]);}
 else for(const auto& [id,p]:provinces.items())append(id,p);
 return out;
}
} // namespace revolt
