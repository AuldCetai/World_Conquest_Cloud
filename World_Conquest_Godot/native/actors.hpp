#pragma once
#include "people.hpp"
#include "campaign_options.hpp"
#include "frontier.hpp"
#include "trade_merchants.hpp"
#include "country_actions.hpp"
#include "country_systems.hpp"
#include "intelligence.hpp"
#include "agent_operations.hpp"
#include "settler_colonization.hpp"
namespace wc::actors {
using systems::json;using systems::obj;using systems::num;using systems::text;
inline const json& rules(const json& w){return obj(obj(w,"country_rules"),"actors");}
inline const json& array(const json& j,const std::string& k){static const json empty=json::array();auto i=j.find(k);return i!=j.end()&&i->is_array()?*i:empty;}
inline bool has(const json& a,const std::string& id){return a.is_array()&&std::find(a.begin(),a.end(),id)!=a.end();}
inline std::string skill(const std::string& role){return role=="adventurer"?"military":role=="priest"?"administrative":"diplomatic";}
inline bool living(const json& w,const std::string& id){const auto& rs=obj(obj(w,"people"),"records");return rs.contains(id)&&people::alive(rs[id]);}
inline bool living_record(const json& records, std::string_view id) {
    const auto it = records.find(id);
    return it != records.end() && people::alive(*it);
}
inline void release_project(json& w,const std::string& id){auto& ps=w["nation"]["projects"];for(auto it=ps.begin();it!=ps.end();)if(text(it.value(),"advisor")==id)it=ps.erase(it);else ++it;}
inline std::string create_agent(json& w, const std::string& tag, const std::string& role) {
 auto& people_model = w["people"];
 const auto name = people::service_name(w,tag,"agent");
 const auto id = people::create(w,tag,name,"agent",people::year(w)-25,"");
 auto& person = people_model["records"][id];
 person["agent_role"] = role;
 person["traits"] = json::array({"trained_"+role});
 auto& country = w["countries"][tag];
 country["agent_pool"][role].push_back(id);
 people::add(country["court_people"],id);
 return id;
}
inline void refresh(json& w,const std::string& only="",bool agents_only=false){
 auto& records=w["people"]["records"];
 auto& jobs=w["actors"]["tasks"];
 // Preserve the oldest ongoing assignments when the available corps size shrinks.
 std::map<std::string,std::vector<std::pair<int,std::string>>> merchant_jobs;
 for (const auto& job : jobs.items()) {
  const auto& task = job.value();
  if (state_finance::text_view(task,"role") == "merchant" && living_record(records,state_finance::text_view(task,"person")))
   merchant_jobs[text(task,"owner")].emplace_back(static_cast<int>(num(task,"start_day")),job.key());
 }
 for (auto& [tag, assignments] : merchant_jobs) {
  const auto limit = static_cast<std::size_t>(trade_merchants::capacity(obj(obj(w,"countries"),tag)));
  if (assignments.size() <= limit) continue;
  std::sort(assignments.begin(),assignments.end());
  for (std::size_t i = limit; i < assignments.size(); ++i) {
   jobs.erase(assignments[i].second);
   state_finance::log(w,tag,"Merchant assignment ended because it exceeds the available Agent Corps capacity.");
  }
 }
 std::map<std::string_view,std::map<std::string_view,int>> busy;
 for (auto it=jobs.begin(); it!=jobs.end();) {
  const auto tag=state_finance::text_view(it.value(),"owner");
  if (!living_record(records,state_finance::text_view(it.value(),"person"))) {
   state_finance::log(w,std::string(tag),"Agent assignment cancelled: assignee died.");
   it=jobs.erase(it);
   continue;
  }
  ++busy[tag][state_finance::text_view(it.value(),"role")];
  ++it;
 }
 const auto& projects=obj(obj(w,"nation"),"projects");
 for(const auto& project:projects)if(!text(project,"agent").empty()){auto country=w["countries"].find(text(project,"owner"));if(country!=w["countries"].end())++busy[country.key()]["adventurer"];}
 for(auto& c:w["countries"].items()){
  auto& v=c.value();if(!only.empty()&&c.key()!=only)continue;if(c.key()=="Neutral"||num(v,"governed_territories")==0)continue;
  if(!v.contains("employed_advisors"))v["employed_advisors"]=json::array();
  auto& employed = v["employed_advisors"];
  // Tasks change daily. Household offices change on orders or at the monthly review.
  if(!agents_only||!v.contains("jp_court_trade_pp")||!people::house::japan(w)){
  double income=1,upkeep=1,decay=0,trade=0;std::map<std::string,int> type_counts;
  const bool clan_government=people::house::japan(w)&&!people::house::clan(w,c.key()).empty();
  for(auto it=employed.begin(); it!=employed.end();){
   const auto& id=it->get_ref<const std::string&>();
   auto record = records.find(id);
   if(record==records.end()||!people::alive(*record)){
    release_project(w,id);
    it=employed.erase(it);
    continue;
   }
   auto& p=*record;
   if(!p.contains("advisor_trait")){const auto office=text(p,"office");p["advisor_trait"]=office=="administrative"?"steward":office=="military"?"quartermaster":office=="diplomatic"?"negotiator":num(obj(p,"skills"),"diplomatic")>std::max(num(obj(p,"skills"),"administrative"),num(obj(p,"skills"),"military"))?"negotiator":num(obj(p,"skills"),"administrative")>=num(obj(p,"skills"),"military")?"steward":"quartermaster";}
   if(clan_government){++it;continue;}
   const auto b=advisor_types::bonus(p,1./++type_counts[text(p,"advisor_trait")]);income+=num(b,"income")*.01;upkeep+=num(b,"upkeep")*.01;decay+=num(b,"decay");trade+=num(b,"trade");
   ++it;
  }
  if(clan_government){
   const auto effects=people::house::council(w,c.key());
   income+=effects.income*.01;upkeep+=effects.upkeep*.01;decay=effects.decay;
   trade=effects.trade;
  }
  v["jp_court_trade_pp"]=trade;v["advisor_income_multiplier"]=income;v["advisor_army_upkeep_multiplier"]=upkeep;v["advisor_infamy_decay"]=decay;
  }
  if(!v.contains("agent_capacity"))v["agent_capacity"]={{"adventurer",1},{"merchant",1},{"priest",1}};
  if(!v.contains("agent_pool"))v["agent_pool"]=json::object();
  auto& summary = v["agent_summary"];
  if (!summary.is_object() || summary.size() != 3) summary=json::object();
  const auto assignments = busy.find(c.key());
  for(const auto role:{"adventurer","merchant","priest"}){
   auto& pool=v["agent_pool"][role];
   if(!pool.is_array())pool=json::array();
   for (auto it=pool.begin(); it!=pool.end();) {
    if (!living_record(records,it->get_ref<const std::string&>())) it=pool.erase(it);
    else ++it;
   }
   const int cap=static_cast<int>(num(v["agent_capacity"],role,1));
   while(pool.size()<static_cast<std::size_t>(cap)) create_agent(w,c.key(),role);
   int assigned = 0;
   if (assignments != busy.end()) {
    const auto found = assignments->second.find(role);
    if (found != assignments->second.end()) assigned = found->second;
   }
   if (std::string_view(role) == "merchant") {
    trade_merchants::update_summary(v, assigned);
    continue;
   }
   auto& count = summary[role];
   if (!count.is_object() || count.size() != 2) count=json::object();
   count["available"]=std::max(0,cap-assigned);
   count["max"]=cap;
  }
 }
 // Clear obsolete advisor reservations also for former employees and eliminated countries.
 for(auto& p:records){const auto task=state_finance::text_view(p,"advisor_task");if(!task.empty()&&!projects.contains(task))p.erase("advisor_task");}
}
inline void initialize(json& w){
 const bool upgrade=!w.contains("actors");if(upgrade)w["actors"]={{"version",1},{"next_id",1},{"last_day",-1},{"tasks",json::object()}};
 const auto& m=w["actors"];if(!m.at("last_day").is_number_integer()||num(m,"last_day")>num(w,"day")||m.value("version",0)!=1||!m.at("next_id").is_number_integer()||num(m,"next_id")<1||!m.at("tasks").is_object())throw std::invalid_argument("Invalid actor task model.");
 std::set<std::string> reserved;
 for(const auto& item:m["tasks"].items()){const auto& task=item.value();const auto id=text(task,"person"),tag=text(task,"owner"),type=text(task,"type"),role=text(task,"role");const auto& specs=obj(rules(w),"tasks");const auto& records=obj(obj(w,"people"),"records");
  if(text(task,"id")!=item.key()||item.key().rfind("task-",0)!=0||std::stoll(item.key().substr(5))>=num(m,"next_id")||!records.contains(id)||!obj(w,"countries").contains(tag)||text(records[id],"country")!=tag||text(records[id],"agent_role")!=role||!specs.contains(type)||text(specs[type],"role")!=role||!task.at("end_day").is_number_integer()||!task.at("start_day").is_number_integer()||num(task,"start_day")>num(w,"day")||num(task,"end_day")<=num(task,"start_day")||!reserved.insert(id).second)throw std::invalid_argument("Invalid saved agent assignment.");
 }
 for(const auto& entry:obj(w,"countries").items()){const auto& c=entry.value();std::set<std::string> employees;
  if(c.contains("employed_advisors")){if(!c["employed_advisors"].is_array()||c["employed_advisors"].size()>3)throw std::invalid_argument("Invalid Council capacity.");for(const auto& raw:c["employed_advisors"]){if(!raw.is_string())throw std::invalid_argument("Invalid employed advisor.");const auto id=raw.get<std::string>();const auto& rs=obj(obj(w,"people"),"records");if(!rs.contains(id)||text(rs[id],"country")!=entry.key()||!has(rs[id]["roles"],"advisor")||!employees.insert(id).second)throw std::invalid_argument("Invalid Council membership.");}}
  if(c.contains("agent_capacity"))for(const auto role:{"adventurer","merchant","priest"})if(!c["agent_capacity"].contains(role)||!c["agent_capacity"][role].is_number_integer()||num(c["agent_capacity"],role)<0||num(c["agent_capacity"],role)>50)throw std::invalid_argument("Invalid agent capacity.");
  if(c.contains("agent_pool")){std::set<std::string> pool;for(const auto& role:c["agent_pool"].items()){if(!role.value().is_array())throw std::invalid_argument("Invalid agent pool.");for(const auto& raw:role.value()){const auto id=raw.get<std::string>();const auto& rs=obj(obj(w,"people"),"records");if(!rs.contains(id)||text(rs[id],"country")!=entry.key()||text(rs[id],"agent_role")!=role.key()||!pool.insert(id).second)throw std::invalid_argument("Invalid agent identity.");}}}
 }

 for(const auto& [tag,c]:obj(w,"countries").items())for(const auto& [target,value]:obj(c,"spy_networks").items())if(!obj(w,"countries").contains(target)||target==tag||!value.is_number()||!std::isfinite(value.get<double>())||value.get<double>()<0||value.get<double>()>100)throw std::invalid_argument("Invalid spy network.");
 for(const auto& item:obj(obj(w,"nation"),"projects").items()){const auto& project=item.value();const auto id=text(project,"advisor"),tag=text(project,"owner");if(!id.empty()){const auto& records=obj(obj(w,"people"),"records");if(!records.contains(id)||text(records[id],"country")!=tag||!has(array(obj(obj(w,"countries"),tag),"employed_advisors"),id)||text(records[id],"advisor_task")!=item.key())throw std::invalid_argument("Invalid saved advisor assignment.");}if(project.contains("claim_quality")&&(!project["claim_quality"].is_number_integer()||num(project,"claim_quality")<1||num(project,"claim_quality")>3))throw std::invalid_argument("Invalid saved claim quality.");}
 refresh(w);if(upgrade)w["log"].push_back("Actor model v1 initialized: up to three paid advisor appointments, three tracked agents per active country. Authority now recovers after conquest; existing owners retained.");
}
inline json advisor(json& w,const std::string& tag,const std::string& action,const std::string& id,const std::string& specialty=""){
 auto& c=w["countries"][tag];if(action=="hire"){
  if(!specialty.empty()&&std::find(advisor_types::names().begin(),advisor_types::names().end(),specialty)==advisor_types::names().end())return systems::result(false,"Unknown advisor type.");
  auto r=people::hire(w,tag,"advisor");if(r.value("ok",false)){auto& p=w["people"]["records"][r["person"].get<std::string>()];p["advisor_trait"]=specialty.empty()?advisor_types::names()[int(people::random(w)*advisor_types::names().size())%advisor_types::names().size()]:specialty;}refresh(w,tag);return r;
 }
 if(!living(w,id)||text(w["people"]["records"][id],"country")!=tag||!has(w["people"]["records"][id]["roles"],"advisor"))return systems::result(false,"Choose a living advisor from your court.");
 auto& employed=c["employed_advisors"];const bool active=has(employed,id);
 if(action=="release"&&!active){
  auto& court=c["court_people"];const auto candidate=std::find(court.begin(),court.end(),id);if(candidate==court.end())return systems::result(false,"This advisor is not in your candidate pool.");
  if(!text(w["people"]["records"][id],"advisor_task").empty())return systems::result(false,"Cancel this advisor's assignment before releasing them.");
  court.erase(candidate);w["people"]["records"][id]["advisor_released_day"]=int(num(w,"day"));refresh(w,tag);return systems::result(true,"Advisor released from the candidate pool; their personal history is retained.");
 }
 if(action=="fire"&&active){if(people::advisor_candidates(w,tag).size()>=3)return systems::result(false,"Candidate pool is full. Release a candidate before dismissing this advisor from the Council.");release_project(w,id);employed.erase(std::find(employed.begin(),employed.end(),id));}
 else if(action=="employ"&&!active&&employed.size()<3){const auto pool=people::advisor_candidates(w,tag);if(std::find(pool.begin(),pool.end(),id)==pool.end())return systems::result(false,"Choose a candidate from your advisor pool.");const auto price=state_finance::price(w,tag,num(obj(obj(w,"country_rules"),"people"),"hire_advisor_cost",25));if(num(c,"treasury")<price)return systems::result(false,"Insufficient treasury for advisor employment.");c["treasury"]=state_finance::money(num(c,"treasury")-price);employed.push_back(id);}
 else return systems::result(false,"Council is full or advisor is already in that state.");refresh(w,tag);return systems::result(true,"Council updated; fired advisors cancel their claim assignment without refund.");
}
inline std::string block(const json& w,const std::string& tag,const std::string& type,const std::string& target){
 const auto& specs=obj(rules(w),"tasks");if(!specs.contains(type))return "Unknown task.";const auto& spec=specs[type];const auto& ps=obj(w,"provinces");const auto& countries=obj(w,"countries");const auto& c=countries[tag];
 if((type=="build_spy_network"||type=="improve_relations"||agent_operations::operation(type))&&!diplomatic_knows(w,tag,target))return unknown_diplomatic_target;
 if(agent_operations::operation(type)){const auto why=agent_operations::block(w,tag,type,target);if(!why.empty())return why;}
 else if(type=="build_spy_network"){if(target==tag||target=="Neutral"||!countries.contains(target)||num(countries[target],"governed_territories")<=0)return "Choose another active country.";if(!diplomatic_knows(w,tag,target))return unknown_diplomatic_target;}
 else if(type=="improve_relations"){if(target==tag||!countries.contains(target)||num(countries[target],"governed_territories")==0||military_detail::war(w,tag,target))return "Choose another active country at peace.";}
 else{
  if(!ps.contains(target)||(type!="explore"&&!state_finance::land(ps[target])))return "Select a land province.";const auto& p=ps[target];const auto owner=text(p,"owner");
  if(type=="explore"){
   if(intelligence_explored(w,target,tag))return "Already explored.";
   bool border=false;for(const auto& n:p.at("neighbors"))if(intelligence_explored(w,n.get<std::string>(),tag))border=true;
   if(!border)return "Choose a district or sea zone adjoining the known map.";
  }else if(!intelligence_explored(w,target,tag))return "Explore the province first.";

  if(type=="colonize"){
   const auto q=settlers::quote(w,tag,target);
   return q.value("active",false)?"Settlers already assigned here.":text(q,"reason");
  }
  else if(type=="improve_claim"){if(owner==tag||!nation_detail::title(p,"claims",tag,static_cast<int>(num(w,"day"))))return "Requires your existing unexpired foreign claim.";if(num(obj(obj(p,"claims"),tag),"quality",2)>=3)return "Claim is already strong.";}
  else if(type=="undermine_fort"){if(owner==tag||owner=="Neutral"||!military_detail::war(w,tag,owner)||num(obj(p,"buildings"),"Fort")<=0)return "Requires an enemy fort during war.";}
  else if(type=="frontier_expedition"){if(owner!="Neutral"||!frontier::member(p))return "Choose a neutral frontier district.";}
  else if(type!="explore"){if(owner!=tag)return "Requires an owned province.";if(type=="lower_unrest"&&num(p,"unrest")<=0)return "No local unrest.";if(type=="infrastructure"&&num(obj(p,"development"),"Infrastructure")>=20)return "Infrastructure is at its task limit.";if(type=="convert"&&num(obj(obj(p,"demographics"),"religions"),text(c,"primary_religion"))>=99.99)return "Population already follows the national religion.";if(type=="market_attraction"&&num(p,"market_attraction_bonus")>=1)return "Market attraction is at its task limit.";if(type=="local_supply"&&num(p,"agent_supply_bonus")>=1)return "Supply is at its task limit.";}
 }
 if(num(c,"treasury")<state_finance::price(w,tag,num(spec,"gold")))return "Insufficient treasury.";
 for(const auto& t:obj(obj(w,"actors"),"tasks"))if(text(t,"owner")==tag&&text(t,"type")==type&&text(t,"target")==target)return "This task is already assigned.";
 if (text(spec,"role") == "merchant" && trade_merchants::route_capacity(w,tag) <= c.value("trade_routes_used",0))
  return "No free merchant. Release a trade route or finish a merchant assignment first.";
 return "";
}
inline json start(json& w,const std::string& tag,const std::string& type,const std::string& target,bool expedition=false){
 if(type=="frontier_expedition"&&!expedition)return systems::result(false,"Commission this assignment through the expedition controls.");
 const auto reason=block(w,tag,type,target);if(!reason.empty())return systems::result(false,reason);const auto& spec=rules(w)["tasks"][type];const auto role=text(spec,"role");if(num(obj(obj(w["countries"][tag],"agent_summary"),role),"available")<=0)return systems::result(false,"No available "+role+".");std::set<std::string> busy;for(const auto& t:w["actors"]["tasks"])busy.insert(text(t,"person"));for(const auto& p:obj(obj(w,"nation"),"projects"))if(!text(p,"agent").empty())busy.insert(text(p,"agent"));std::string id;
 for(const auto& raw:w["countries"][tag]["agent_pool"][role])if(living(w,raw)&&!busy.count(raw)){id=raw;break;}
 if(id.empty() && role=="merchant") id=create_agent(w,tag,role);
 if(id.empty())return systems::result(false,"No available "+role+".");
 const auto colony=type=="colonize"?settlers::quote(w,tag,target):json{};
 const double expansion=type=="explore"?std::clamp(num(w["countries"][tag],"expansion_speed",.1),.1,1.):1.;
 const int duration=type=="colonize"?int(num(colony,"days")):std::max(1,static_cast<int>(std::ceil(num(spec,"days")/(expansion*(1+.08*num(obj(w["people"]["records"][id],"skills"),skill(role)))))));
 const auto key="task-"+std::to_string(w["actors"]["next_id"].get<int>());w["actors"]["next_id"]=w["actors"]["next_id"].get<int>()+1;
 w["actors"]["tasks"][key]={{"id",key},{"owner",tag},{"person",id},{"role",role},{"type",type},{"target",target},{"start_day",w["day"]},{"end_day",static_cast<int>(num(w,"day"))+duration},{"target_owner",text(obj(obj(w,"provinces"),target),"owner")}};
 if(agent_operations::operation(type))w["countries"][tag]["spy_networks"][target]=std::max(0.,num(obj(w["countries"][tag],"spy_networks"),target)-(type=="assassinate_ruler"?50.:20.));
 if(type=="assassinate_ruler")w["actors"]["tasks"][key]["target_person"]=text(obj(w["countries"][target],"household_people"),"ruler");
 if(type=="colonize")settlers::pin(w["actors"]["tasks"][key],colony);
 const double charge=type=="colonize"?num(colony,"cost"):state_finance::price(w,tag,num(spec,"gold"));
 auto& c=w["countries"][tag];c["treasury"]=state_finance::money(num(c,"treasury")-charge);refresh(w,tag);
 if(type=="colonize")return systems::result(true,"Settlers dispatched. Estimated time to control is "+std::to_string(duration)+" days.");
 return systems::result(true,"Agent assigned for "+std::to_string(duration)+" days.");
}
inline json cancel(json& w,const std::string& tag,const std::string& id){auto& tasks=w["actors"]["tasks"];if(!tasks.contains(id)||text(tasks[id],"owner")!=tag)return systems::result(false,"Unknown assignment.");if(text(tasks[id],"type")=="frontier_expedition"){w["frontier_expeditions"].erase(text(tasks[id],"target"));if(w["frontier_expeditions"].empty())w.erase("frontier_expeditions");}tasks.erase(id);refresh(w,tag);return systems::result(true,"Assignment cancelled; agent is available. Costs are not refunded.");}
inline bool daily(json& w,const json& economy=json{}){
 auto& model=w["actors"];if(num(model,"last_day",-1)>=num(w,"day"))return false;model["last_day"]=w["day"];auto& tasks=model["tasks"];
 bool ownership_changed=false;
 for(auto it=tasks.begin();it!=tasks.end();){const auto& t=it.value();const auto tag=text(t,"owner"),type=text(t,"type"),target=text(t,"target");auto& c=w["countries"][tag];const bool intrigue=agent_operations::operation(type),foreign=type=="improve_relations"||type=="build_spy_network"||intrigue;
  bool valid=living(w,text(t,"person"))&&num(c,"governed_territories")>0;
  if(!foreign)valid=valid&&obj(w,"provinces").contains(target)&&text(w["provinces"][target],"owner")==text(t,"target_owner");
  if(type=="improve_claim")valid=valid&&nation_detail::title(w["provinces"][target],"claims",tag,static_cast<int>(num(w,"day")));
  if(type=="undermine_fort")valid=valid&&military_detail::war(w,tag,text(w["provinces"][target],"owner"));
  if(foreign)valid=valid&&num(obj(obj(w,"countries"),target),"governed_territories")>0&&(intrigue||type=="build_spy_network"||!military_detail::war(w,tag,target));
  if(type=="assassinate_ruler")valid=valid&&text(t,"target_person")==text(obj(w["countries"][target],"household_people"),"ruler");
  if(!valid){state_finance::log(w,tag,"Agent assignment cancelled: target or actor is no longer eligible.");it=tasks.erase(it);continue;}
  if(type=="colonize"){
   if(settlers::tick(w,tag,target,it.value(),economy)){
    ownership_changed|=province_owner(w["provinces"][target])==tag;
    it=tasks.erase(it);continue;
   }
   ++it;continue;
  }
  if(type=="frontier_expedition"){++it;continue;}
  if(type=="build_spy_network"){
   auto& network=c["spy_networks"][target];network=std::min(100.,(network.is_number()?network.get<double>():0.)+(1.+.15*num(obj(w["people"]["records"][text(t,"person")],"skills"),"military"))/30.);++it;continue;
  }
  if(num(w,"day")<num(t,"end_day")){++it;continue;}
  if(intrigue){agent_operations::complete(w,t);}
  else if(foreign){auto& rel=w["military"]["relations"][military_detail::pair(tag,target)];rel["opinion"]=std::clamp(num(rel,"opinion")+20.,-200.,200.);}
  else{auto& p=w["provinces"][target];if(type=="improve_claim"){auto& claim=p["claims"][tag];const int quality=std::min(3,static_cast<int>(num(claim,"quality",2))+1);claim["quality"]=quality;claim["expires_day"]=quality==3?json(nullptr):json(static_cast<int>(num(w,"day"))+1825);}
   if(type=="undermine_fort")p["agent_fort_weakened_until"]=static_cast<int>(num(w,"day"))+180;
   if(type=="explore"){
    // Chart a single destination. The fixed-topology sight pass may legitimately
    // skip this day when no armies moved. Remember the discovery now, without
    // granting permanent live vision or revealing its neighbours.
    auto& observer=w["intelligence"]["observers"][tag];
    auto& known=observer["known"];
    if(!has(known,target)){
     known.push_back(target);
     std::sort(known.begin(),known.end());
     observer["seen_owners"][target]=p.at("owner");
     observer["seen_controllers"][target]=text(p,"controller",text(p,"owner"));
     observer["revision"]=static_cast<int>(num(observer,"revision"))+1;
    }
   }

   if(type=="market_attraction")p["market_attraction_bonus"]=std::min(1.,num(p,"market_attraction_bonus")+.1);
   if(type=="local_supply")p["agent_supply_bonus"]=std::min(1.,num(p,"agent_supply_bonus")+.15);
   if(type=="lower_unrest")p["unrest"]=std::max(0.,num(p,"unrest")-15.);
   if(type=="infrastructure")p["development"]["Infrastructure"]=std::min(20,static_cast<int>(num(obj(p,"development"),"Infrastructure"))+1);
   if(type=="convert"){auto& shares=p["demographics"]["religions"];const auto faith=text(c,"primary_religion");double old=num(shares,faith);double fresh=std::min(100.,old+20.);for(auto& part:shares.items())if(part.key()!=faith)part.value()=part.value().get<double>()*(100-fresh)/std::max(.0001,100-old);shares[faith]=fresh;c["religious_dirty"]=true;}
  }
  const auto place=type=="explore"?text(w["provinces"][target],"name",target):target;
  state_finance::log(w,tag,"Completed: "+text(rules(w)["tasks"][type],"name")+" at "+place+".");it=tasks.erase(it);
 }
 // A competitor may have been processed earlier on this same day.
 if(ownership_changed)for(auto it=tasks.begin();it!=tasks.end();){
  if(text(it.value(),"type")=="colonize"&&province_owner(obj(obj(w,"provinces"),text(it.value(),"target")))!="Neutral"){
   state_finance::log(w,text(it.value(),"owner"),"A competing settlement gained control. Adventurer recalled.");
   it=tasks.erase(it);
  }else ++it;
 }
 refresh(w,"",true);
 return ownership_changed;
}
inline std::string decision_geography(const json& w,const std::string& tag,const json& spec){
 if(!campaign_options::allows(w,spec))return "Disabled by the campaign Formables setting.";
 if(spec.contains("map")&&text(spec,"map")!=text(w,"id"))return "Not available in this setting.";
 const auto& c=obj(obj(w,"countries"),tag);
 if(spec.value("requires_japanese_capital",false)&&!jp_shogunate::japanese_capital(w,tag))return "Requires a capital in a Japanese Region.";
 if(spec.contains("formation_pack")&&text(obj(obj(w,"provinces"),text(c,"capital")),"region_pack")!=text(spec,"formation_pack"))return "Capital must be in the formation territory.";
 if(spec.contains("formation_region")&&text(obj(obj(w,"provinces"),text(c,"capital")),"region")!=text(spec,"formation_region"))return "Capital must be in "+text(spec,"formation_region")+".";
 return "";
}
inline std::string decision_block(const json& w,const std::string& tag,const std::string& id){
 const auto& all=obj(obj(w,"country_rules"),"decisions");if(!all.contains(id))return "Unknown decision.";const auto& spec=all[id];const auto& c=w["countries"][tag];
 const auto geography=decision_geography(w,tag,spec);if(!geography.empty())return geography;
 if(spec.value("requires_shogun",false)&&jp_shogunate::holder(w)!=tag)return "Must hold the shogunal title.";
 if(num(spec,"min_land_fraction")>0){int total=0,owned=0;for(const auto& p:obj(w,"provinces"))if(military_detail::national_land(p)){
    if(id=="form_japan" && (frontier::external(p)||text(p,"region_pack")=="korea"))continue;
    ++total;if(text(p,"owner")==tag)++owned;}
  if(!total||owned+1e-9<total*num(spec,"min_land_fraction"))return "Requires 75% of Japanese habitable land provinces ("+std::to_string(owned)+" / "+std::to_string(total)+" owned).";
 }
 if(spec.contains("formation_pack")){
  const auto pack=text(spec,"formation_pack");
  if(text(obj(obj(w,"provinces"),text(c,"capital")),"region_pack")!=pack)return "Capital must be in the formation territory.";
  if(obj(obj(w,"nation"),"subjects").contains(tag))return "Must be independent.";
  int total=0,owned=0;for(const auto& p:obj(w,"provinces"))if(military_detail::national_land(p)&&text(p,"region_pack")==pack){++total;if(text(p,"owner")==tag)++owned;}
  if(!total||owned+1e-9<total*num(spec,"min_region_fraction",.75))return "Requires at least 75% of the formation territory.";
 }
 if(spec.contains("formation_region")){
  const auto region=text(spec,"formation_region");
  if(obj(obj(w,"nation"),"subjects").contains(tag))return "Must be independent.";
  int total=0,owned=0;for(const auto& p:obj(w,"provinces"))if(military_detail::national_land(p)&&text(p,"region")==region){++total;if(text(p,"owner")==tag)++owned;}
  if(!total||owned+1e-9<total*num(spec,"min_region_fraction",.75))return "Requires at least 75% of habitable land in "+region+" ("+std::to_string(owned)+" / "+std::to_string(total)+").";
 }
 if(has(array(c,"completed_decisions"),id))return "Already enacted.";if(!meets_values(c,spec))return "Required Values are not met.";
 if(num(c,"governed_territories")<num(spec,"min_owned"))return "Requires "+std::to_string(static_cast<int>(num(spec,"min_owned")))+" owned provinces.";
 if(spec.contains("tags")&&!has(spec["tags"],tag))return "Not available to this country.";
 for(const auto& p:array(spec,"owned_provinces"))if(text(obj(obj(w,"provinces"),p),"owner")!=tag)return "Requires ownership of "+p.get<std::string>()+".";
 const auto gov=text(spec,"government");if(!gov.empty()&&text(c,"governance")==gov)return "Already using this government.";
 if(id=="form_russia"&&obj(obj(w,"nation"),"subjects").contains(tag))return "Must be independent.";
 if(num(c,"treasury")<state_finance::price(w,tag,num(spec,"gold"))||num(c,"prestige")<state_finance::power(w,tag,num(spec,"prestige")))return "Insufficient treasury or prestige.";return "";
}
inline json decision(json& w,const json& content,const std::string& tag,const std::string& id){const auto why=decision_block(w,tag,id);if(!why.empty())return systems::result(false,why);const auto spec=w["country_rules"]["decisions"][id];auto& c=w["countries"][tag];const auto gov=text(spec,"government");if(!gov.empty()){auto result=country_government(w,content,tag,gov);if(!result.at("ok"))return result;country_law_effects(w,tag);}
 c["treasury"]=state_finance::money(num(c,"treasury")-state_finance::price(w,tag,num(spec,"gold")));c["prestige"]=num(c,"prestige")-state_finance::power(w,tag,num(spec,"prestige"));people::add(c["completed_decisions"],id);
 if(id=="expand_agent_corps")for(auto& value:c["agent_capacity"])value=value.get<int>()+1;
 if(spec.contains("formed_tag")){c["formed_nation"]=spec["formed_tag"];c["name"]=spec["formed_name"];c["short_name"]=spec["formed_name"];}
 if(spec.contains("formed_color")){c["color"]=spec["formed_color"];c["formed_color"]=spec["formed_color"];}
 if(id=="form_russia"){c["formed_nation"]="RUSS";c["name"]="Russia";c["short_name"]="Russia";}
 refresh(w,tag);return systems::result(true,text(spec,"name")+" enacted.");}
inline json view(const json& w,const std::string& tag,const std::string& target){const auto& c=w["countries"][tag];json persons=json::object(),tasks=json::object(),options=rules(w)["tasks"],decisions=obj(obj(w,"country_rules"),"decisions");for(const auto& id:array(c,"court_people"))if(living(w,id))persons[id.get<std::string>()]=people::view_person(w,w["people"]["records"][id.get<std::string>()]);for(const auto& t:obj(obj(w,"actors"),"tasks").items())if(text(t.value(),"owner")==tag)tasks[t.key()]=t.value();
 for(auto& opt:options.items()){
  if(opt.key()=="colonize"){
   auto q=settlers::quote(w,tag,target);
   opt.value()["reason"]=q.value("active",false)?"Settlers already assigned here.":text(q,"reason");
   opt.value()["settlement"]=std::move(q);
  }else opt.value()["reason"]=block(w,tag,opt.key(),target);
 }
 for(auto& item:decisions.items()){item.value()["visible"]=decision_geography(w,tag,item.value()).empty();item.value()["reason"]=decision_block(w,tag,item.key());}return {{"ok",true},{"persons",persons},{"employed",array(c,"employed_advisors")},{"advisor_candidates",people::advisor_candidates(w,tag)},{"advisor_pool_limit",3},{"summary",obj(c,"agent_summary")},{"tasks",tasks},{"options",options},{"decisions",decisions},{"spy_network",num(obj(c,"spy_networks"),target)}};}
// Review the realm's own frontier during its normal monthly planning slot.
// A global province-ID sweep can take decades to reach southern neighbors.
inline bool ai_settlement(json& w,const std::string& tag){
 const auto& c=obj(obj(w,"countries"),tag);
 if(tag==text(w,"player_tag")||tag=="Neutral"||text(w,"id")!="japan_1400"||
    num(obj(obj(c,"agent_summary"),"adventurer"),"available")<1||
    num(c,"bankrupt_until",-1)>num(w,"day"))return false;
 const double reserve=25.+3.*std::max(0.,-num(obj(c,"last_economy_report"),"net"));
 const double budget=num(c,"treasury")-reserve;
 if(budget<num(settlers::rules(w),"gold",30))return false;
 for(const auto& t:obj(obj(w,"actors"),"tasks"))
    if(text(t,"owner")==tag&&text(t,"type")=="colonize")return false;
 const auto& ps=obj(w,"provinces");
 const auto* owned=ContactScope::owned(w,tag);
 ProvinceIds fallback;
 if(!owned){fallback=owned_province_ids(ps,tag);owned=&fallback;}
 if(owned->empty())return false;
 const auto& chart=intelligence_detail::state(w,tag);
 const auto& shared=array(obj(w,"starting_shared_charts"),text(obj(w,"starting_chart_groups"),tag));
 const auto home=text(obj(ps,text(c,"capital")),"region");
 const auto& linked=array(obj(w,"initial_visibility"),home);
 auto charted=[&](const std::string& id,const json& p){
    if(chart.value("initialized",false))return intelligence_explored(w,id,tag);
    const auto region=text(p,"region");
    return !w.value("terra_incognita",false)||(!home.empty()&&(region==home||has(linked,region)))||has(shared,id);
 };
 const std::size_t month=std::size_t(num(w,"day"))/28;
 std::vector<std::string> candidates;
 std::set<std::string> seen;
 auto consider=[&](const std::string& id,const json& p){
    if(candidates.size()<12&&settlers::eligible(p)&&seen.emplace(id).second)candidates.push_back(id);
 };
 for(std::size_t i=0;i<std::min<std::size_t>(32,owned->size())&&candidates.size()<12;++i){
    const auto& origin=ps.at(owned->at((month*31+i)%owned->size()));
    if(!settlers::controls(origin,tag))continue;
    const auto& borders=array(origin,"neighbors");
    for(const auto& edge:borders)if(edge.is_string()){
       const auto& id=edge.get_ref<const std::string&>();
       consider(id,obj(ps,id));
    }
    if(!origin.value("coastal",false)||num(obj(origin,"buildings"),"Harbor")<1)continue;
    for(const auto& edge:borders)if(edge.is_string()){
       const auto& sea=obj(ps,edge.get_ref<const std::string&>());
       if(!sea.value("water",false))continue;
       const auto& shores=array(sea,"neighbors");
       for(std::size_t j=0;j<std::min<std::size_t>(12,shores.size())&&candidates.size()<12;++j){
          const auto& ref=shores[(month*11+j)%shores.size()];if(!ref.is_string())continue;
          const auto& id=ref.get_ref<const std::string&>();const auto& p=obj(ps,id);
          if(settlers::eligible(p)&&p.value("coastal",false)&&settlers::distance(p,origin)<=num(settlers::rules(w),"sea_range",500.)&&charted(id,p))consider(id,p);
       }
    }
 }
 std::string best;
 double score=std::numeric_limits<double>::max();
 for(const auto& id:candidates){
    const auto terms=settlers::quote(w,tag,id);
    if(!terms.value("available",false)||num(terms,"cost")>budget)continue;
    const auto& donor=ps.at(text(terms,"donor"));
    if(3.*(num(terms,"required")-num(terms,"sent"))>num(donor,"rural"))continue;
    const double value=num(terms,"days")+2.*num(terms,"cost");
    if(value<score){score=value;best=id;}
 }
 return !best.empty()&&start(w,tag,"colonize",best).value("ok",false);
}
inline void ai(json& w,const json& content,const std::string& tag){if(tag==text(w,"player_tag"))return;auto& c=w["countries"][tag];if(decision_block(w,tag,"form_japan").empty())decision(w,content,tag,"form_japan");if(num(c,"treasury")>500)for(const auto& dec:obj(obj(w,"country_rules"),"decisions").items())if((dec.key()=="expand_agent_corps"||dec.key()=="form_russia"||dec.value().contains("formed_tag"))&&decision_block(w,tag,dec.key()).empty()){decision(w,content,tag,dec.key());break;}
 if(array(c,"employed_advisors").size()<3&&num(c,"treasury")>100)for(const auto& id:array(c,"court_people"))if(living(w,id)&&has(w["people"]["records"][id.get<std::string>()]["roles"],"advisor")&&!has(array(c,"employed_advisors"),id)){advisor(w,tag,"employ",id);break;}
 if(num(obj(obj(c,"agent_summary"),"adventurer"),"available")>0&&num(c,"treasury")>200){
  int checked=0;for(const auto& [target,other]:obj(w,"countries").items()){if(++checked>64)break;if(!military_detail::war(w,tag,target)&&military_detail::opinion(w,tag,target)>-50)continue;
   if(!diplomatic_knows(w,tag,target))continue;
   for(const auto type:{"steal_technology","assassinate_ruler","build_spy_network"})if(block(w,tag,type,target).empty()&&start(w,tag,type,target).value("ok",false))return;
  }
 }
 for(auto it=w["actors"]["tasks"].begin();it!=w["actors"]["tasks"].end();++it)if(text(it.value(),"owner")==tag&&text(it.value(),"type")=="build_spy_network"&&num(obj(c,"spy_networks"),text(it.value(),"target"))>=65){w["actors"]["tasks"].erase(it);refresh(w,tag);break;}
 if(ai_settlement(w,tag))return;
 int reviewed=0;const auto& ps=obj(w,"provinces");auto it=ps.begin();if(!ps.empty())std::advance(it,static_cast<int>(num(w,"day"))%ps.size());
 for(int n=0;n<64&&n<static_cast<int>(ps.size());++n){if(it==ps.end())it=ps.begin();const auto id=it.key();++it;
  // Eliminate impossible locations before running the full task validator.
  // Keep the original iteration order, costs and RNG for eligible targets.
  const auto& p=ps.at(id);
  const auto& owner=province_owner(p);
  const bool home=owner==tag;
  const bool colony=owner=="Neutral";
  const bool claim=!home && obj(p,"claims").contains(tag);
  const bool fort=!home && !colony && num(obj(p,"buildings"),"Fort")>0;
  if(!home && !claim && !fort)continue;
  for(const auto type:{"lower_unrest","convert","market_attraction","local_supply","infrastructure","improve_claim","undermine_fort"}){
   const std::string_view job(type);
   if(job=="improve_claim"?!claim:job=="undermine_fort"?!fort:!home)continue;
   const auto role=text(rules(w)["tasks"][type],"role");if(num(obj(obj(c,"agent_summary"),role),"available")<=0)continue;
   if(block(w,tag,type,id).empty()&&start(w,tag,type,id).at("ok"))return;
  }
 }
 if(num(obj(obj(c,"agent_summary"),"merchant"),"available")>0)for(const auto& other:obj(w,"countries").items()){if(++reviewed>24)break;if(block(w,tag,"improve_relations",other.key()).empty()&&start(w,tag,"improve_relations",other.key()).at("ok"))return;}
}
} // namespace wc::actors
