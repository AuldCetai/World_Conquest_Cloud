#pragma once
#include "japan_shogunate.hpp"
#include "japan_event_effects.hpp"
#include "people.hpp"
#include "campaign_options.hpp"
#include <cstdio>
// Authored dates are immutable rules; only receipts, resolved actors and timed
// modifiers are saved. No background RNG, hard-coded historical ruler or clan.
namespace wc::japan_timeline {
using systems::json;using systems::obj;using systems::num;using systems::text;
inline std::string stamp(const json& w){char b[16];const auto& d=obj(w,"date");std::snprintf(b,sizeof(b),"%04d-%02d-%02d",int(num(d,"year",1400)),int(num(d,"month",1)),int(num(d,"day",1)));return b;}
inline int month(const json& w){return (int(num(obj(w,"date"),"year",1400))-1400)*12+int(num(obj(w,"date"),"month",1));}
inline bool eligible(const json& w,const std::string& tag){return tag!="Neutral"&&jp_shogunate::japanese_capital(w,tag)&&!obj(obj(w,"countries"),tag).value("eliminated",false);}
inline std::string name(const json& w,const std::string& tag){const auto& c=obj(obj(w,"countries"),tag);return text(c,"short_name",text(c,"name","an independent realm"));}
inline std::string ruler(const json& w,const std::string& tag){const auto& c=obj(obj(w,"countries"),tag);const auto id=text(obj(c,"household_people"),"ruler");return text(obj(obj(obj(w,"people"),"records"),id),"name",name(w,tag)+"'s ruler");}
inline void replace(std::string& value,const std::string& key,const std::string& replacement){std::size_t n=0;const auto token="{"+key+"}";while((n=value.find(token,n))!=std::string::npos){value.replace(n,token.size(),replacement);n+=replacement.size();}}
inline std::string render(std::string value,const json& labels){for(const auto& item:labels.items())if(item.value().is_string())replace(value,item.key(),item.value().get<std::string>());return value;}
inline void initialize(json& w,bool fresh){
 if(w.contains("japan_history")){if(!w["japan_history"].is_object()||w["japan_history"].value("version",0)!=1||!obj(w,"japan_history").contains("records")||!w["japan_history"]["records"].is_object())throw std::invalid_argument("Invalid historical timeline state.");return;}
 w["japan_history"]={{"version",1},{"records",json::object()},{"baseline_date",fresh?"1400-01-01":stamp(w)},{"legacy",!fresh}};
}
inline std::string locate(const json& w,const std::string& site){
 const auto& ps=obj(w,"provinces");
 const std::map<std::string,std::vector<std::string>> aliases={{"edo",{"Edo","Tokyo"}},{"himeji",{"Himeji"}},{"kamakura",{"Kamakura"}},{"kaga",{"Kaga","Kanazawa"}}};
 auto a=aliases.find(site);if(a!=aliases.end())for(const auto& wanted:a->second)for(const auto& [id,p]:ps.items())if(text(p,"name")==wanted&&military_detail::national_land(p))return id;
 if(site=="yamashiro"&&ps.contains(jp_shogunate::kyoto))for(const auto& n:military_detail::array(ps.at(jp_shogunate::kyoto),"neighbors")){const auto id=n.get<std::string>();const auto& p=obj(ps,id);if(id!=jp_shogunate::kyoto&&text(p,"region")=="Kansai"&&military_detail::national_land(p)&&eligible(w,text(p,"owner")))return id;}
 const auto region=site=="edo"||site=="kamakura"?"Kanto":site=="himeji"||site=="yamashiro"?"Kansai":"Chubu";
 for(const auto& [id,p]:ps.items())if(text(p,"region")==region&&military_detail::national_land(p)&&eligible(w,text(p,"owner")))return id;
 return {};
}
inline std::vector<std::string> strongest(const json& w,const std::set<std::string>& regions,const std::string& exclude={}){
 std::map<std::string,double> scores;for(const auto& p:obj(w,"provinces"))if(military_detail::national_land(p)&&regions.count(text(p,"region"))&&eligible(w,text(p,"owner"))&&text(p,"owner")!=exclude){double d=1;for(const auto& v:obj(p,"development"))if(v.is_number())d+=v.get<double>();scores[text(p,"owner")]+=d;}
 std::vector<std::string> result;for(const auto& [tag,value]:scores)result.push_back(tag);std::sort(result.begin(),result.end(),[&](const auto& a,const auto& b){return scores[a]!=scores[b]?scores[a]>scores[b]:a<b;});return result;
}
inline json actors(const json& w){
 json a=json::object();auto shogun=jp_shogunate::holder(w);if(eligible(w,shogun))a["shogun"]=shogun;
 const auto east=strongest(w,{"Kanto"},shogun);if(!east.empty())a["rival"]=east.front();
 const auto south=strongest(w,{"Kansai","Chugoku","Shikoku","Kyushu and islands"},shogun);if(!south.empty())a["southern_a"]=south[0];if(south.size()>1)a["southern_b"]=south[1];
 const auto emperor=text(obj(w,"mandate_state"),"holder");if(!emperor.empty())a["china"]=emperor;
 for(const auto& [tag,c]:obj(w,"countries").items()){
  const auto& home=obj(obj(w,"provinces"),text(c,"capital"));
  if(text(home,"region_pack")=="korea"&&!c.value("eliminated",false)){if(!a.contains("korea")||num(c,"governed_territories")>num(obj(obj(w,"countries"),a.at("korea")),"governed_territories"))a["korea"]=tag;}
  if(text(home,"continent")=="Europe"&&!c.value("eliminated",false))for(const auto& [jp,jc]:obj(w,"countries").items())if(eligible(w,jp)&&diplomatic_knows(w,tag,jp)){a["european"]=tag;break;}
 }
 return a;
}
inline json labels(const json& w,const std::string& tag,const json& resolved,const std::string& site){
 json l={{"nation",name(w,tag)},{"ruler",ruler(w,tag)},{"capital",text(obj(obj(w,"provinces"),text(obj(obj(w,"countries"),tag),"capital")),"name","the capital")}};
 for(const auto key:{"shogun","rival","southern_a","southern_b","china","korea","european"}){const auto id=text(resolved,key);l[key]=id.empty()?(std::string(key)=="european"?"Overseas Merchants":"the vacant court"):name(w,id);l[std::string(key)+"_ruler"]=id.empty()?"the absent ruler":ruler(w,id);}
 for(const auto key:{"edo","kamakura","himeji"})l[std::string(key)+"_place"]=text(obj(obj(w,"provinces"),locate(w,key)),"name","the eastern settlement");
 const auto& p=obj(obj(w,"provinces"),site);const auto owner=text(p,"owner");l["site"]=text(p,"name","the local district");l["site_owner"]=name(w,owner);l["site_ruler"]=ruler(w,owner);return l;
}
inline double christian_share(const json& w){double total=0,mass=0;for(const auto& p:obj(w,"provinces"))if(military_detail::national_land(p)&&eligible(w,text(p,"owner"))){const auto pop=num(p,"urban")+num(p,"rural");total+=pop;for(const auto& [faith,share]:obj(obj(p,"demographics"),"religions").items())if(faith.find("Christian")!=std::string::npos&&share.is_number())mass+=pop*share.get<double>()/100.;}return total>0?100.*mass/total:0.;}
inline std::pair<std::string,std::string> conflict(const json& e,const json& a){const auto type=text(e,"conflict");if(type=="southern")return {text(a,"southern_a"),text(a,"southern_b")};if(type=="korea")return {text(a,"shogun"),text(a,"korea")};return {text(a,"shogun"),text(a,"rival")};}
inline std::string condition(const json& w,const json& e,const json& a,const std::string& site){
 if(e.contains("site")&&(site.empty()||!eligible(w,text(obj(obj(w,"provinces"),site),"owner"))))return "No eligible Japanese-capital owner at this location.";
 if(text(e,"roles")=="southern_rivals"&&(!a.contains("southern_a")||!a.contains("southern_b")))return "Two distinct southern powers are required.";
 if(text(e,"roles")=="kanto_rival"&&(!a.contains("shogun")||!a.contains("rival")))return "A shogun and an eastern rival are required.";
 if(text(e,"roles")=="coup"&&(!a.contains("shogun")||!a.contains("southern_a")||!jp_service::court_member(w,text(a,"southern_a"))))return "A shogun and an eligible southern court member are required.";
 const auto type=text(e,"condition");
 if(type=="weak_shogun"){const auto shogun=text(a,"shogun");if(shogun.empty()||!a.contains("rival")||num(obj(obj(w,"countries"),shogun),"legitimacy",100)>=60)return "The shogun must have legitimacy below60 and an eastern rival.";}
 if(type=="christian_share"&&christian_share(w)<5.)return "At least5% Christian population is required.";
 if(type=="nanban_started"&&!obj(obj(obj(w,"japan_history"),"records"),"european_arrival_1543").contains("fired"))return "Overseas contact has not begun.";
 if(type=="korea_invasion"){
  const auto shogun=text(a,"shogun");if(shogun.empty()||!a.contains("korea"))return "A Japanese shogun and a surviving Korean realm are required.";
  int total=0,owned=0;for(const auto& p:obj(w,"provinces"))if(military_detail::national_land(p)&&!frontier::external(p)&&text(p,"region_pack")!="korea"&&text(p,"region_pack")!="ryukyu"){++total;if(text(p,"owner")==shogun)++owned;}
  if(!total||owned*2<total)return "The shogun must own at least50% of Japanese land.";
  const auto target=text(a,"korea");const auto plan=military_war_preview(w,shogun,target,"no_cb",json());if(!plan.value("valid",false))return "No legal invasion: "+text(plan,"reason");
 }
 return {};
}
inline void refresh(json& w){
 std::map<std::string,json> factors;
 for(auto& [tag,c]:w["countries"].items()){
  double production=0,food=0,growth=0,trade=0;auto found=c.find("history_modifiers");if(found==c.end())continue;auto& modifiers=*found;if(!modifiers.is_object())throw std::invalid_argument("Invalid historical modifier ledger.");
  for(auto it=modifiers.begin();it!=modifiers.end();)if(num(it.value(),"expires_month")<=month(w))it=modifiers.erase(it);else{production+=num(it.value(),"production_pct");food+=num(it.value(),"food_pct");growth+=num(it.value(),"growth_pct");trade+=num(it.value(),"trade_pp");++it;}
  if(eligible(w,tag)&&!modifiers.empty())factors[tag]={{"production",std::max(.1,1+production/100.)},{"food",std::max(.1,1+food/100.)},{"growth",std::max(0.,1+growth/100.)}};
  c["history_trade_pp"]=eligible(w,tag)?trade:0.;
 }
 for(auto& p:w["provinces"]){const auto owner=text(p,"owner");auto found=factors.find(owner);if(found==factors.end()){for(const auto key:{"history_owner","history_production_multiplier","history_food_multiplier","history_growth_multiplier"})p.erase(key);continue;}const auto& f=found->second;p["history_owner"]=owner;p["history_production_multiplier"]=num(f,"production",1.);p["history_food_multiplier"]=num(f,"food",1.);p["history_growth_multiplier"]=num(f,"growth",1.);}
}
inline std::string new_realm(json& w,const json& spec,const std::string& site){
 if(site.empty())return {};auto& p=w["provinces"][site];const auto former=text(p,"owner"),tag=text(spec,"tag");if(!eligible(w,former)||w["countries"].contains(tag))return {};
 // Derive economic defaults, not court identities/claims/old timers. Geography
 // stays unchanged. A new dormant-independent state owns this existing cell.
 auto c=w["countries"][former];for(const auto key:{"household_people","household","court_people","employed_advisors","reforms","reform_days","completed_decisions","jp_event_modifiers","history_modifiers","diplomatic_actions","loans","dynasty","dynasty_id","starting_ruler","formed_nation","formed_color","household_actions","clan_household","spy_networks","agent_summary","agent_progress","agent_pool","agent_capacity","overlord","subject_kind"})c.erase(key);
 c["name"]=spec.at("name");c["short_name"]=spec.at("name");c["color"]=spec.at("color");c["formed_color"]=spec.at("color");c["capital"]=site;c["tag"]=tag;c["id"]=tag;c["flag_texture"]="res://Assets/flags/vector/NEUT.png";c["government_type"]=spec.at("government_type");c["governance"]=spec.at("governance");c["government"]=obj(obj(w["country_rules"],"government_bases"),text(spec,"government_type"));c["household"]=json::object();c["household_people"]=json::object();c["court_people"]=json::array();c["employed_advisors"]=json::array();c["treasury"]=50.;c["manpower"]=0;c["legitimacy"]=50.;c["stability"]=60.;c["eliminated"]=false;c["playable"]=true;c["index"]=int(w["countries"].size());c["historical_revolt"]=true;
 w["countries"][tag]=std::move(c);p["owner"]=tag;p["controller"]=tag;p["cores"][tag]={{"since_day",w.at("day")}};p["occupation"]=json();p["authority"]=50.;
 const auto family=people::service_family(w,tag);const auto person=people::create(w,tag,"","ruler",int(num(obj(w,"date"),"year"))-40,family);w["countries"][tag]["household_people"]["ruler"]=person;people::add(w["countries"][tag]["court_people"],person);
 country_initialize(w,w["country_rules"]);military_reconcile_capitals(w);return tag;
}
class Catalog {
 json book_=json::object();
public:
 void configure(const json& book){book_=book;if(!book_.empty()&&(book_.value("schema",0)!=1||!book_.contains("events")))throw std::invalid_argument("Invalid Japan historical catalogue.");}
 bool enabled()const{return !book_.empty();}
 json view(const json& w)const{
  json rows=json::array();const auto today=stamp(w),tag=text(w,"player_tag");const auto a=actors(w);
  for(auto e:book_.value("events",json::array())){const auto id=text(e,"id"),site=locate(w,text(e,"site"));const auto l=labels(w,tag,a,site);e["title"]=render(text(e,"title"),l);e["description"]=render(text(e,"description"),l);const auto& saved=obj(obj(obj(w,"japan_history"),"records"),id);e["status"]=text(saved,"status",text(e,"date")>today?"future":"pending");e["reason"]=text(saved,"reason");if(saved.contains("actors"))e["resolved_actors"]=saved.at("actors");rows.push_back(std::move(e));}
  return {{"ok",true},{"date",today},{"events",rows},{"historical_enabled",campaign_options::choice(w,"world_events","random")=="historical"},{"eligible",eligible(w,tag)},{"end_date","1603-03-24"}};
 }
 void advance(json& w)const{
  if(!enabled()||text(w,"id")!="japan_1400")return;initialize(w,false);
  const auto today=stamp(w);bool dirty=false;const bool historical=campaign_options::choice(w,"world_events","random")=="historical";
  if(!historical)return;
  auto& state=w["japan_history"];if(text(state,"checked")==today)return;state["checked"]=today;
  std::vector<std::string> audience;for(const auto& [tag,c]:w["countries"].items())if(eligible(w,tag))audience.push_back(tag);
  if(audience.empty())return;
  for(const auto& e:book_.at("events")){
   const auto id=text(e,"id"),date=text(e,"date"),end=text(e,"past_date",date.substr(0,4)+"-12-31");auto& receipt=state["records"][id];if(!receipt.is_object())receipt=json::object();
   if(receipt.contains("fired")||text(receipt,"status")=="expired"||text(receipt,"status")=="past_unplayed"||today<date)continue;
   if(date<text(state,"baseline_date")){receipt={{"status","past_unplayed"},{"reason","Predates the historical framework in this saved campaign."}};continue;}
   if(today>end){receipt={{"status","expired"},{"reason","The event window closed without suitable conditions."}};continue;}
   // Reconsider conditional windows monthly; exact dated events are checked
   // on their first due day. There are only21 catalogue entries, no RNG draws.
   if(receipt.contains("checked_month")&&receipt.at("checked_month")==month(w))continue;
   receipt["checked_month"]=month(w);const auto a=actors(w);const auto site=e.contains("site")?locate(w,text(e,"site")):std::string{};
   const auto reason=condition(w,e,a,site);if(!reason.empty()){receipt["status"]="blocked";receipt["reason"]=reason;continue;}
   const auto labels_before=labels(w,text(w,"player_tag"),a,site);
   receipt["fired"]=today;receipt["status"]="occurred";receipt["actors"]=a;receipt["reason"]="";
   json impacted=json::array();const auto& fx=obj(e,"effects");
   for(const auto& tag:audience){if(!site.empty()&&text(obj(obj(w,"provinces"),site),"owner")!=tag)continue;auto& c=w["countries"][tag];impacted.push_back(tag);
    if(!fx.empty()){c["history_modifiers"][id]={{"name",render(text(e,"title"),labels(w,tag,a,site))},{"expires_month",month(w)+int(num(e,"duration_months",60))},{"production_pct",num(fx,"production_pct")},{"food_pct",num(fx,"food_pct")},{"growth_pct",num(fx,"growth_pct")},{"trade_pp",num(fx,"trade_pp")}};c["stability"]=std::clamp(num(c,"stability",75)+num(fx,"stability"),0.,100.);if(fx.contains("embellishment")){auto& nob=c["estates"]["nobility"];nob["embellishment"]=std::clamp(num(nob,"embellishment",10)+num(fx,"embellishment"),0.,100.);systems::estate_weights(c);}dirty=true;}
   }
   const auto shogun=text(a,"shogun");if(!shogun.empty()&&fx.contains("shogun_legitimacy")){auto& c=w["countries"][shogun];c["legitimacy"]=std::clamp(num(c,"legitimacy",50)+num(fx,"shogun_legitimacy"),0.,100.);for(const auto role:{"ruler","heir"}){const auto person=text(obj(c,"household_people"),role);if(obj(obj(w,"people"),"records").contains(person)){auto& p=w["people"]["records"][person];p["legitimacy"]=std::clamp(num(p,"legitimacy",50)+num(fx,"shogun_legitimacy"),0.,100.);}}}
   if(!site.empty()&&fx.contains("fort")){auto& p=w["provinces"][site];const int old=int(num(obj(p,"buildings"),"Fort"));const int cap=jp_effects::Scope::active?int(num(obj(obj(jp_effects::Scope::active->economy,"buildings"),"Fort"),"max_level",5)):5;p["buildings"]["Fort"]=std::max(old,std::min(cap,old+1));people::add(p["building_order"],"Fort");}
   if(e.contains("new_realm")){const auto new_tag=new_realm(w,e.at("new_realm"),site);receipt["created_tag"]=new_tag;dirty|=!new_tag.empty();}
   if(e.contains("conflict")){const auto [left,right]=conflict(e,a);if(!left.empty()&&!right.empty()&&eligible(w,left)&&(text(e,"conflict")=="korea"||eligible(w,right))){auto result=military_declare_war(w,left,right,"no_cb",json());receipt["conflict_started"]=result.value("ok",false);receipt["conflict_reason"]=text(result,"message");}}
   if(text(e,"hook")=="shogunal_coup"&&!shogun.empty()&&a.contains("southern_a")){const auto next=text(a,"southern_a");if(eligible(w,next)&&jp_service::court_member(w,next)){auto& court=w["ronin_court"]["court"];court["title_holder"]=next;court["shogun_person"]=text(obj(w["countries"][next],"household_people"),"ruler");receipt["new_shogun"]=next;}}
   receipt["audience"]=impacted;
   const auto player=text(w,"player_tag");if(eligible(w,player)&&text(e,"hook")!="campaign_end"){
    const auto title=render(text(e,"title"),labels_before);std::string description=render(text(e,"description"),labels_before);std::string outcome_notes;
    const std::map<std::string,std::string> captions={{"growth_pct","Population growth (%)"},{"production_pct","Production (%)"},{"food_pct","Food production (%)"},{"trade_pp","Trade income (percentage points)"},{"stability","Stability"},{"embellishment","Samurai embellishment (percentage points)"},{"shogun_legitimacy","Current shogunal household legitimacy"},{"fort","Fort level"}};
    for(const auto& [key,v]:fx.items())outcome_notes+=captions.at(key)+": "+(v.get<double>()>0?"+":"")+v.dump()+"\n";
    if(!fx.empty())outcome_notes+="Timed effects last "+std::to_string(int(num(e,"duration_months",60)))+" months. One-time changes apply immediately.";
    if(receipt.contains("conflict_started")&&!receipt.value("conflict_started",false))description+="\nThe political crisis did not produce a legal new war in the current diplomatic situation.";
    w["events"]["pending"].push_back({{"type","notice"},{"heading",text(e,"kind")=="world"?"World Event":"Event"},{"title",title},{"description",description},{"effect_tooltip",outcome_notes},{"timeline_id",id},{"timeline_art",text(e,"art")}});
   }
  }
  if(dirty||int(num(obj(w,"date"),"day"))==1)refresh(w);
  // Contact precedes missionaries. One modest coastal foothold, once, in1549.
  auto& contact=state["records"]["european_arrival_1543"];if(contact.contains("fired")&&!contact.value("mission_foothold",false)&&today>="1549-01-01"){
   for(auto& p:w["provinces"])if(military_detail::national_land(p)&&eligible(w,text(p,"owner"))&&num(obj(p,"buildings"),"Harbor")>0){auto& shares=p["demographics"]["religions"];for(auto& part:shares)if(part.is_number())part=part.get<double>()*.99;shares["Catholic Christianity"]=num(shares,"Catholic Christianity")+1.;w["countries"][text(p,"owner")]["religious_dirty"]=true;break;}contact["mission_foothold"]=true;
  }
 }
};
} // namespace wc::japan_timeline
