#pragma once
#include "frontier.hpp"
#include "diplomatic_knowledge.hpp"
#include "sim_jobs.hpp"
// Native C++17 campaign port. Source: v235 core/{manpower,movement,
// military_logistics,campaign_combat,campaign_attrition,war_campaign}.py.
// Population is deliberately not deducted by recruitment: source behavior.
// Trade type 1 is the default: ducat equipment, Armory force limit, Farm supply.
// Fidelity note: retreating transit continues fighting at its origin, matching
// v235 physical-presence rules. CB validation, coalition/subject calls and
// configured treaty behavior are native; negotiated settlement is in peace.hpp.
#include "manpower.hpp"
#include "japan_shogunate.hpp"
#include "japan_roads.hpp"
#include "japan_irrigation.hpp"
#include "japan_units.hpp"
#include "japan_dutch_settlement.hpp"
#include "province_index.hpp"
#include "mandate_effects.hpp"
#include <nlohmann/json.hpp>
#include <algorithm>
#include <cmath>
#include <cctype>
#include <cstdint>
#include <deque>
#include <map>
#include <queue>
#include <optional>
#include <set>
#include <string>
#include <string_view>
#include <vector>

namespace wc {
using json = nlohmann::json;
namespace military_detail {
inline const json& empty_object() { static const json v=json::object(); return v; }
inline const json& empty_array() { static const json v=json::array(); return v; }
inline int number(const json& j,std::string_view k,int fallback=0) {
    auto it=j.find(k); return it!=j.end() && it->is_number() ? static_cast<int>(it->get<double>()) : fallback;
}
inline double real(const json& j,std::string_view k,double fallback=0.) {
    auto it=j.find(k); return it!=j.end() && it->is_number() ? it->get<double>() : fallback;
}
inline std::string str(const json& j,std::string_view k,const std::string& fallback="") {
    auto it=j.find(k); return it!=j.end() && it->is_string() ? it->get<std::string>() : fallback;
}
inline const json& object(const json& j,std::string_view k) {
    auto it=j.find(k); return it!=j.end() && it->is_object() ? *it : empty_object();
}
inline const json& array(const json& j,std::string_view k) {
    auto it=j.find(k); return it!=j.end() && it->is_array() ? *it : empty_array();
}
// Shared borders govern diplomacy and vision. A regional transport chart can
// independently limit marches, supply and withdrawal to roads and ferries.
inline const json& travel_neighbors(const json& p) {
    const auto roads=p.find("travel_neighbors");
    return roads!=p.end() && roads->is_array() ? *roads : array(p,"neighbors");
}
inline int day(const json& w) { return number(object(w,"military"),"current_day",number(w,"day",number(w,"turn",0))); }
inline bool land(const json& p) {
    return p.value("habitable",true) && !p.value("impassable",false) && !p.value("uninhabited",false)
        && state_finance::text_view(p,"terrain")!="Ocean" && state_finance::text_view(p,"terrain")!="Sea Zone";
}
// Nation survival follows the campaign's habitable flag, not army pathfinding
// restrictions (impassable or uninhabited tiles can still be legally owned).
inline bool national_land(const json& province) {
    return province.value("habitable", false);
}
inline bool neutral(const std::string& owner) {
    return owner.empty() || owner=="Neutral" || owner=="neutral" || owner=="NEU" || owner=="---";
}
inline std::string pair(const std::string& a,const std::string& b) { return a<b ? a+"|"+b : b+"|"+a; }
inline const std::string& controller(const json& p) {
    // Defer the owner lookup until needed. A valid controller is present on
    // nearly every province, including occupied land.
    const auto host=p.find("controller");
    if(host!=p.end() && host->is_string())return host->get_ref<const std::string&>();
    const auto owner=p.find("owner");
    static const std::string none;
    return owner!=p.end() && owner->is_string()?owner->get_ref<const std::string&>():none;
}
inline bool war(const json& w,const std::string& a,const std::string& b) {
    if(a==b || a.empty() || b.empty()) return false;
    if((a=="Neutral"||b=="Neutral")&&!object(object(w,"nation"),"rebellions").empty())return true;
    const auto& relations=object(object(w,"military"),"relations");
    auto it=relations.find(pair(a,b)); return it!=relations.end() && str(*it,"status")=="war";
}
inline bool disloyal_subject(const json& w,const std::string& tag);
// Old saves use a mutual deadline. New grants are keyed by the country whose
// troops may cross. Both deadlines are inclusive and can overlap.
inline int access_treaty_until(const json& relation,const std::string& beneficiary) {
    return std::max(number(relation,"access_until",-1),number(object(relation,"access_grants"),beneficiary,-1));
}
inline bool access(const json& w,const std::string& a,const std::string& b) {
    if(a==b) return true;
    const auto& contracts=object(object(w,"nation"),"subjects");
    std::set<std::string> visited;auto subject=b;while(contracts.contains(subject)&&visited.insert(subject).second){subject=str(contracts.at(subject),"overlord");if(subject==a)return true;}
    auto vassal_root=[&](std::string owner){std::set<std::string> seen;const auto& primary=object(object(w,"nation"),"subjects");const auto& contracts=primary.empty()?object(object(w,"military"),"subjects"):primary;while(contracts.contains(owner)&&is_military_subject(str(contracts.at(owner),"kind"))){if(!seen.insert(owner).second)return std::string{};owner=str(contracts.at(owner),"overlord");}return owner;};
    const auto hierarchy=vassal_root(a);if(!hierarchy.empty()&&hierarchy==vassal_root(b))return true;
    const auto& rel=object(object(w,"military"),"relations"); auto it=rel.find(pair(a,b));
    return it!=rel.end() && (str(*it,"status")=="alliance" || access_treaty_until(*it,a)>=day(w));
}
inline bool allowed(const json& w,const std::string& province,const std::string& owner) {
    const auto& ps=object(w,"provinces"); auto it=ps.find(province);
    if(it==ps.end() || !land(*it)) return false;
    const auto legal=str(*it,"owner"); if(neutral(legal)) return true;
    auto permitted = [&](const std::string& tag) { return tag==owner || war(w,owner,tag) || access(w,owner,tag); };
    const auto host = controller(*it);
    return permitted(legal) && (legal==host || permitted(host));
}
inline bool live(const json& a) { const auto status=state_finance::text_view(a,"status");return status!="disbanded" && status!="merged"; }
inline int men(const json& a) { int n=0; for(const auto& r:array(a,"regiments")) n+=std::max(0,number(r,"men")); return n; }
inline void update(json& a) {
    json counts={{"infantry",0},{"cavalry",0},{"artillery",0}}; int n=0;
    for(const auto& r:array(a,"regiments")) if(number(r,"men")>0) { n+=number(r,"men"); const auto u=str(r,"unit"); if(japan_units::find(u)) counts[u]=number(counts,u)+1; }
    a["composition"]=counts; a["men"]=n;
    if(n==0) { a["status"]="disbanded"; a.erase("movement"); }
}
inline double morale(const json& a) {
    double weighted=0.; int count=0; for(const auto& r:array(a,"regiments")) {const int n=number(r,"men");count+=n;weighted+=n*real(r,"morale",1.);}
    return count ? weighted/count : 0.;
}
struct Unit {int gold,food,iron,training,travel;double monthly,daily;};
inline Unit unit(const std::string& type) {
    const auto* entry=japan_units::find(type);
    if(!entry)return {12,1,0,10,10,1.,.1};
    // The value economy already adds an equipment fee to the resource price.
    // Keep traditional resource costs for existing non-Japan campaigns.
    const int equipment=type=="infantry"?2:type=="cavalry"?5:8;
    const int gold=japan_units::standard(type)||type=="matchlock"?entry->gold-equipment:entry->gold;
    return {gold,entry->battery()?0:1,entry->battery()?2:entry->mounted()||entry->firearm?1:0,
            entry->days,entry->travel,entry->upkeep,entry->daily};
}
inline std::string lower_unit(std::string u) {
    if(u=="Matchlock")u="matchlock";if(u=="Infantry")u="infantry";if(u=="Cavalry")u="cavalry";if(u=="Artillery")u="artillery";return u;
}
inline bool valid_unit(const std::string& u) {return japan_units::find(u)!=nullptr;}
inline bool unit_tech(const json& country,const char* id) {
    if(!*id)return true;
    if(std::string_view(id)=="JP_MIL_07" && real(object(country,"jp_tech_effects"),"unlock_matchlock_units")>=1.)return true;
    const auto& known=array(country,"technologies");
    return std::find(known.begin(),known.end(),id)!=known.end();
}
inline bool unit_available(const json& w,const std::string& tag,const std::string& type) {
    if(str(w,"id")!="japan_1400")return japan_units::standard(type);
    const auto* entry=japan_units::find(type);
    const auto& c=object(object(w,"countries"),tag);
    return entry && unit_tech(c,entry->primary) && unit_tech(c,entry->secondary);
}
inline std::string requirements(const japan_units::Entry& entry,const json* country=nullptr) {
    std::string text;
    for(const char* id:{entry.primary,entry.secondary}){
        if(!*id || (country && unit_tech(*country,id)))continue;
        if(!text.empty())text+=" + ";
        text+=japan_units::requirement_name(id);
    }
    return text;
}
inline std::string unavailable_message(const json& w,const std::string& tag,const std::string& type) {
    const auto* u=japan_units::find(type);
    if(!u || str(w,"id")!="japan_1400")return "Unavailable in this campaign.";
    return "Research "+requirements(*u,&object(object(w,"countries"),tag))+" first.";
}
inline constexpr int regiment_size = 200;
inline constexpr int recruitment_limit = 5;
inline int level(const json& p,const std::string& key) {
    const auto& b=object(p,"buildings"); return std::max(0,number(b,key));
}
inline int military_buildings(const json& p,bool japan) {
    if(!japan)return 200*level(p,"Armory");
    int n=0;
    for(const auto& [key,count]:object(p,"buildings").items()){
        const int cap=japan_units::capacity(key);
        if(cap && count.is_number())n+=cap*std::max(0,count.get<int>());
    }
    return n;
}
inline bool has_training_site(const json& p,const japan_units::Entry& u,const json& buildings) {
    return (!*u.site||number(buildings,u.site)>0) && (!*u.second_site||number(buildings,u.second_site)>0)
        && (!u.dutch()||dutch::founded(p));
}
inline bool has_training_site(const json& p,const japan_units::Entry& u) {
    return has_training_site(p,u,object(p,"buildings"));
}
// All Dutch orders are new. Unlike legacy school orders they can never
// bypass their local requirement, even if a save omits local_training.
inline bool needs_local_training(const json& order) {
    return order.value("local_training",false) || (order.contains("unit") && order.at("unit")=="dutch_musketeers");
}
inline void validate_dutch_units(const json& w) {
    const bool japan=str(w,"id")=="japan_1400";
    const auto& provinces=object(w,"provinces");
    const auto& model=*japan_units::find("dutch_musketeers");
    for(const auto& country:object(w,"countries"))for(const auto& order:array(country,"recruitment_queue")){
        if(str(order,"unit")!=model.id)continue;
        const auto& p=object(provinces,str(order,"province"));
        // Occupation pauses training. A transfer of ownership cancels it
        // on the next tick, so a save during either transition remains valid.
        if(!japan || !land(p) || !has_training_site(p,model) || !order.value("local_training",false) ||
           number(order,"remaining")<1 || number(order,"remaining")>recruitment_limit ||
           number(order,"training_days")<0 || number(order,"training_days")>=model.days)
            throw std::invalid_argument("Invalid Dutch Musketeers recruitment order.");
    }
    // Existing Japanese regiments keep their identity after the island is lost.
    if(!japan)for(const auto* pool:{"armies","garrisons"})for(const auto& army:object(object(w,"military"),pool))
        for(const auto& r:array(army,"regiments"))if(str(r,"unit")==model.id)
            throw std::invalid_argument("Dutch Musketeers are only available in Japan.");
}
inline std::string site_message(const json& p,const japan_units::Entry& u) {
    if(u.dutch() && !has_training_site(p,u))
        return "Requires an Artificial Island with an established Dutch settlement in this province.";
    std::string missing;
    for(const auto* name:{u.site,u.second_site})if(*name && !level(p,name)){
        if(!missing.empty())missing+=" + ";
        missing+=name;
    }
    return missing.empty()?"":"Requires "+missing+" in this province.";
}
inline bool fort(const json& p) {
    if(level(p,"Fort")>0)return true;
    for(const auto& b:array(p,"buildings")) if(b.is_string() && b.get<std::string>()=="Fort")return true;
    return false;
}
// A captured Fort still works as an ordinary fort. The frontier network
// requires local command, an intact post, and a loyal controlling force.
// A negative result means the post cannot serve. Zero denotes a guarded
// beacon, still visible to its defenders but without an extended wall.
inline int ming_wall_post(const json& w,const json& p) {
    const auto& wall=object(p,"ming_wall");
    if(wall.empty() || !ming::member(p) || !fort(p) || controller(p)!=province_owner(p) ||
       neutral(province_owner(p)) || !land(p) || number(p,"urban")+number(p,"rural")<=0 ||
       number(p,"agent_fort_weakened_until",-1)>day(w))return -1;
    const auto& guard=object(object(w,"military"),"garrisons");
    const auto unit=guard.find(str(p,"id"));
    if(unit!=guard.end() && (str(*unit,"owner",controller(p))!=controller(p) || men(*unit)<=0))return -1;
    // Yang, Zhang & Li (2024), doi:10.1186/s40494-024-01198-1.
    // The survey describes the eventual footprint. The first longer works
    // appeared in the northeast. Sector grades cap the later improvements.
    const int year=number(object(w,"date"),"year",number(w,"start_year",1400));
    const int phase=year>=1567?3:year>=1522?2:year>=1465 ||
                    (year>=1436&&str(wall,"name")=="Liaoxi Watch")?1:0;
    return std::min(phase,std::clamp(number(wall,"strength",1),1,3))+int(wall.value("gate",false));
}
inline int ming_wall_rating(const json& w,const json& p) {
    return std::max(0,ming_wall_post(w,p));
}
inline bool value_economy(const json& w) {return str(w,"economy_mode","trade_type_1")!="legacy";}
inline int government_manpower(const json& country) {
    return std::max(0,number(object(country,"government"),"manpower_bonus",number(country,"manpower_bonus")))*5;
}
inline std::pair<int,int> base_reserve_limits(const json& w,const std::string& tag,const ProvinceIds* owned=nullptr) {
    int capacity=0,gain=0;
    const double rate=manpower::conscription_rate(object(object(w,"countries"),tag));
    const auto& provinces = object(w,"provinces");
    auto add = [&](const json& province) {
        if(controller(province)!=tag || !land(province) || str(province,"resource")=="none")return;
        capacity+=manpower::population_capacity_at_rate(province,rate);
    };
    if (owned) {
        for (const auto& id : *owned) add(provinces.at(id));
    } else {
        for (const auto& province : provinces) if (province_owner(province) == tag) add(province);
    }
    gain=capacity/730;
    return {capacity,gain};
}
inline int law_manpower_rate(const json& country,int gain) {
    return static_cast<int>(gain*real(country,"law_manpower_multiplier",1.));
}
inline std::pair<int,int> limits(const json& w,const std::string& tag,const ProvinceIds* owned=nullptr) {
    const auto [capacity,gain]=base_reserve_limits(w,tag,owned);
    return {capacity,law_manpower_rate(object(object(w,"countries"),tag),gain)};
}
inline int national_men(const json& w,const std::string& tag) {
    int n=0;for(const auto& a:object(object(w,"military"),"armies").items())if(str(a.value(),"owner")==tag&&live(a.value()))n+=men(a.value());
    for(const auto& a:object(object(w,"military"),"garrisons").items())if(str(a.value(),"owner")==tag)n+=men(a.value());return n;
}
inline std::map<std::string,int> men_by_owner(const json& w) {
    std::map<std::string,int> totals;
    const auto& military = object(w,"military");
    for (const auto& army : object(military,"armies"))
        if (live(army)) totals[str(army,"owner")] += men(army);
    for (const auto& garrison : object(military,"garrisons"))
        totals[str(garrison,"owner")] += men(garrison);
    return totals;
}
// Invocation-local map view: declarations and movement orders do not transfer
// ownership. Nested read-only planners reuse it, and the RAII scope discards it
// before another day/settlement can change ownership or province controllers.
struct CapitalIndex {
    const json* world=nullptr;
    std::map<std::string,std::string> capitals;
    std::set<std::string> active;
    std::map<std::string,std::vector<std::string>> owned,controlled;
    std::map<std::string,int> force_extra;
    std::map<std::string,double> daily_provisions;
    struct DailyLimits { int reserve=0,force=0; double rate=.02; };
    using LimitsByOwner = std::map<std::string,DailyLimits>;
    // Keep province traversal order for fractional occupation scores.
    struct Occupation {
        std::map<std::string,std::pair<int,int>> counts;
        std::map<std::string,double> weights;
        std::map<std::pair<std::string,std::string>,double> by_pair;
        bool at_war=false;
    };
};
inline thread_local const CapitalIndex* scoped_capitals=nullptr;
class CapitalScope {
    CapitalIndex data_;
    const CapitalIndex* previous_;
    bool owns_=false;
public:
    explicit CapitalScope(const json& w, CapitalIndex::Occupation* occupation=nullptr,
                          CapitalIndex::LimitsByOwner* limits=nullptr):previous_(scoped_capitals) {
        if(!occupation&&previous_&&previous_->world==&w)return;
        data_.world=&w;const bool japan=str(w,"id")=="japan_1400";const auto& cs=object(w,"countries");const auto& ps=object(w,"provinces");
        // A single immutable snapshot feeds the reserves, food supply,
        // occupation and military planners. Keep reductions in map order.
        struct Entry {
            const std::string& id;
            const json& p;
            std::string tag,host;
            double weight=1.,food=0.;
            int buildings=0,reserve=0;
            bool habitable=false;
        };
        std::vector<Entry> rows;
        rows.reserve(ps.size());
        for(const auto& [id,p]:ps.items())rows.push_back({id,p});
        const bool at_war=occupation && occupation->at_war;
        const auto* rates=limits;
        sim_jobs::parallel_for(rows.size(),96,[&](size_t begin,size_t end){
            for(auto i=begin;i<end;++i){
                auto& row=rows[i];
                const auto& p=row.p;
                row.tag=str(p,"owner");
                row.host=controller(p);
                row.habitable=land(p);
                if(at_war)for(const auto& d:object(p,"development"))if(d.is_number())row.weight+=d.get<double>();
                if(row.host!=row.tag)continue;
                row.buildings=military_buildings(p,japan);
                if(!row.habitable)continue;
                if(rates && state_finance::text_view(p,"resource")!="none"){
                    auto owner=rates->find(row.tag);
                    row.reserve=manpower::population_capacity_at_rate(p,owner==rates->end()?.02:owner->second.rate);
                }
                row.food=(level(p,"Farm")+(japan ? jp_irrigation::food(p) : 0.))*jp_irrigation::history_food(p);
            }
        });
        for(const auto& row:rows) {
            const auto& tag=row.tag;
            const auto& host=row.host;
            data_.owned[tag].push_back(row.id);
            data_.controlled[host].push_back(row.id);
            if(occupation){
                auto& counts=occupation->counts[tag];
                ++counts.first;
                if(host!=tag)++counts.second;
                if(at_war){
                    occupation->weights[tag]+=row.weight;
                    occupation->by_pair[{tag,host}]+=row.weight;
                }
            }
            if(host==tag){
                data_.force_extra[tag]+=row.buildings;
                if(limits){
                    auto& limit=(*limits)[tag];
                    limit.force+=row.buildings;
                    limit.reserve+=row.reserve;
                }
                if(row.habitable)data_.daily_provisions[tag]+=row.food;
            }
            if(row.habitable && !data_.capitals.count(tag) && cs.contains(tag))data_.capitals[tag]=row.id;
        }
        for(const auto& item:cs.items())for(const auto& key:{"capital","capital_province","capital_id"}) {
            const auto id=str(item.value(),key);auto p=ps.find(id);
            if(p!=ps.end()&&str(*p,"owner")==item.key()&&land(*p)){data_.capitals[item.key()]=id;break;}
        }
        for(const auto& cap:data_.capitals)if(!neutral(cap.first))data_.active.insert(cap.first);
        scoped_capitals=&data_;owns_=true;
    }
    ~CapitalScope(){if(owns_)scoped_capitals=previous_;}
    CapitalScope(const CapitalScope&)=delete;
    CapitalScope& operator=(const CapitalScope&)=delete;
    const CapitalIndex& view()const{return *scoped_capitals;}
};
inline int base_force_capacity(const json& w,const std::string& tag,bool japan) {
    int cap=600+(japan ? number(object(object(w,"countries"),tag),"jp_event_army_limit") : 0);
    if(japan && !tag.empty() && tag==jp_shogunate::holder(w))cap+=jp_shogunate::force_bonus;
    return cap;
}
inline int force_capacity(const json& w,const std::string& tag,const ProvinceIds* owned=nullptr) {
    const bool japan=str(w,"id")=="japan_1400";
    int cap=base_force_capacity(w,tag,japan);
    if(scoped_capitals&&scoped_capitals->world==&w){
        auto it=scoped_capitals->force_extra.find(tag);
        return std::max(0,cap+(it==scoped_capitals->force_extra.end()?0:it->second));
    }
    const auto& ps=object(w,"provinces");
    if(owned){
        for(const auto& id:*owned){
            const auto& p=ps.at(id);
            if(controller(p)==tag)cap+=military_buildings(p,japan);
        }
    }else{
        for(const auto& p:ps)if(state_finance::text_view(p,"owner")==tag&&controller(p)==tag)cap+=military_buildings(p,japan);
    }
    return std::max(0,cap);
}
inline std::map<std::string,double> upkeep_by_owner(const json& w) {
    std::map<std::string,double> totals;
    // Keep the original per-owner addition order: army IDs/regiments, then forts.
    for(const auto& a:object(object(w,"military"),"armies").items())if(live(a.value()))for(const auto& r:array(a.value(),"regiments"))totals[str(a.value(),"owner")]+=std::max(0,number(r,"men"))/200.*unit(str(r,"unit")).monthly;
    for(const auto& g:object(object(w,"military"),"garrisons").items())for(const auto& r:array(g.value(),"regiments"))totals[str(g.value(),"owner")]+=std::max(0,number(r,"men"))/200.*unit(str(r,"unit")).monthly;
    return totals;
}
inline std::string capital(const json& w,const std::string& tag) {
    if(scoped_capitals&&scoped_capitals->world==&w){auto it=scoped_capitals->capitals.find(tag);return it==scoped_capitals->capitals.end()?std::string{}:it->second;}
    const auto& cs=object(w,"countries");auto ci=cs.find(tag);if(ci==cs.end())return "";
    const auto& ps=object(w,"provinces");
    for(const auto& key:{"capital","capital_province","capital_id"}) {
        const auto id=str(*ci,key);auto it=ps.find(id);if(it!=ps.end() && str(*it,"owner")==tag && land(*it))return id;
    }
    for(const auto& p:ps.items())if(str(p.value(),"owner")==tag && land(p.value()))return p.key();return "";
}
inline void event(json& w,const std::string& text) {
    auto& es=w["military"]["events"];if(!es.is_array())es=json::array();es.push_back({{"day",day(w)},{"text",text}});
    if(es.size()>200)es.erase(es.begin(),es.begin()+static_cast<json::difference_type>(es.size()-200));
}
// Resolve this at declaration, including allies, even if peace follows before the next month.
inline void break_clan_pact(json& w,json& relation,const std::string& a,const std::string& b){
    if(!relation.contains("jp_ties_until")||str(w,"id")!="japan_1400")return;
    const auto& d=w.at("date");
    const int month=(int(number(d,"year"))-1400)*12+int(number(d,"month"));
    const bool live=number(relation,"jp_ties_until")>month;
    relation.erase("jp_ties_until");
    if(!live||!w.contains("people")||!w["people"].contains("clans"))return;
    const auto message="War broke the marriage pact between "+str(w["countries"][a],"short_name",a)+" and "+str(w["countries"][b],"short_name",b)+". Legitimacy −5.";
    auto& clans=w["people"]["clans"];
    for(const auto& tag:{a,b})if(clans.contains(tag)){
        auto& h=clans.at(tag);
        h["legitimacy"]=std::max(0.,number(h,"legitimacy")-5.);
        auto& j=h.at("journal");
        j.push_back({{"month",month},{"art",7},{"text",message}});
        if(j.size()>48)j.erase(j.begin());
        if(tag==str(w,"player_tag")){
            w["log"].push_back(message);
            if(w["log"].size()>150)w["log"].erase(w["log"].begin());
        }
    }
}
inline std::string create(json& w,const std::string& tag,const std::string& p,const std::string& type,int count=1) {
    auto& m=w["military"];const int id=number(m,"next_army_id",1);m["next_army_id"]=id+1;const std::string key="army-"+std::to_string(id);
    json a={{"army_id",key},{"name","Army "+std::to_string(id)},{"owner",tag},{"province",p},{"status","stationed"},{"formation","line"},{"regiments",json::array()}};
    for(int i=0;i<count;++i) {
        const int rid=number(m,"next_regiment_id",1);m["next_regiment_id"]=rid+1;
        a["regiments"].push_back({{"regiment_id","reg-"+std::to_string(rid)},{"unit",type},{"peasant",type=="infantry"||type=="militia"},{"men",200},{"morale",1.},{"fortitude",1.}});
    }
    update(a);m["armies"][key]=a;return key;
}
inline double travel_multiplier(const json& p) {
    static const std::map<std::string,double> terrains={{"Plains",.8},{"Hills",1.1},{"Highlands",1.25},{"Mountains",1.6},{"Desert",1.25},{"Marshland",1.5},{"Savanna",.9},{"Ocean",1.}};
    static const std::map<std::string,double> vegetation={{"Grassland",1.},{"Sparse",1.},{"Shrubland",1.05},{"Forest",1.15},{"Jungle",1.4},{"Wetland",1.35},{"Tundra",1.2},{"None",1.},{"Farmlands",.95}};
    auto t=terrains.find(str(p,"terrain","Plains"));auto v=vegetation.find(str(p,"vegetation","Grassland"));return(t==terrains.end()?1.:t->second)*(v==vegetation.end()?1.:v->second)*systems::effect(p,"movement");
}
inline double terrain_cost(const json& p) {
    static const std::map<std::string,double> values={{"Marshland",1.5},{"Savanna",.9},{"Plains",1.},{"Mountains",1.6},{"Highlands",1.3},{"Hills",1.2},{"Desert",1.4}};
    auto it=values.find(str(p,"terrain"));return it==values.end()?1.:it->second;
}
inline double defense(const json& p) {
    static const std::map<std::string,double> values={{"Marshland",.2},{"Mountains",.25},{"Highlands",.15},{"Hills",.1}};
    auto it=values.find(str(p,"terrain"));double v=it==values.end()?0.:it->second;const auto veg=str(p,"vegetation");return v+(veg=="Forest"?.10:veg=="Jungle"?.15:veg=="Wetland"?.10:0.);
}
inline int terrain_travel_days(const json& source,const json& target,int base) {
    return std::max(1,static_cast<int>(std::ceil(std::max(1,base)*(travel_multiplier(source)+travel_multiplier(target))/2.-1e-9)));
}
inline int travel_days(const json& w,const json& a,const std::string& source,const std::string& target) {
    int base=0;for(const auto& r:array(a,"regiments"))if(number(r,"men")>0)base=std::max(base,unit(str(r,"unit")).travel);
    const auto& ps=object(w,"provinces");const int duration=terrain_travel_days(ps.at(source),ps.at(target),base);
    double multiplier=1.;
    if(str(w,"id")=="japan_1400")
        multiplier=japan_roads::movement_speed(ps.at(source),target,ps.at(target));
    const int march=std::max(1,static_cast<int>(std::nearbyint(duration*(1.-.04*real(object(a,"leader_skills"),"maneuver"))/multiplier)));
    return march+ming::crossing(ps.at(source),target).delay;
}
inline void fatigue(json& a,const json& destination) {
    const double factor=std::max(0.,1.-.1*std::max(.25,terrain_cost(destination)));
    for(auto& r:a["regiments"])if(number(r,"men")>0)r["morale"]=real(r,"morale",1.)*factor;
}
inline void dispatch(json& w,json& a,const std::string& source,const std::string& target,const json& route=json::array(),bool returning=false) {
    const int duration=travel_days(w,a,source,target);a["status"]=returning?"returning":"moving";a["province"]=source;
    a["movement"]={{"source",source},{"target",target},{"departure_day",day(w)},{"arrival_day",day(w)+duration},{"travel_days",duration},{"route",route}};
    if(const auto river=ming::crossing(w.at("provinces").at(source),target);river.delay){
        a["movement"]["crossing"]=river.type;
        a["movement"]["crossing_delay"]=river.delay;
    }
    fatigue(a,w["provinces"][target]);
}
inline std::string physical(const json& a) {
    const auto& mv=object(a,"movement");if(mv.empty())return str(a,"province");
    return str(mv,(str(a,"status")=="engaged"||str(a,"status")=="sieging")?"target":"source",str(a,"province"));
}
inline std::vector<std::string> route(const json& w,const std::string& source,const std::string& target,const std::string& tag,bool safe=false) {
    const bool home_only=disloyal_subject(w,tag);
    if(source==target)return {source};const auto& ps=object(w,"provinces");if(!ps.contains(source)||!ps.contains(target))return {};
    std::map<std::string,std::string> previous;previous[source]="";std::deque<std::string> todo={source};
    std::vector<const std::string*> next;
    while(!todo.empty()) {
        auto cur=std::move(todo.front());todo.pop_front();next.clear();
        for(const auto& n:travel_neighbors(ps.at(cur)))if(n.is_string())next.push_back(&n.get_ref<const std::string&>());
        std::sort(next.begin(),next.end(),[](const auto* a,const auto* b){return *a<*b;});
        for(const auto* neighbour:next) {
            const auto& n = *neighbour;
            if(previous.count(n)||(!allowed(w,n,tag)||(home_only&&str(object(ps,n),"owner")!=tag)))continue;
            if(!neutral(str(ps.at(n),"owner")) && war(w,tag,controller(ps.at(n))) && (safe||n!=target))continue;
            previous[n]=cur;if(n==target){std::vector<std::string> path{n};while(previous[path.back()]!="")path.push_back(previous[path.back()]);std::reverse(path.begin(),path.end());return path;}todo.push_back(n);
        }
    }
    return {};
}
inline bool reinforcement_transit(const json& w,const std::string& province,const std::string& tag) {
    return allowed(w,province,tag) && !war(w,tag,controller(w["provinces"].at(province)));
}
inline bool recruitable(const json& province,const std::string& tag) {
    return land(province) && str(province,"owner")==tag && controller(province)==tag;
}
inline std::string reinforcement_destination(const json& army) {
    if(str(army,"status")=="moving")return str(object(army,"movement"),"target",physical(army));
    return physical(army);
}
inline std::string nearest_recruitment_site(const json& w,const std::string& tag,const std::string& destination,
    const std::map<std::string,std::vector<std::string>>& incoming,const std::set<std::string>& busy,int travel) {
    if(!reinforcement_transit(w,destination,tag))return {};
    using Visit = std::pair<int,std::string>;
    std::priority_queue<Visit,std::vector<Visit>,std::greater<Visit>> todo;
    std::map<std::string,int> distances{{destination,0}};
    todo.emplace(0,destination);
    const auto& provinces=w.at("provinces");
    // Walk the links backwards so each distance describes travel to the army.
    while(!todo.empty()){
        const auto [distance,id]=todo.top();
        todo.pop();
        if(distance!=distances.at(id))continue;
        const auto& province=provinces.at(id);
        if(!busy.count(id)&&recruitable(province,tag))return id;
        const auto from=incoming.find(id);
        if(from==incoming.end())continue;
        for(const auto& source:from->second){
            if(!reinforcement_transit(w,source,tag))continue;
            const int next=distance+terrain_travel_days(provinces.at(source),province,travel)
                           +ming::crossing(provinces.at(source),id).delay;
            const auto prior=distances.find(source);
            if(prior!=distances.end()&&prior->second<=next)continue;
            distances[source]=next;
            todo.emplace(next,source);
        }
    }
    return {};
}
inline json recruitment_order(const json& w,const std::string& province,const std::string& type,int quantity) {
    return {{"province",province},{"unit",type},{"remaining",quantity},{"training_days",0},
            {"queued_day",day(w)},{"last_training_day",day(w)}};
}
inline std::uint64_t random_bits(json& w) {
    auto& m=w["military"];std::uint64_t state=m.value("rng_state",std::uint64_t(0x5eed1234));if(!state)state=1;
    state^=state<<13;state^=state>>7;state^=state<<17;m["rng_state"]=state;return state;
}
inline int die(json& w) {return 1+static_cast<int>(random_bits(w)%10);}
inline double random_unit(json& w) {return static_cast<double>(random_bits(w)>>11)*(1./9007199254740992.);}
inline double formation(const json& a,const std::string& phase) {
    const auto f=str(a,"formation","line");if(f=="column")return phase=="defense"?.9:phase=="Shooting"?.8:phase=="Charge"?1.05:1.15;
    if(f=="skirmish")return phase=="defense"?1.1:phase=="Shooting"?1.2:.85;
    if(f=="wedge")return phase=="defense"?.9:phase=="Shooting"?.8:phase=="Charge"?1.25:.9;return 1.;
}
inline bool opposed(const json& w,const std::vector<std::string>& keys) {
    const auto& as=object(object(w,"military"),"armies");for(std::size_t i=0;i<keys.size();++i)for(std::size_t j=i+1;j<keys.size();++j)
        if(!(as.at(keys[i]).contains("routed_from")&&as.at(keys[i]).contains("movement"))&&!(as.at(keys[j]).contains("routed_from")&&as.at(keys[j]).contains("movement"))&&men(as.at(keys[i]))>0&&men(as.at(keys[j]))>0&&war(w,str(as.at(keys[i]),"owner"),str(as.at(keys[j]),"owner")))return true;return false;
}
inline void add_battle_score(json& w,const std::string& attacker,const std::string& defender,int lost) {
    auto& wars=w["military"]["wars"];auto it=wars.find(pair(attacker,defender));if(it==wars.end())return;
    const double sign=str(*it,"a")==attacker?1.:-1.;(*it)["battle_score"]=std::clamp(real(*it,"battle_score")+sign*lost/100.,-40.,40.);
}
inline json record_casualties(json& w,const std::string& victim,const std::map<std::string,int>& credit,int loss,int damage,bool score_shares=false) {
    json recorded=json::object();if(damage<=0)return recorded;
    struct Share {std::string attacker;int amount;long long remainder;};std::vector<Share> shares;int assigned=0;
    for(const auto& item:credit){const auto numerator=static_cast<long long>(loss)*item.second;int amount=static_cast<int>(numerator/damage);shares.push_back({item.first,amount,numerator%damage});assigned+=amount;}
    std::sort(shares.begin(),shares.end(),[](const auto& a,const auto& b){return a.remainder==b.remainder?a.attacker<b.attacker:a.remainder>b.remainder;});
    for(int i=0;i<loss-assigned&&i<static_cast<int>(shares.size());++i)++shares[i].amount;
    for(const auto& share:shares){auto& wars=w["military"]["wars"];auto wi=wars.find(pair(share.attacker,victim));if(wi==wars.end())continue;
        if(score_shares)add_battle_score(w,share.attacker,victim,share.amount);
        auto& war=*wi;const auto id=str(war,"declaration_id");if(id.empty())continue;
        // Existing wars keep unknown totals: missing historical rounds cannot be
        // reconstructed. New declarations initialize complete combat counters.
        if(war.contains("casualties"))war["casualties"][victim]=number(war["casualties"],victim)+share.amount;
        if(!recorded.contains(id))recorded[id]=json::object();recorded[id][victim]=number(recorded[id],victim)+share.amount;
    }return recorded;
}
#include "battle_formation.inc.hpp"

// Hold the last resolved result independently of the battle panel, which
// is replaced when another battle starts at the same location.
inline void japan_remember_battle(json& w,const json& battle,const std::vector<std::string>& keys) {
    if(str(battle,"status")!="resolved" || array(battle,"history").empty())return;
    archive_battle_result(w,battle);
    std::set<std::string> present;
    const auto& armies=object(object(w,"military"),"armies");
    for(const auto& key:keys){
        const auto& army=object(armies,key);
        if(live(army)&&men(army)>0&&!routed(army))present.insert(str(army,"owner"));
    }
    const auto& sides=array(battle,"sides");
    const json* victor=nullptr;
    for(const auto& side:sides)for(const auto& tag:array(side,"tags")){
        if(!tag.is_string()||!present.count(tag.get_ref<const std::string&>()))continue;
        if(victor && victor!=&side)return; // unresolved or inconclusive
        victor=&side;
    }
    if(!victor || sides.size()<2)return;
    japan_command::victory(w,battle,keys,*victor);
    for(const auto& side:sides)for(const auto& value:array(side,"tags"))if(value.is_string()){
        const auto& tag=value.get_ref<const std::string&>();
        if(!neutral(tag)&&w.at("countries").contains(tag))
            w["countries"][tag][&side==victor?"jp_last_battle_won":"jp_last_battle_lost"]=day(w);
    }
}
inline bool title(const json& w,const json& p,const std::string& role,const std::string& tag);
inline bool replacement_home(const json& w,const json& army){const auto tag=str(army,"owner"),id=str(army,"province");const auto& p=object(object(w,"provinces"),id);return province_owner(p)==tag&&controller(p)==tag&&title(w,p,"cores",tag);}
#include "japan_supply.inc.hpp"
inline void land_army(json& w,json& a,const std::string& province) {
    a["province"]=province;a["status"]=controller(w["provinces"][province])==str(a,"owner")?"stationed":"visiting";a.erase("movement");
}
inline void arrive_or_continue(json& w,json& a) {
    const auto mv=object(a,"movement");const auto target=str(mv,"target");const json rest=array(mv,"route");land_army(w,a,target);
    if(!rest.empty()&&rest.front().is_string()) {
        const auto next=rest.front().get<std::string>();json following=rest;following.erase(following.begin());
        if(allowed(w,next,str(a,"owner")))dispatch(w,a,target,next,following);
    }
}
inline bool liberates_for(const json& w,const std::string& army_owner,const std::string& legal_owner,const std::string& occupier) {
    if(army_owner==legal_owner)return true;
    if(war(w,army_owner,legal_owner))return false;
    const auto& m=object(w,"military");
    if(str(object(object(m,"relations"),pair(army_owner,legal_owner)),"status")=="alliance")return true;
    // Military subjects restore their overlord's (or fellow subject's) land.
    auto root=[&](std::string tag){std::set<std::string> seen;const auto& primary=object(object(w,"nation"),"subjects");const auto& contracts=primary.empty()?object(m,"subjects"):primary;while(contracts.contains(tag)&&is_military_subject(str(contracts.at(tag),"kind"))){if(!seen.insert(tag).second)return std::string{};tag=str(contracts.at(tag),"overlord");}return tag;};
    const auto hierarchy=root(army_owner);if(!hierarchy.empty()&&hierarchy==root(legal_owner))return true;
    // Called allies can share a war side without a bilateral alliance.
    const auto& current=object(object(m,"wars"),pair(army_owner,occupier));
    if(current.value("active",false))for(const auto side:{"attackers","defenders"}){
        const auto& tags=array(object(object(m,"declarations"),str(current,"declaration_id")),side);
        if(std::find(tags.begin(),tags.end(),army_owner)!=tags.end()&&std::find(tags.begin(),tags.end(),legal_owner)!=tags.end())return true;
    }
    return false;
}
inline void occupations(json& w,const std::string& province,const std::vector<std::string>& keys) {
    auto& m=w["military"];auto& p=w["provinces"][province];auto& as=m["armies"];
    if(neutral(str(p,"owner"))||opposed(w,keys))return;
    std::string owner;for(const auto& k:keys)if(live(as[k])&&men(as[k])>0&&str(as[k],"status")!="returning"&&war(w,str(as[k],"owner"),controller(p))){owner=str(as[k],"owner");break;}
    if(owner.empty()){m["sieges"].erase(province);return;}
    auto& siege=m["sieges"][province];if(!siege.is_object()||str(siege,"owner")!=owner)siege={{"owner",owner},{"progress",0.},{"supply",100.},{"elapsed_days",0},{"last_day",-1}};
    if(number(siege,"last_day",-1)==day(w))return;siege["last_day"]=day(w);siege["fortified"]=fort(p);siege["elapsed_days"]=number(siege,"elapsed_days")+1;
    const auto& siege_rules=object(object(w,"battle_rules"),"siege");const int phase_days=std::max(1,number(siege_rules,"phase_days",7));siege["phase_days"]=phase_days;
    int total=0;double artillery=0.,leadership=0.;json attackers=json::array();
    for(const auto& k:keys)if(str(as[k],"owner")==owner&&men(as[k])>0){total+=men(as[k]);attackers.push_back(k);as[k]["status"]="sieging";leadership=std::max(leadership,real(object(as[k],"leader_skills"),"siege"));for(const auto& r:as[k]["regiments"])if(japan_units::battery(str(r,"unit")))artillery+=number(r,"men")/200.;}
    siege["army_ids"]=attackers;siege["men"]=total;siege["status"]="active";
    siege.erase("ming_wall_reduction");
    if(!fort(p)){siege["progress"]=std::min(100.,100.*number(siege,"elapsed_days")/std::max(1,number(siege_rules,"unfortified_days",3)));}
    else {
        if(total<number(siege_rules,"minimum_men",1000)){siege["status"]="insufficient_manpower";siege["minimum_men"]=number(siege_rules,"minimum_men",1000);return;}
        bool supplied=false;for(const auto& n:travel_neighbors(p))if(n.is_string()&&w["provinces"].contains(n.get<std::string>())&&land(w["provinces"][n.get<std::string>()])&&controller(w["provinces"][n.get<std::string>()])==controller(p))supplied=true;
        siege["blockaded"]=!supplied;siege["supply"]=std::clamp(real(siege,"supply",100.)+(supplied?5.:-10.),0.,100.);
        auto gi=m["garrisons"].find(province);if(gi!=m["garrisons"].end()) {
            for(const auto& k:keys)if(str(as[k],"owner")==owner)for(const auto& source:as[k]["regiments"])if(japan_units::battery(str(source,"unit"))&&number(source,"men")>0)
                for(auto& target:(*gi)["regiments"])if(number(target,"men")>0){const int loss=static_cast<int>(std::nearbyint(die(w)*10.*real(source,"morale",1.)*number(source,"men")/200./std::max(.01,real(target,"fortitude",1.)*1.5)));target["men"]=std::max(0,number(target,"men")-loss);break;}
            if(real(siege,"supply")==0.)siege["starvation_days"]=number(siege,"starvation_days")+1;
            const int calendar_month=number(object(w,"date"),"year",1400)*12+number(object(w,"date"),"month",1);
            if(number(object(w,"date"),"day",0)==1&&number(siege,"starvation_month",-1)!=calendar_month){siege["starvation_month"]=calendar_month;const int days=number(siege,"starvation_days");for(auto& r:(*gi)["regiments"])if(number(r,"men")>0){r["men"]=std::max(0,number(r,"men")-static_cast<int>(std::ceil(days*6.25)));r["morale"]=std::max(0.,real(r,"morale",1.)-days*.0375);}siege["starvation_days"]=0;}
        }
        // Most forts have an intrinsic guard rather than a separate garrison.
        // A tracked detachment can be silenced by guns or starvation.
        const bool guarded=gi==m["garrisons"].end() || (str(*gi,"owner",controller(p))==controller(p) && men(*gi)>0);
        const double wall=guarded?ming_wall_rating(w,p)*(supplied?.10:.05):0.;
        if(wall>0.)siege["ming_wall_reduction"]=wall;
        siege["artillery"]=artillery;siege["leadership"]=leadership;siege["days_to_phase"]=std::max(0,phase_days-number(siege,"phase_elapsed"));
        siege["phase_elapsed"]=number(siege,"phase_elapsed")+1;
        if(number(siege,"phase_elapsed")>=phase_days){
            siege["phase_elapsed"]=0;const int roll=die(w);siege["roll"]=roll;
            const double advance=(real(siege_rules,"base_progress",8.)+roll*real(siege_rules,"dice_progress",1.5)+2.*artillery+(supplied?0.:3.))*(1.+leadership*.05)*(number(p,"agent_fort_weakened_until",-1)>day(w)?1.25:1.)*(1.-wall);
            siege["last_gain"]=advance;siege["progress"]=std::min(100.,real(siege,"progress")+advance);siege["phase_count"]=number(siege,"phase_count")+1;
        }
        siege["days_to_phase"]=phase_days-number(siege,"phase_elapsed");
    }
    if(real(siege,"progress")>=100.) {
        const auto prior=controller(p),legal=str(p,"owner");const auto beneficiary=liberates_for(w,owner,legal,prior)?legal:owner;
        p["controller"]=beneficiary;if(beneficiary==legal)p.erase("occupation_since");else p["occupation_since"]=day(w);
        event(w,owner+(beneficiary==legal?" liberated ":" occupied ")+str(p,"name",province)+"; legal ownership unchanged.");
        auto gi=m["garrisons"].find(province);if(gi!=m["garrisons"].end())for(auto& r:(*gi)["regiments"]){r["men"]=0;r["morale"]=0.;}
        auto wi=m["wars"].find(pair(owner,prior));if(wi!=m["wars"].end()&&fort(p))(*wi)["siege_score"]=std::clamp(real(*wi,"siege_score")+(str(*wi,"a")==owner?5.:-5.),-15.,15.);
        for(const auto& k:keys)if(str(as[k],"owner")==owner&&men(as[k])>0){if(as[k].contains("movement"))arrive_or_continue(w,as[k]);else land_army(w,as[k],province);}
        m["sieges"].erase(province);
    }
}
inline std::set<std::string> network(const json& w,const std::string& tag,const std::set<std::string>* targets=nullptr) {
    const auto cap=capital(w,tag);const auto& ps=object(w,"provinces");if(cap.empty()||controller(ps.at(cap))!=tag)return {};
    std::set<std::string> reached{cap},missing;if(targets){missing=*targets;missing.erase(cap);if(missing.empty())return reached;}
    std::deque<std::string> q{cap};while(!q.empty()) {const auto p=q.front();q.pop_front();for(const auto& v:travel_neighbors(ps.at(p)))if(v.is_string()) {
        const auto n=v.get<std::string>();auto it=ps.find(n);if(it==ps.end()||reached.count(n)||!land(*it))continue;const auto host=controller(*it);
        if(host==tag||(access(w,tag,host)&&!war(w,tag,host))){reached.insert(n);q.push_back(n);if(targets){missing.erase(n);if(missing.empty())return reached;}}
    }}return reached;
}
// Farm levels are daily provisions in the value economy. A granary can
// retain the researched share of one month's harvest, filled only from
// unused food. An interrupted harvest still permits drawing existing grain.
inline double japan_provisions(json& country,double farms,double demand) {
    const auto& tech=object(country,"jp_tech_effects");
    const double harvest=farms*(1.+real(tech,"agriculture_output_pct")*.01);
    const double storage=real(tech,"food_storage_capacity_pct")*.01;
    if(storage<=0.) return harvest;
    const double stock=std::max(0.,real(country,"jp_grain_reserve"));
    const double used=std::min(stock,std::max(0.,demand-harvest));
    const double surplus=std::max(0.,harvest-demand);
    const double deposited=std::min(surplus,std::max(0.,30.*harvest*storage-stock));
    country["jp_grain_reserve"]=stock-used+deposited;
    return harvest+used;
}
inline void attrition(json& w) {
    const CapitalScope capital_scope(w);
    auto& m=w["military"];auto& as=m["armies"];std::map<std::string,std::vector<std::string>> groups;std::map<std::string,double> demand;std::map<std::string,std::set<std::string>> networks;
    for(const auto& a:as.items())if(live(a.value())&&men(a.value())>0)groups[physical(a.value())].push_back(a.key());
    std::map<std::string,std::set<std::string>> needed_networks;for(const auto& group:groups)for(const auto& key:group.second)needed_networks[str(as[key],"owner")].insert(group.first);
    for(const auto& owner:needed_networks)if(w["countries"].contains(owner.first))networks[owner.first]=network(w,owner.first,&owner.second);
    const auto& allowance=capital_scope.view().daily_provisions;
    for(const auto& a:as.items())if(live(a.value()))for(const auto& r:array(a.value(),"regiments"))demand[str(a.value(),"owner")]+=std::max(0,number(r,"men"))/200.*unit(str(r,"unit")).daily;
    for(const auto& g:object(m,"garrisons").items())for(const auto& r:array(g.value(),"regiments"))demand[str(g.value(),"owner")]+=std::max(0,number(r,"men"))/200.*unit(str(r,"unit")).daily;
    const bool jp_provisions=value_economy(w) && str(w,"id")=="japan_1400";
    if(jp_provisions) {
        for(const auto& [tag,crop]:allowance) if(!demand.count(tag) && w["countries"].contains(tag))
            japan_provisions(w["countries"].at(tag),crop,0.);
    }
    std::map<std::string,bool> starving;
    for(const auto& d:demand) {
        const auto provision=allowance.find(d.first);double available=provision==allowance.end()?0.:provision->second;if(!value_economy(w))available=real(w["countries"][d.first]["resources"],"food");
        else if(jp_provisions && w["countries"].contains(d.first))
            available=japan_provisions(w["countries"].at(d.first),available,d.second);
        starving[d.first]=available+1e-9<d.second;const double raw=d.second+real(m["food_carries"],d.first);const int whole=static_cast<int>(raw+1e-9);m["food_carries"][d.first]=std::max(0.,raw-whole);
        if(!value_economy(w))w["countries"][d.first]["resources"]["food"]=std::max(0.,available-whole);
    }
    for(const auto& g:groups) {
        if(!w["provinces"].contains(g.first))continue;const auto& p=w["provinces"][g.first];int total=0;for(const auto& key:g.second)total+=men(as[key]);
        const double food=(level(p,"Farm")+(jp_provisions ? jp_irrigation::food(p) : 0.))*jp_irrigation::history_food(p);
        const int base_capacity=std::max(100,static_cast<int>(std::max(200.,food*200.)*systems::effect(p,"supply")*real(p,"religious_supply",1.)*(1.+real(p,"agent_supply_bonus"))));
        for(const auto& key:g.second) {
            auto& a=as[key];const auto tag=str(a,"owner");
            int capacity=base_capacity;
            if(jp_provisions) {
                const auto& nation=object(object(w,"countries"),tag);
                const double bonus=.01*real(object(nation,"jp_tech_effects"),"supply_capacity_pct");
                capacity=std::max(1,static_cast<int>(std::lround(base_capacity*(1.+bonus))));
            }
            const bool supplied=networks[tag].count(g.first)>0,hostile=war(w,tag,str(p,"owner"));const bool unsafe=!supplied||hostile||total>capacity;
            auto& ex=a["exposure"];const int days=unsafe?(str(ex,"province")==g.first?number(ex,"days")+1:1):0;ex={{"province",g.first},{"days",days}};
            double rate=std::max(0.,static_cast<double>(total-capacity)/capacity)*.005;
            if(unsafe&&days>2)rate+=(!supplied?.003:0.)+(hostile?.001:0.);
            const bool moving=str(a,"status")=="moving"||str(a,"status")=="returning";
            if(unsafe||moving){rate+=std::max(0.,terrain_cost(p)-1.)*.001;const int month=number(w,"month_of_year",number(object(w,"date"),"month",7));const auto continent=str(p,"continent");if((month==12||month==1||month==2)&&(continent=="Europe"||continent=="Asia"||continent=="North America"))rate+=.0015;}
            if(starving[tag])rate+=.004;if(str(a,"status")=="returning")rate+=.003;if(str(a,"status")=="sieging"&&days>3)rate+=.001;
            rate+=systems::effect(p,"attrition",0.);rate=std::min(.04,rate);if(str(p,"owner")==tag)rate=0.;
            const int calendar_month=number(object(w,"date"),"year",1400)*12+number(object(w,"date"),"month",1);
            const bool settle=number(object(w,"date"),"day",0)==1&&number(a,"attrition_month",calendar_month-1)<calendar_month;
            int losses=0;double settled_rate=0.;for(auto& r:a["regiments"])if(number(r,"men")>0){
                // New regiments only accrue exposure after they exist. Battle losses
                // reduce the surviving base; no destroyed troops are charged twice.
                const double risk=str(p,"owner")==tag?0.:1.-(1.-real(r,"monthly_attrition_risk"))*(1.-rate);r["monthly_attrition_risk"]=risk;
                if(!settle)continue;const double monthly=std::min(.9,risk*1.25);settled_rate=std::max(settled_rate,monthly);
                const auto rid=str(r,"regiment_id");const double raw=number(r,"men")*monthly+real(m["attrition_carries"],rid);const int loss=std::min(number(r,"men"),static_cast<int>(raw));m["attrition_carries"][rid]=raw-loss;r["men"]=number(r,"men")-loss;r["monthly_attrition_risk"]=0.;if(monthly>0)r["morale"]=std::max(0.,real(r,"morale",1.)-monthly*.5);losses+=loss;
            }
            a["daily_attrition_risk"]=rate;if(settle){a["attrition_month"]=calendar_month;a["last_attrition_rate"]=settled_rate;a["last_attrition_losses"]=losses;}
            update(a);auto& country=w["countries"][tag];country["attrition_losses"]=number(country,"attrition_losses")+losses;
        }
    }
}
inline json result(bool ok,const std::string& message) {return {{"ok",ok},{"message",message}};}
inline json recruitment_room(const json& w,const std::string& tag,const json& queue,int quantity) {
    int total=quantity;
    for(const auto& order:queue)total+=number(order,"remaining");
    if(total>recruitment_limit)return result(false,"At most five regiments may be queued nationally.");
    if(value_economy(w)&&national_men(w,tag)+total*regiment_size>force_capacity(w,tag))
        return result(false,str(w,"id")=="japan_1400"?"Army capacity exceeded. Build military facilities such as Barracks (+200).":"Army capacity exceeded; construct Armories (+200 men each).");
    return result(true,"");
}
// Each order reserves a distinct site. A greedy nearest choice can give the only
// specialist school to a levy. For at most five recruits, a subset DP is small
// and minimizes the total road travel time of the entire order.
inline json japan_training_sites(const json& w,const std::string& tag,const std::string& destination,
        const std::map<std::string,std::vector<std::string>>& incoming,const std::set<std::string>& busy,
        const std::vector<std::string>& types,std::vector<std::string>& chosen) {
    if(!reinforcement_transit(w,destination,tag))return result(false,"No friendly land route to this army.");
    const auto& ps=w.at("provinces");
    using Distances=std::map<std::string,int>;
    std::map<int,Distances> times;
    std::vector<const japan_units::Entry*> models;
    for(const auto& type:types) {
        const auto* u=japan_units::find(type);models.push_back(u);
        if(times.count(u->travel))continue;
        auto& dist=times[u->travel];
        using Visit=std::pair<int,std::string>;
        std::priority_queue<Visit,std::vector<Visit>,std::greater<Visit>> todo;
        todo.emplace(0,destination);dist[destination]=0;
        while(!todo.empty()){
            const auto [cost,id]=todo.top();todo.pop();
            if(cost!=dist.at(id))continue;
            const auto it=incoming.find(id);if(it==incoming.end())continue;
            for(const auto& from:it->second){
                if(!reinforcement_transit(w,from,tag))continue;
                const auto& a=ps.at(from);const auto& b=ps.at(id);
                const double factor=japan_roads::movement_speed(a,id,b);
                const int next=cost+std::max(1,static_cast<int>(std::nearbyint(terrain_travel_days(a,b,u->travel)/factor)))+ming::crossing(a,id).delay;
                if(!dist.count(from)||next<dist.at(from)){dist[from]=next;todo.emplace(next,from);}
            }
        }
    }
    const int count=static_cast<int>(models.size()),full=(1<<count)-1;
    struct Plan {int days=1000000000;std::array<std::string,recruitment_limit> sites;};
    std::vector<Plan> plans(full+1);plans[0].days=0;
    for(const auto& [id,p]:ps.items()){
        if(!recruitable(p,tag)||busy.count(id))continue;
        for(int mask=full-1;mask>=0;--mask){
            if(plans[mask].days==1000000000)continue;
            for(int i=0;i<count;++i){
                if((mask&(1<<i)) || !has_training_site(p,*models[i]))continue;
                const auto& dist=times.at(models[i]->travel);const auto it=dist.find(id);if(it==dist.end())continue;
                const int next=mask|(1<<i),cost=plans[mask].days+it->second;
                if(cost>=plans[next].days)continue;
                plans[next]=plans[mask];plans[next].days=cost;plans[next].sites[i]=id;
            }
        }
    }
    if(plans[full].days==1000000000) {
        for(int i=0;i<count;++i)if(plans[1<<i].days==1000000000){
            const auto& u=*models[i];
            std::string message=std::string(u.name)+" needs a free, reachable, controlled province";
            if(u.dutch())message+=" with an Artificial Island and an established Dutch settlement";
            else if(*u.site)message+=" with "+std::string(u.site);
            if(*u.second_site)message+=" and "+std::string(u.second_site);
            return result(false,message+".");
        }
        return result(false,"Not enough separate training sites. Queue fewer regiments or wait for a free site.");
    }
    chosen.assign(plans[full].sites.begin(),plans[full].sites.begin()+count);
    return result(true,"");
}
inline double recruitment_price(const json& w,const json& country,const std::string& tag,const std::string& type,const Unit& rule) {
    double gold=std::max(0,rule.gold-number(country,"recruitment_discount"));
    if(value_economy(w) && (japan_units::standard(type)||type=="matchlock"))gold+=type=="infantry"?2:type=="cavalry"?5:8;
    if(str(w,"id")=="japan_1400")gold*=std::max(0.,1.+.01*real(object(country,"jp_tech_effects"),"recruitment_cost_pct"));
    if(type=="militia")gold*=std::max(0.,real(country,"law_peasant_levy_cost_multiplier",1.));
    return state_finance::price(w,tag,gold*mandate_effects::hiring_multiplier(w,tag));
}
inline const char* recruitment_supply_blocker(const json& w,const json& country,const Unit& rule,double price,int men,int capacity) {
    if(real(country,"treasury")<price)return "Waiting for treasury funds.";
    if(number(country,"manpower")<regiment_size)return "Waiting for 200 available manpower.";
    if(value_economy(w))return men+regiment_size>capacity?"Waiting for national army capacity.":"";
    const auto& resources=object(country,"resources");
    if(number(resources,"food")<rule.food)return "Waiting for food.";
    if(number(resources,"iron")<rule.iron)return "Waiting for iron.";
    return "";
}
inline const json& relation(const json& w,const std::string& a,const std::string& b) {return object(object(object(w,"military"),"relations"),pair(a,b));}
inline const json& subjects(const json& w) {const auto& primary=object(object(w,"nation"),"subjects");return primary.empty()?object(object(w,"military"),"subjects"):primary;}
inline std::string root(const json& w,std::string tag,bool vassals_only=false) {
    std::set<std::string> seen;const auto& contracts=subjects(w);
    while(contracts.contains(tag)&&(!vassals_only||is_military_subject(str(contracts.at(tag),"kind")))) {
        if(!seen.insert(tag).second)return "";tag=str(contracts.at(tag),"overlord");
    }return tag;
}
inline std::set<std::string> participants(const json& w,const std::string& owner,bool defensive=false) {
    std::set<std::string> group{owner};bool changed=true;while(changed){changed=false;for(const auto& item:subjects(w).items())if((is_military_subject(str(item.value(),"kind"))||(defensive&&str(item.value(),"kind")=="tributary"))&&group.count(str(item.value(),"overlord"))&&!group.count(item.key())){group.insert(item.key());changed=true;}}
    for(auto it=group.begin();it!=group.end();)if(neutral(*it)||!object(w,"countries").contains(*it)||capital(w,*it).empty())it=group.erase(it);else++it;return group;
}
inline bool title(const json& w,const json& p,const std::string& role,const std::string& tag) {
    const auto& titles=object(p,role);auto it=titles.find(tag);if(it==titles.end())return false;
    if(it->is_boolean())return it->get<bool>();if(!it->is_object())return true;
    return number(*it,"since_day",1)<=day(w)&&(!it->contains("expires_day")||(*it)["expires_day"].is_null()||day(w)<number(*it,"expires_day"));
}
#include "japan_diplomacy.inc.hpp"
inline int opinion(const json& w,const std::string& a,const std::string& b) {
    if(str(w,"id")=="japan_1400")return clan_opinion(w,a,b);
    return a==b?200:std::clamp(number(relation(w,a,b),"opinion")+number(object(relation(w,a,b),"impress_opinions"),a)-static_cast<int>(systems::num(systems::obj(systems::obj(w,"countries"),b),"infamy")*.6),-200,200);
}

// AI changes orders and merges formations, but creates or removes no army
// records during its planning pass. References follow the original army order.
class MilitaryPlanningIndex {
    using Army = std::pair<std::string, const json*>;
    using Relations = std::map<std::string, std::set<std::string>>;
    const json& world_;
    const MilitaryPlanningIndex* previous_;
    std::map<std::string, std::vector<Army>> by_owner_;
    mutable std::map<std::string, double> strengths_;
    Relations allies_;
    Relations enemies_;
    static inline thread_local const MilitaryPlanningIndex* current_ = nullptr;

    static const std::set<std::string>& related(const Relations& groups, const std::string& tag) {
        static const std::set<std::string> empty;
        const auto it = groups.find(tag);
        return it == groups.end() ? empty : it->second;
    }

    static void add_strength(double& total, const json& army) {
        if (!live(army)) return;
        for (const auto& r : array(army,"regiments"))
            total += number(r,"men") * (.5+.5*std::clamp(real(r,"morale",1.),0.,1.))
                * (.5+.5*std::clamp(real(r,"fortitude",1.),0.,1.));
    }

public:
    explicit MilitaryPlanningIndex(const json& world)
        : world_(world), previous_(current_) {
        for (const auto& army : object(object(world,"military"),"armies").items())
            by_owner_[str(army.value(),"owner")].emplace_back(army.key(), &army.value());
        update_relations();
        current_ = this;
    }
    ~MilitaryPlanningIndex() { current_ = previous_; }
    MilitaryPlanningIndex(const MilitaryPlanningIndex&) = delete;
    MilitaryPlanningIndex& operator=(const MilitaryPlanningIndex&) = delete;

    void update_relations() {
        allies_.clear();
        enemies_.clear();
        for (const auto& row : object(object(world_,"military"),"relations").items()) {
            const auto state = str(row.value(),"status");
            if (state != "alliance" && state != "war") continue;
            const auto separator = row.key().find('|');
            if (separator == std::string::npos) continue;
            const auto a = row.key().substr(0,separator);
            const auto b = row.key().substr(separator+1);
            if (a == b || a.empty() || b.empty() || pair(a,b) != row.key()) continue;
            auto& groups = state == "alliance" ? allies_ : enemies_;
            groups[a].insert(b);
            groups[b].insert(a);
        }
    }

    const std::set<std::string>& enemies(const std::string& tag) const {
        return related(enemies_,tag);
    }

    static const std::set<std::string>* allies(const json& world, const std::string& tag) {
        return current_ && &current_->world_ == &world ? &related(current_->allies_,tag) : nullptr;
    }

    const std::vector<Army>& owned(const std::string& tag) const {
        static const std::vector<Army> empty;
        const auto it = by_owner_.find(tag);
        return it == by_owner_.end() ? empty : it->second;
    }
    void invalidate(const std::string& tag) { strengths_.erase(tag); }

    static double strength_of(const json& world, const std::string& tag) {
        if (current_ && &current_->world_ == &world) {
            auto [entry, added] = current_->strengths_.try_emplace(tag, 0.);
            if (added) for (const auto& row : current_->owned(tag)) add_strength(entry->second, *row.second);
            return entry->second;
        }
        double total = 0.;
        for (const auto& army : object(object(world,"military"),"armies"))
            if (str(army,"owner") == tag) add_strength(total, army);
        return total;
    }
};

inline double strength(const json& w,const std::string& owner) {
    return MilitaryPlanningIndex::strength_of(w,owner);
}
inline json subject_liberty(const json& world,const std::string& tag){

    const auto& contract=object(object(object(world,"nation"),"subjects"),tag);
    const auto lord=str(contract,"overlord","");if(lord.empty())return {{"value",0.},{"breakdown",json::object()}};
    const auto& c=object(object(world,"countries"),tag);const auto& o=object(object(world,"countries"),lord);
    const auto income=[](const json& c){return std::max(0.,real(object(c,"last_economy_report"),"income"));};
    const double relation_opinion=opinion(world,tag,lord);
    json parts={{"Relative development",30.*real(c,"governed_development")/std::max(1.,real(o,"governed_development"))},
        {"Relative income",25.*income(c)/std::max(1.,income(o))},
        {"Relative army strength",30.*strength(world,tag)/std::max(200.,strength(world,lord))},
        {"Relations with overlord",-relation_opinion*.1},{"Tributary autonomy",str(contract,"kind","")=="tributary"?20.:0.}};
    if(commissions::internal(world,tag))commissions::liberty(world,tag,parts);
    double total=0.;for(const auto& part:parts)total+=part.get<double>();
    return {{"value",std::round(std::clamp(total,0.,100.)*100.)/100.},{"breakdown",parts}};
}
inline bool disloyal_subject(const json& w,const std::string& tag){return real(subject_liberty(w,tag),"value")>50.;}
inline const json& war_rules(const json& w) {
    const auto& configured=object(object(w,"military"),"war_rules");if(configured.contains("types"))return configured;
    static const json defaults=json::parse(R"({"types":{"reconquest":{"name":"Reconquest","title":"cores","stability_extra":-5,"goals":["province"]},"conquest":{"name":"Conquest","title":"claims","stability_extra":0,"goals":["province"]},"religious":{"name":"Religious conflict","stability_extra":5,"goals":["capital","battles"]},"humiliation":{"name":"Humiliation","stability_extra":10,"goals":["battles"]},"no_cb":{"name":"No casus belli","stability_extra":20,"goals":["province","capital","battles"]}},"ai":{"ally_accept_score":20},"objective_scoring":{"monthly_gain":2,"cap":25}})");return defaults;
}
inline std::string ally_reason(const json& w,const std::string& ally,const std::string& leader,const std::set<std::string>& opponents,bool defensive=false) {
    if(neutral(ally)||!object(w,"countries").contains(ally)||capital(w,ally).empty())return "Eliminated or inactive";
    if(str(object(subjects(w),ally),"kind")=="tributary"&&!defensive)return "Tributaries cannot be called into offensive wars";
    if(is_military_subject(str(object(subjects(w),ally),"kind")))return "Called by its overlord only";
    const auto group=participants(w,ally,defensive);for(const auto& x:group)if(opponents.count(x))return "Conflicting allegiance";
    for(const auto& p:opponents)if(!defensive&&number(relation(w,ally,p),"non_aggression_until",-1)>=day(w))return "Non-aggression pact";
    for(const auto& x:group)for(const auto& y:opponents){if(number(relation(w,x,y),"truce_until",-1)>=day(w))return "Active truce";if(str(relation(w,x,y),"status")=="alliance")return "Allied to opposing side";}
    auto own_group=group;const auto leaders=participants(w,leader,defensive);own_group.insert(leaders.begin(),leaders.end());double own=0.,enemy=0.;for(const auto& x:own_group)own+=strength(w,x);for(const auto& x:opponents)enemy+=strength(w,x);
    if(!defensive && str(w,"id")=="japan_1400"){
        for(const auto& opponent:opponents) {
            if(opinion(w,ally,opponent)>=45)return "Friendly with the opposing clan";
            if(ally==jp_shogunate::holder(w) && opinion(w,ally,opponent)>-25)
                return "The shogun will defend allies but opposes this offensive war";
        }
    }
    const double score=35.+(defensive?25.:0.)+opinion(w,ally,leader)*.2+20.*std::min(2.,own/std::max(200.,enemy))-real(object(object(w,"countries"),ally),"war_exhaustion")*.5;
    return score>=real(object(war_rules(w),"ai"),"ally_accept_score",20.)?"":"Unwilling: opinion, exhaustion or military risk";
}
} // namespace military_detail

// Capitals follow legal ownership, never military control. Persist the replacement
// so later development changes do not move an otherwise valid capital.
inline void military_reconcile_capitals(json& w) {
    using namespace military_detail;
    std::map<std::string,std::pair<double,std::string>> best;
    auto& provinces=w["provinces"];
    for(auto& item:provinces.items())if(land(item.value())) {
        auto& p=item.value();const auto current=str(p,"owner"),prior=str(p,"sovereignty_owner",current);
        if(prior!=current&&!neutral(prior))p["previous_owner"]=prior;
        if(!p.contains("sovereignty_owner")||prior!=current)p["sovereignty_owner"]=current;
        double development=0.;for(const auto& value:object(item.value(),"development"))if(value.is_number())development+=value.get<double>();
        const auto tag=str(item.value(),"owner");auto found=best.find(tag);
        if(found==best.end()||development>found->second.first)best[tag]={development,item.key()};
    }
    for(auto& item:w["countries"].items()) {
        auto& country=item.value();const auto current=str(country,"capital",str(country,"capital_province",str(country,"capital_id")));
        auto province=provinces.find(current);
        if(!neutral(item.key())&&province!=provinces.end()&&land(*province)&&str(*province,"owner")==item.key())continue;
        const auto replacement=best.find(item.key());
        country["capital"]=neutral(item.key())||replacement==best.end()?std::string{}:replacement->second.second;
        // Empty aliases must not resurrect the former capital of an eliminated tag.
        for(const auto key:{"capital_province","capital_id"})if(country.contains(key))country[key]=country["capital"];
    }
}

// Remove deployments, not historical identities: battle/family records may still
// reference these armies and people. Occupation alone never eliminates a nation.
// The daily caller supplies only newly lost tags from its existing owner scan.
inline void military_cleanup_eliminated(json& w,const std::set<std::string>& eliminated) {
    using namespace military_detail;
    if (eliminated.empty()) return;
    auto gone = [&](const std::string& tag) {
        return !neutral(tag) && eliminated.count(tag) != 0;
    };
    auto mutable_object = [](json& parent, const char* key) -> json* {
        auto it = parent.find(key);
        return it != parent.end() && it->is_object() ? &*it : nullptr;
    };
    auto& military = w["military"];
    if (auto* armies = mutable_object(military, "armies")) {
        for (auto& army : *armies) {
            if (!gone(str(army, "owner")) || !live(army)) continue;
            for (auto& regiment : army["regiments"]) {
                regiment["men"] = 0;
                regiment["morale"] = 0.;
                if (auto* carries = mutable_object(military, "attrition_carries")) {
                    carries->erase(str(regiment, "regiment_id"));
                }
            }
            update(army);
            army["disband_reason"] = "country_eliminated";
            for (const auto key : {"movement", "general_id", "leader_skills", "reinforce_army", "reinforce_retry_day", "routed_from"}) {
                army.erase(key);
            }
        }
    }
    if (auto* garrisons = mutable_object(military, "garrisons")) {
        for (auto it = garrisons->begin(); it != garrisons->end();) {
            if (gone(str(it.value(), "owner"))) it = garrisons->erase(it);
            else ++it;
        }
    }
    for (auto& province : w["provinces"]) {
        if (gone(controller(province))) {
            province["controller"] = str(province, "owner");
            province.erase("occupation_since");
        }
    }
    if (auto* relations = mutable_object(military, "relations")) {
        for (auto& relation : relations->items()) {
            const auto split = relation.key().find('|');
            if (split != std::string::npos &&
                (gone(relation.key().substr(0, split)) || gone(relation.key().substr(split + 1)))) {
                relation.value()["status"] = "neutral";
            }
        }
    }
    if (auto* wars = mutable_object(military, "wars")) {
        for (auto& current : *wars) {
            if (gone(str(current, "a")) || gone(str(current, "b"))) current["active"] = false;
        }
    }
    if (auto* sieges = mutable_object(military, "sieges")) {
        for (auto it = sieges->begin(); it != sieges->end();) {
            const auto& province = object(object(w, "provinces"), it.key());
            if (gone(str(it.value(), "owner")) || !war(w, str(it.value(), "owner"), controller(province))) {
                it = sieges->erase(it);
            } else ++it;
        }
    }
    if (auto* battles = mutable_object(military, "battles")) {
        std::map<std::string, std::vector<std::string>> present;
        for (const auto& army : object(military, "armies").items()) {
            if (live(army.value()) && men(army.value()) > 0) present[physical(army.value())].push_back(army.key());
        }
        for (auto& battle : battles->items()) {
            if (str(battle.value(), "status") == "active" && !opposed(w, present[battle.key()])) {
                battle.value()["status"] = "resolved";
            }
        }
    }
    if (auto* nation = mutable_object(w, "nation")) {
        if (auto* projects = mutable_object(*nation, "projects")) {
            for (auto it = projects->begin(); it != projects->end();) {
                if (!gone(str(it.value(), "owner"))) { ++it; continue; }
                const auto advisor = str(it.value(), "advisor");
                auto* people = mutable_object(w, "people");
                auto* records = people ? mutable_object(*people, "records") : nullptr;
                if (records && records->contains(advisor) && str((*records)[advisor], "advisor_task") == it.key()) {
                    (*records)[advisor].erase("advisor_task");
                }
                it = projects->erase(it);
            }
        }
        if (auto* leaders = mutable_object(*nation, "leaders")) {
            for (auto& leader : *leaders) {
                if (gone(str(leader, "owner"))) leader["retired"] = true;
            }
        }
        if (auto* assignments = mutable_object(*nation, "assignments")) {
            for (auto it = assignments->begin(); it != assignments->end();) {
                const auto leader = it.value().is_string() ? it.value().get<std::string>() : "";
                const bool lost_army = gone(str(object(object(military, "armies"), it.key()), "owner"));
                const bool lost_general = gone(str(object(object(*nation, "leaders"), leader), "owner"));
                if (lost_army || lost_general) it = assignments->erase(it);
                else ++it;
            }
        }
    }
    if (auto* actors = mutable_object(w, "actors")) {
        if (auto* tasks = mutable_object(*actors, "tasks")) {
            for (auto it = tasks->begin(); it != tasks->end();) {
                const bool lost_target = str(it.value(), "type") == "improve_relations" && gone(str(it.value(), "target"));
                if (gone(str(it.value(), "owner")) || lost_target) it = tasks->erase(it);
                else ++it;
            }
        }
    }
    if (auto* peace = mutable_object(w, "peace")) {
        if (auto* ai = mutable_object(*peace, "ai")) {
            for (const auto key : {"defeated_since", "surrenders"}) {
                if (auto* records = mutable_object(*ai, key)) {
                    for (auto it = records->begin(); it != records->end();) {
                        if (gone(it.key()) || gone(str(it.value(), "victor"))) it = records->erase(it);
                        else ++it;
                    }
                }
            }
        }
    }
    for (const auto& tag : eliminated) {
        if (neutral(tag) || !w["countries"].contains(tag)) continue;
        jp_shogunate::close_estate(w,tag);
        auto& country = w["countries"][tag];
        country["eliminated"] = true;
        country["recruitment_queue"] = json::array();
        country["manpower"] = 0;
        country["monthly_army_upkeep"] = 0;
        country["governed_territories"] = 0;
        country["unconditional_surrender"] = false;
        country.erase("surrender_to");
        if (country.contains("employed_advisors")) country["employed_advisors"] = json::array();
        if (auto* summary = mutable_object(country, "agent_summary")) {
            for (auto& role : *summary) { role["available"] = 0; role["max"] = 0; }
        }
        if (auto* carries = mutable_object(military, "food_carries")) carries->erase(tag);
    }
}

// Used at ownership-changing settlements and once during legacy-save repair.
// Optional candidates limit normal peace to its actual participants; legacy
// repair derives candidates from deployments and leaves dormant formable tags alone.
inline void military_cleanup_inactive_countries(json& w,const std::set<std::string>* candidates=nullptr) {
    using namespace military_detail;
    std::set<std::string> active, deployed, eliminated;
    for (const auto& province : object(w, "provinces")) {
        if (national_land(province)) active.insert(str(province, "owner"));
        if (controller(province) != str(province, "owner")) deployed.insert(controller(province));
    }
    if (candidates) deployed = *candidates;
    else {
        const auto& military = object(w, "military");
        for (const auto& army : object(military, "armies")) {
            if (live(army) && men(army) > 0) deployed.insert(str(army, "owner"));
        }
        for (const auto& garrison : object(military, "garrisons")) deployed.insert(str(garrison, "owner"));
        for (const auto& current : object(military, "wars")) {
            if (current.value("active", false)) { deployed.insert(str(current, "a")); deployed.insert(str(current, "b")); }
        }
        const auto& nation = object(w, "nation");
        for (const auto& project : object(nation, "projects")) deployed.insert(str(project, "owner"));
        for (const auto& leader : object(nation, "leaders")) {
            if (!leader.value("retired", false)) deployed.insert(str(leader, "owner"));
        }
        for (const auto& task : object(object(w, "actors"), "tasks")) deployed.insert(str(task, "owner"));
        for (const auto& country : object(w, "countries").items()) {
            if (!array(country.value(), "recruitment_queue").empty() || !array(country.value(), "employed_advisors").empty()) {
                deployed.insert(country.key());
            }
        }
    }
    for (const auto& tag : deployed) {
        if (!neutral(tag) && object(w, "countries").contains(tag) && !active.count(tag)) eliminated.insert(tag);
    }
    military_cleanup_eliminated(w, eliminated);
    for (const auto& tag : active) {
        auto country = w["countries"].find(tag);
        if (country != w["countries"].end() && country->value("eliminated", false)) (*country)["eliminated"] = false;
    }
}
inline void military_initialize(json& w,const std::map<std::string,int>* opening_regiments=nullptr) {
    using namespace military_detail;if(!w.contains("countries")||!w["countries"].is_object())w["countries"]=json::object();if(!w.contains("provinces")||!w["provinces"].is_object())w["provinces"]=json::object();
    if(!w.contains("military")||!w["military"].is_object())w["military"]=json::object();auto& m=w["military"];
    if(!m.value("light_infantry_retired",false)){
        bool converted=false;
        for(const auto key:{"armies","garrisons"})for(auto& a:m[key]){
            bool changed=false;
            for(auto& r:a["regiments"])if(str(r,"unit")=="light_infantry"){r["unit"]="infantry";converted=changed=true;}
            if(changed)update(a);
        }
        for(auto& c:w["countries"])for(auto& order:c["recruitment_queue"])if(str(order,"unit")=="light_infantry"){order["unit"]="infantry";converted=true;}
        for(auto& battle:m["battles"])for(auto& r:battle["unit_snapshot"])if(str(r,"unit")=="light_infantry")r["unit"]="infantry";
        if(converted)w["log"].push_back("Retired Light Infantry converted to Infantry; strength, identities and training progress retained.");
        m["light_infantry_retired"]=true;
    }
    if(number(m,"schema_version")==1)return;
    for(const auto& k:{"armies","garrisons","wars","relations","battles","sieges","attrition_carries","food_carries","subjects","declarations"})if(!m.contains(k)||!m[k].is_object())m[k]=json::object();
    if(!m.contains("events")||!m["events"].is_array())m["events"]=json::array();if(!m.contains("next_army_id"))m["next_army_id"]=1;if(!m.contains("next_regiment_id"))m["next_regiment_id"]=1;if(!m.contains("current_day"))m["current_day"]=number(w,"day",number(w,"turn",0));if(!m.contains("last_day"))m["last_day"]=number(m,"current_day");
    const CapitalScope capital_scope(w);
    const auto& groups = capital_scope.view().owned;
    for(auto& c:w["countries"].items()) {
        static const ProvinceIds empty;
        const auto owned = groups.find(c.key());
        const auto reserve = limits(w,c.key(),owned == groups.end() ? &empty : &owned->second);
        if(!c.value().contains("manpower"))c.value()["manpower"]=reserve.first;
        c.value()["manpower"]=std::clamp(number(c.value(),"manpower"),0,reserve.first);
        if(c.value().contains("manpower_recovery_credit")&&(!c.value()["manpower_recovery_credit"].is_number()||real(c.value(),"manpower_recovery_credit")<0||real(c.value(),"manpower_recovery_credit")>=1))throw std::invalid_argument("Invalid manpower recovery credit.");
        if(!c.value().contains("recruitment_queue")||!c.value()["recruitment_queue"].is_array())c.value()["recruitment_queue"]=json::array();
        if(!c.value().contains("stability"))c.value()["stability"]=75.;
        if(!c.value().contains("treasury"))c.value()["treasury"]=100.;
        if(!c.value().contains("resources"))c.value()["resources"]={{"food",8},{"iron",5},{"wood",6},{"spices",4}};
        c.value()["manpower_capacity"]=reserve.first;c.value()["manpower_daily"]=reserve.second;c.value()["army_capacity"]=force_capacity(w,c.key());
    }
    if(!m.value("initial_armies_seeded",false)) {
        if(m["armies"].empty()) {
            const auto shogun=jp_shogunate::holder(w);
            for(const auto& c:w["countries"].items())if(!neutral(c.key())) {
                const auto cap=capital(w,c.key());
                if(cap.empty())continue;
                const int size=opening_regiments && opening_regiments->count(c.key()) ? opening_regiments->at(c.key()) : 3;
                const auto key=create(w,c.key(),cap,"infantry",size);
                if(c.key()==shogun)m["armies"][key]["name"]="Shogunal Guard";
                else if(ming::member(c.value())){
                    const auto title=str(c.value(),"short_name",c.key());
                    m["armies"][key]["name"]=c.key()==ming::throne?"Imperial Guard":
                        c.key()=="JM01"?"Yan Household Guard":title.ends_with(" Guard")?title:title+" Guard";
                }
            }
        }
        m["initial_armies_seeded"]=true;
    }
    m["schema_version"]=1;
}

inline double military_monthly_upkeep(const json& w,const std::string& tag) {
    using namespace military_detail;double total=0.;for(const auto& a:object(object(w,"military"),"armies").items())if(str(a.value(),"owner")==tag&&live(a.value()))for(const auto& r:array(a.value(),"regiments"))total+=std::max(0,number(r,"men"))/200.*unit(str(r,"unit")).monthly;
    for(const auto& a:object(object(w,"military"),"garrisons").items())if(str(a.value(),"owner")==tag)for(const auto& r:array(a.value(),"regiments"))total+=std::max(0,number(r,"men"))/200.*unit(str(r,"unit")).monthly;return std::ceil(total-1e-9);
}

inline json military_queue_recruit(json& w,const std::string& tag,const std::string& province,const std::string& requested,int quantity=1) {
    using namespace military_detail;
    military_initialize(w);
    const auto type=lower_unit(requested);
    if(!valid_unit(type)||quantity<1||quantity>recruitment_limit)return result(false,"Choose 1 to 5 available regiments.");
    if(!w["countries"].contains(tag)||!w["provinces"].contains(province))return result(false,"Unknown country or province.");
    const auto& p=w["provinces"][province];
    if(!unit_available(w,tag,type))return result(false,unavailable_message(w,tag,type));
    if(!recruitable(p,tag))return result(false,"Recruitment requires owned and controlled inhabitable land.");
    if(str(w,"id")=="japan_1400"){
        const auto missing=site_message(p,*japan_units::find(type));
        if(!missing.empty())return result(false,missing);
    }
    auto& queue=w["countries"][tag]["recruitment_queue"];
    const auto room=recruitment_room(w,tag,queue,quantity);
    if(!room.at("ok").get<bool>())return room;
    queue.push_back(recruitment_order(w,province,type,quantity));
    if(str(w,"id")=="japan_1400")queue.back()["local_training"]=true;
    event(w,tag+" queued "+std::to_string(quantity)+" "+type+" at "+str(p,"name",province));
    return result(true,"Recruitment queued; payment is charged when each regiment completes.");
}

inline json military_queue_army_recruits(json& w,const std::string& tag,const std::string& key,const json& quantities) {
    using namespace military_detail;
    military_initialize(w);
    const auto& armies=w.at("military").at("armies");
    const auto army=armies.find(key);
    if(army==armies.end()||str(*army,"owner")!=tag||!live(*army)||army->contains("reinforce_army"))
        return result(false,"Select a regular army you control.");
    if(!quantities.is_object())return result(false,"Choose regiments to recruit.");
    int total=0;
    for(const auto& [type,count]:quantities.items()){
        if(!valid_unit(type)||!count.is_number_integer()||count<0||count>recruitment_limit)
            return result(false,"Choose 1 to 5 available regiments.");
        if(count>0 && !unit_available(w,tag,type))return result(false,unavailable_message(w,tag,type));
        total+=count.get<int>();
    }
    if(total==0)return result(false,"Choose at least one regiment.");
    auto& queue=w["countries"][tag]["recruitment_queue"];
    const auto room=recruitment_room(w,tag,queue,total);
    if(!room.at("ok").get<bool>())return room;

    std::set<std::string> busy;
    for(const auto& order:queue)busy.insert(str(order,"province"));
    std::map<std::string,std::vector<std::string>> incoming;
    const auto& provinces=w.at("provinces");
    for(const auto& [id,province]:provinces.items())
        for(const auto& neighbour:travel_neighbors(province))
            if(neighbour.is_string())incoming[neighbour.get_ref<const std::string&>()].push_back(id);
    auto destination=reinforcement_destination(*army);
    if(!reinforcement_transit(w,destination,tag) && str(*army,"status")=="moving")
        destination=physical(*army);
    json planned=json::array();
    const bool japan=str(w,"id")=="japan_1400";
    std::vector<std::string> sites;
    if(japan){
        std::vector<std::string> types;
        for(const auto& [type,count]:quantities.items())types.insert(types.end(),count.get<int>(),type);
        auto plan=japan_training_sites(w,tag,destination,incoming,busy,types,sites);
        if(!plan.at("ok").get<bool>())return plan;
    }
    for(const auto& [type,count]:quantities.items()){
        for(int i=0;i<count.get<int>();++i){
            const auto site=japan?sites.at(planned.size()):nearest_recruitment_site(w,tag,destination,incoming,busy,unit(type).travel);
            if(site.empty())return result(false,"Only "+std::to_string(planned.size())+" free recruitment site(s) have a safe land route. Requested "+std::to_string(total)+".");
            auto order=recruitment_order(w,site,type,1);
            order["reinforce_army"]=key;
            if(japan)order["local_training"]=true;
            planned.push_back(std::move(order));
            busy.insert(site);
        }
    }
    for(const auto& order:planned){
        queue.push_back(order);
        const auto site=str(order,"province");
        event(w,tag+" queued "+str(order,"unit")+" for "+str(*army,"name",key)+" at "+str(provinces.at(site),"name",site));
    }
    return result(true,std::to_string(total)+" regiment(s) queued for "+str(*army,"name",key)+".");
}

inline json military_cancel_recruitment(json& w,const std::string& tag) {
    military_initialize(w);if(!w["countries"].contains(tag))return military_detail::result(false,"Unknown country.");w["countries"][tag]["recruitment_queue"]=json::array();return military_detail::result(true,"Recruitment cancelled.");
}

inline json military_order_move(json& w,const std::string& tag,const std::string& key,const std::string& target) {
    using namespace military_detail;military_initialize(w);auto& as=w["military"]["armies"];auto it=as.find(key);if(it==as.end()||str(*it,"owner")!=tag||!live(*it))return result(false,"Select an army you control.");auto& a=*it;std::string source=str(a,"province");
    const auto status=str(a,"status");if(status=="engaged"||status=="sieging"||status=="returning")return result(false,"Army is engaged or withdrawing; use Retreat after Dusk.");
    if(status=="moving") {const auto mv=object(a,"movement");if(2*(day(w)-number(mv,"departure_day"))>=number(mv,"travel_days",1))return result(false,"Movement is locked after halfway through the current leg.");source=str(mv,"source");}
    const auto path=route(w,source,target,tag);if(path.size()<2)return result(false,"No legal land route. Hostile territory may only be the final destination.");json rest=json::array();for(std::size_t i=2;i<path.size();++i)rest.push_back(path[i]);a.erase("reinforce_army");a.erase("reinforce_retry_day");dispatch(w,a,source,path[1],rest);auto answer=result(true,"Army dispatched.");answer["route"]=path;answer["travel_days"]=number(a["movement"],"travel_days");return answer;
}

inline json military_configure_war(json& w,const json& rules) {
    using namespace military_detail;if(!rules.is_object()||!rules.contains("types")||!rules["types"].is_object())return result(false,"Invalid casus belli configuration.");
    for(const auto& item:rules["types"].items()){if(!item.value().is_object()||!item.value().contains("stability_extra")||!item.value()["stability_extra"].is_number_integer()||!item.value().contains("goals")||!item.value()["goals"].is_array()||item.value()["goals"].empty())return result(false,"Invalid casus belli rule.");for(const auto& goal:item.value()["goals"])if(!goal.is_string()||(goal!="province"&&goal!="capital"&&goal!="battles"))return result(false,"Unknown casus belli goal.");}
    military_initialize(w);w["military"]["war_rules"]=rules;return result(true,"War configuration loaded.");
}

// Regional invasions can evaluate the same large vassal coalition for
// several attackers. Nothing in this planning pass changes titles, province
// ownership or development. Keep the best untitled province per legal owner
// and the (usually sparse) foreign cores/claims. Revalidate each claim below.
struct WarReview {
    struct Realm {
        std::string best;
        Holdings cores,claims;
    };
    std::map<std::string,Realm> realms;

    const Realm& index(const json& ps,const std::string& tag,const ProvinceIds& ids){
        auto [it,inserted]=realms.try_emplace(tag);
        auto& row=it->second;
        if(!inserted)return row;
        double maximum=0.;
        for(const auto& id:ids){
            const auto& p=ps.at(id);
            double score=0.;
            for(const auto& value:military_detail::object(p,"development"))
                if(value.is_number())score+=value.get<double>();
            // Same serialized goal tie-break as the final planner. Most IDs
            // are plain ASCII, but custom maps may use escaped characters.
            if(row.best.empty() || score>maximum ||
               (score==maximum && json(id).dump()>json(row.best).dump())){
                row.best=id;
                maximum=score;
            }
            for(const auto& [other,_]:military_detail::object(p,"cores").items())
                if(other!=tag)row.cores[other].push_back(id);
            for(const auto& [other,_]:military_detail::object(p,"claims").items())
                if(other!=tag)row.claims[other].push_back(id);
        }
        return row;
    }
};

// A review only needs its highest priority valid casus belli. The player
// still sees every option, with the original goal ordering and tie breaks.
inline json military_war_options(const json& w,const std::string& attacker,const std::string& target,WarReview* review=nullptr) {
    using namespace military_detail;
    const CapitalScope capital_scope(w);
    const auto opponents=participants(w,root(w,target),true);
    const auto& owned=capital_scope.view().owned;
    const auto& ps=object(w,"provinces");
    const auto& rules=object(war_rules(w),"types");
    const bool subject=subjects(w).contains(attacker);
    auto options=json::object();
    const auto seat=capital(w,target);
    const bool has_seat=ps.contains(seat) && opponents.count(province_owner(ps.at(seat)));
    auto consider=[&](const std::string& key,const json& rule) {
        if(key=="take_mandate"&&!mandate_effects::challenge(w,attacker,target))return;
        if(subject && key!="take_mandate")return;
        if(key=="religious"){
            const auto& countries=object(w,"countries");
            const auto a=str(object(countries,attacker),"primary_religion"),b=str(object(countries,target),"primary_religion");
            if(a.empty()||b.empty()||a=="Unknown"||b=="Unknown"||a==b||opinion(w,attacker,target)>0)return;
        }
        if(key=="humiliation"&&opinion(w,attacker,target)>-50)return;
        const auto role=str(rule,"title");
        const auto& kinds=array(rule,"goals");
        const bool provinces=std::find(kinds.begin(),kinds.end(),"province")!=kinds.end();
        std::vector<const std::string*> choices;
        if(provinces || !role.empty()){
            for(const auto& opponent:opponents){
                const auto group=owned.find(opponent);
                if(group==owned.end())continue;
                if(review && group->second.size()>=48 && opponent!=attacker &&
                   (role.empty() || role=="cores" || role=="claims")){
                    const auto& realm=review->index(ps,opponent,group->second);
                    if(role.empty())choices.push_back(&realm.best);
                    else{
                        const auto& titles=role=="cores"?realm.cores:realm.claims;
                        const auto claimant=titles.find(attacker);
                        if(claimant!=titles.end())for(const auto& id:claimant->second)
                            if(title(w,ps.at(id),role,attacker))choices.push_back(&id);
                    }
                    continue;
                }
                for(const auto& id:group->second)
                    if(role.empty() || title(w,ps.at(id),role,attacker))choices.push_back(&id);
            }
            if(!role.empty() && choices.empty())return;
            if(opponents.size()>1)std::sort(choices.begin(),choices.end(),[](auto a,auto b){return *a<*b;});
        }
        json goals=json::array();
        for(const auto& kind:kinds){
            if(kind=="province"){
                for(auto id:choices)goals.push_back(json::array({"province",*id}));
            }else if(kind=="capital"){
                if(has_seat)goals.push_back(json::array({"capital",seat}));
            }else goals.push_back(json::array({"battles",nullptr}));
        }
        if(!goals.empty()){
            options[key]=rule;
            options[key]["goals"]=std::move(goals);
        }
    };
    if(review){
        for(const auto key:{"take_mandate","reconquest","conquest","religious","humiliation","no_cb"}){
            auto rule=rules.find(key);
            if(rule!=rules.end())consider(key,*rule);
            if(!options.empty())break;
        }
    }else for(const auto& [key,rule]:rules.items())consider(key,rule);
    return options;
}

// Cheap common preconditions for player previews and AI reviews. Test these
// before enumerating a rival's entire realm, which can include every vassal.
inline const char* military_war_blocker(const json& w,const std::set<std::string>& players,
                                        const std::string& attacker,const std::string& target) {
    using namespace military_detail;
    if(attacker==target||!players.count(attacker)||!players.count(target))return "Choose two active nations.";
    if(!diplomatic_knows(w,attacker,target))return unknown_diplomatic_target;
    const auto first=root(w,attacker),second=root(w,target);
    if(first.empty()||second.empty())return "Cyclic or malformed subject hierarchy.";
    const bool challenge=mandate_effects::challenge(w,attacker,target)&&str(object(subjects(w),attacker),"kind")=="tributary";
    if(first==second&&!challenge)return "Cannot attack your subject hierarchy.";
    if(subjects(w).contains(attacker)&&!challenge)return "A subject cannot declare an independent war.";
    if(war(w,attacker,target))return "Already at war.";
    return nullptr;
}

// AI already enumerates goals to rank a rival. Reuse that exact list for
// allied and solo estimates within this read-only decision only. A real
// declaration always rebuilds it through the public preview below.
inline json military_war_estimate(const json& w,const std::string& attacker,const std::string& target,
    const std::string& requested_cb,const json& requested_goal,const json& allies,const json* ranked) {
    using namespace military_detail;const CapitalScope capital_scope(w);json out={{"valid",false},{"reason",""},{"attacker",attacker},{"target",target},{"attackers",json::array()},{"defenders",json::array()},{"calls",json::object()},{"defensive_calls",json::object()}};
    auto reject=[&](const std::string& why){out["reason"]=why;return out;};const auto& players=capital_scope.view().active;
    if(const auto* why=military_war_blocker(w,players,attacker,target))return reject(why);
    const auto defender=root(w,target);auto attack=participants(w,attacker),defense=participants(w,defender,true);if(!players.count(defender))return reject("The defending overlord is inactive.");if(attack.empty()||defense.empty())return reject("A war leader has no land.");
    if(mandate_effects::challenge(w,attacker,target))for(const auto& member:attack)defense.erase(member);
    const auto* defensive_allies = MilitaryPlanningIndex::allies(w,defender);
    const auto* offensive_allies = MilitaryPlanningIndex::allies(w,attacker);
    std::vector<std::string> defensive_candidates;
    for (const auto& ally : defensive_allies ? *defensive_allies : players)
        if (players.count(ally) && !attack.count(ally) && !defense.count(ally))
            defensive_candidates.push_back(ally);
    for(const auto& ally:defensive_candidates)if(str(relation(w,defender,ally),"status")=="alliance") {
        auto why=ally_reason(w,ally,defender,attack,true);const auto group=participants(w,ally,true);if(why.empty())for(const auto& x:group)for(const auto& y:defense)if(war(w,x,y))why="At war with a defending participant";out["defensive_calls"][ally]=why;if(why.empty())defense.insert(group.begin(),group.end());
    }
    for(const auto& ally:offensive_allies ? *offensive_allies : players)if(players.count(ally)&&!attack.count(ally)&&!defense.count(ally)&&str(relation(w,attacker,ally),"status")=="alliance") {
        auto why=ally_reason(w,ally,attacker,defense);const auto group=participants(w,ally);if(why.empty())for(const auto& x:group)for(const auto& y:attack)if(war(w,x,y))why="At war with an attacking participant";out["calls"][ally]=why;
    }
    if(!allies.is_array())return reject("Allies must be a country-tag array.");for(const auto& allyv:allies){if(!allyv.is_string())return reject("Invalid allied country.");const auto ally=allyv.get<std::string>();if(!out["calls"].contains(ally)||out["calls"][ally]!="")return reject("A selected ally cannot join this war.");const auto group=participants(w,ally);attack.insert(group.begin(),group.end());}
    for(const auto& x:attack)if(defense.count(x))return reject("Conflicting sides.");for(const auto* group:{&attack,&defense})for(const auto& x:*group)for(const auto& y:*group)if(x!=y&&war(w,x,y))return reject("Participants on one side are already enemies.");for(const auto& x:attack)for(const auto& y:defense)if(number(relation(w,x,y),"truce_until",-1)>=day(w))return reject("An active participant truce prevents this war.");
    if(!ranked)out["options"]=military_war_options(w,attacker,target);
    const auto& options=ranked?*ranked:out.at("options");
    if(options.empty())return reject("No available war goal.");std::string cb=requested_cb;
    if(cb.empty())for(const std::string preferred:{"take_mandate","reconquest","conquest","religious","humiliation","no_cb"})if(options.contains(preferred)){cb=preferred;break;}if(cb.empty())cb=options.begin().key();if(!options.contains(cb))return reject("This casus belli is no longer valid.");
    const json goal=requested_goal.is_null()?options[cb]["goals"][0]:requested_goal;bool valid_goal=false;for(const auto& g:options[cb]["goals"])if(g==goal)valid_goal=true;if(!valid_goal)return reject("This war goal is no longer valid.");
    int pact_cost=0;for(const auto& p:defense)if(number(relation(w,attacker,p),"non_aggression_until",-1)>=day(w))pact_cost=5;const int cost=std::max(0,15+number(options[cb],"stability_extra"))+pact_cost;
    double offense=0.,defense_strength=0.;for(const auto& p:attack)offense+=strength(w,p);for(const auto& p:defense)defense_strength+=strength(w,p);
    out.update({{"valid",true},{"defender",defender},{"attackers",attack},{"defenders",defense},{"cb",cb},{"goal",goal},{"cost",cost},{"pact_cost",pact_cost},{"breaking_alliance",str(relation(w,attacker,target),"status")=="alliance"},{"attack_strength",offense},{"defense_strength",defense_strength}});return out;
}

inline json military_war_preview(const json& w,const std::string& attacker,const std::string& target,const std::string& requested_cb="",const json& requested_goal=json(),const json& allies=json::array()) {
    return military_war_estimate(w,attacker,target,requested_cb,requested_goal,allies,nullptr);
}

inline json military_declare_war(json& w,const std::string& a,const std::string& b,const std::string& cb="",const json& goal=json(),const json& requested_allies=json()) {
    using namespace military_detail;military_initialize(w);const CapitalScope capital_scope(w);auto plan=military_war_preview(w,a,b,cb,goal);if(!plan.value("valid",false))return result(false,str(plan,"reason"));json allies=requested_allies;
    if(allies.is_null()){allies=json::array();for(const auto& call:plan["calls"].items())if(call.value()=="")allies.push_back(call.key());}plan=military_war_preview(w,a,b,cb,goal,allies);if(!plan.value("valid",false))return result(false,str(plan,"reason"));
    if(str(plan,"cb")=="take_mandate"&&str(object(subjects(w),a),"kind")=="tributary"){w["nation"]["subjects"].erase(a);w["military"]["subjects"].erase(a);w["countries"][a].erase("overlord");w["countries"][a].erase("subject_kind");}
    auto& m=w["military"];const auto id=std::to_string(day(w))+":"+a+":"+b;m["declarations"][id]={{"id",id},{"attacker",a},{"defender",plan["defender"]},{"target",b},{"attackers",plan["attackers"]},{"defenders",plan["defenders"]},{"cb",plan["cb"]},{"goal",plan["goal"]}};
    for(const auto& xv:plan["attackers"])for(const auto& yv:plan["defenders"]) {
        const auto x=xv.get<std::string>(),y=yv.get<std::string>();if(war(w,x,y))continue;auto& rel=m["relations"][pair(x,y)];
        if(str(w,"id")=="japan_1400"){
            if(x==a){
                rel["jp_invader"]=x;rel["jp_invasion_day"]=day(w);
                if(str(rel,"status")=="alliance"||number(rel,"non_aggression_until",-1)>=day(w)||rel.contains("jp_ties_until")){
                    rel["jp_breach_by"]=x;rel["jp_breach_day"]=day(w);
                }
            }
            if(rel.is_object()){rel.erase("access_until");rel.erase("access_grants");}
        }
        diplomatic_encounter(w,x,y);diplomatic_encounter(w,y,x);
        rel["status"]="war";rel["non_aggression_until"]=0;
        break_clan_pact(w,rel,x,y);
        m["wars"][pair(x,y)]={{"a",std::min(x,y)},{"b",std::max(x,y)},{"attacker",x},{"defender",y},{"casus_belli",plan["cb"]},{"objective",plan["goal"][1]},{"objective_kind",plan["goal"][0]},{"declaration_id",id},{"active",true},{"start_day",day(w)},{"battle_score",0.},{"siege_score",0.},{"objective_score",0.},{"score",0.},{"last_month",day(w)/30},{"casualties",{{x,0},{y,0}}}};
    }
    const auto human=str(w,"player_tag");bool joined=false;
    for(const auto side:{"attackers","defenders"})for(const auto& tag:plan[side])if(tag==human)joined=true;
    if(joined&&a!=human&&w.contains("events"))w["events"]["pending"].push_back({{"type","notice"},{"heading","War Declared"},{"title",str(w["countries"][a],"name",a)+" declared war"},{"description","Your nation has been called into this war. Open the war banner for sides and statistics."}});
    systems::reputation(w,a,0,str(plan,"cb")=="reconquest"?1.:str(plan,"cb")=="no_cb"?8.:3.);
    auto& country=w["countries"][a];const int cost=number(plan,"cost");country["stability"]=std::max(0.,real(country,"stability",75.)-cost);event(w,a+" declared war on "+b+"; "+str(plan,"cb")+"; stability -"+std::to_string(cost));auto answer=result(true,"War declared.");answer["plan"]=plan;return answer;
}

inline json military_make_peace(json& w,const std::string& a,const std::string& b) {
    using namespace military_detail;military_initialize(w);if(!war(w,a,b))return result(false,"Countries are not at war.");auto& m=w["military"];const auto& current=object(m["wars"],pair(a,b));const auto identifier=str(current,"declaration_id");const auto declaration=object(object(m,"declarations"),identifier);
    std::set<std::string> ended,parties;const auto leader=str(declaration,"attacker"),defender=str(declaration,"defender"),target=str(declaration,"target");
    const bool end_coalition=!declaration.empty()&&((a==leader&&(b==defender||b==target))||(b==leader&&(a==defender||a==target)));
    if(end_coalition) {for(const auto& wi:m["wars"].items())if(str(wi.value(),"declaration_id")==identifier&&wi.value().value("active",false))ended.insert(wi.key());}
    else {const auto first=participants(w,a),second=participants(w,b);for(const auto& x:first)for(const auto& y:second)if(war(w,x,y))ended.insert(pair(x,y));}
    if(ended.empty())ended.insert(pair(a,b));
    for(const auto& key:ended){auto& rel=m["relations"][key];rel["status"]="neutral";rel["truce_until"]=day(w)+730;auto& wi=m["wars"][key];wi["active"]=false;parties.insert(str(wi,"a"));parties.insert(str(wi,"b"));}
    for(auto& p:w["provinces"].items())if(ended.count(pair(str(p.value(),"owner"),controller(p.value()))))p.value()["controller"]=str(p.value(),"owner");
    for(auto it=m["sieges"].begin();it!=m["sieges"].end();)if(w["provinces"].contains(it.key())&&ended.count(pair(str(*it,"owner"),controller(w["provinces"][it.key()]))))it=m["sieges"].erase(it);else++it;
    for(auto& item:m["armies"].items()) {auto& army=item.value();const auto tag=str(army,"owner");if(!parties.count(tag)||!live(army))continue;const auto p=physical(army);
        if(!allowed(w,p,tag)){const auto cap=capital(w,tag);if(!cap.empty())land_army(w,army,cap);}
        else if(army.contains("movement")&&!allowed(w,str(army["movement"],"target"),tag))land_army(w,army,p);
        else if(str(army,"status")=="engaged"||str(army,"status")=="sieging")land_army(w,army,p);
    }
    for(auto& battle:m["battles"].items()){std::vector<std::string> keys;for(const auto& army:m["armies"].items())if(live(army.value())&&physical(army.value())==battle.key())keys.push_back(army.key());if(!opposed(w,keys))battle.value()["status"]="resolved";}
    event(w,a+" and "+b+" signed white peace; 730-day truce.");return result(true,"White peace signed; occupations returned and a 730-day truce started.");
}

inline json military_treaty(json& w,const std::string& a,const std::string& b,const std::string& action) {
    if(!diplomatic_knows(w,a,b))return military_detail::result(false,unknown_diplomatic_target);
    if(military_detail::str(w,"id")=="japan_1400"){
        military_initialize(w);
        return military_detail::clan_treaty(w,a,b,action);
    }
    using namespace military_detail;military_initialize(w);if(a==b||neutral(a)||neutral(b)||!w["countries"].contains(a)||!w["countries"].contains(b))return result(false,"Choose two countries.");auto& rel=w["military"]["relations"][pair(a,b)];
    const double prestige_cost=state_finance::power(w,a,systems::diplomatic_cost(w,action));
    if(real(w["countries"][a],"prestige")<prestige_cost)return result(false,"Insufficient prestige for this diplomatic action.");
    if(action=="improve_relations") {
        if(war(w,a,b)){rel["opinion"]=-100;return result(false,"Relations cannot be improved while at war; opinion is set to -100.");}
        auto& country=w["countries"][a];const double gold=state_finance::price(w,a,25);if(real(country,"treasury")<gold)return result(false,"Improving relations costs 25 gold.");country["treasury"]=state_finance::money(real(country,"treasury")-gold);systems::reputation(w,a,-prestige_cost,0);rel["opinion"]=std::min(200,number(rel,"opinion")+25);return result(true,"Relations improved by 25 for 25 gold.");
    }
    if(action=="end_alliance"){if(str(rel,"status")!="alliance")return result(false,"There is no alliance to end.");rel["status"]="neutral";systems::reputation(w,a,0,3);return result(true,"Alliance ended.");}
    if(war(w,a,b))return result(false,"This agreement requires peace first.");double chance=0.;std::string field;int duration=0;
    if(action=="non_aggression") {
        if(number(rel,"non_aggression_until",-1)>=day(w))return result(false,"A non-aggression pact is already active.");int ours=0,theirs=0;for(const auto& p:w["provinces"].items()){if(str(p.value(),"owner")==a)++ours;if(str(p.value(),"owner")==b)++theirs;}chance=.68+std::clamp((ours-theirs)*.025,-.20,.18);field="non_aggression_until";duration=4;
    }else if(action=="access"){chance=.72;field="access_until";duration=30;}
    else if(action=="alliance") {
        if(str(rel,"status")=="alliance")return result(false,"An alliance already exists.");int ours=0,theirs=0;for(const auto& army:object(w["military"],"armies").items())if(live(army.value()))for(const auto& r:array(army.value(),"regiments"))if(number(r,"men")>0){if(str(army.value(),"owner")==a)++ours;if(str(army.value(),"owner")==b)++theirs;}chance=.52+std::clamp((ours-theirs)/100.,-.18,.18);
    }else return result(false,"Unknown diplomatic action.");
    chance=std::clamp(chance+systems::diplomatic_modifier(w,a)/200.+number(rel,"opinion")/1000.,.02,.98);
    systems::reputation(w,a,-prestige_cost,0);const bool accepted=random_unit(w)<=chance;if(accepted){if(action=="alliance")rel["status"]="alliance";else rel[field]=day(w)+duration;}auto out=result(true,accepted?"Agreement accepted.":"Agreement rejected.");out["accepted"]=accepted;out["chance"]=chance;if(accepted&&duration)out["expires_day"]=day(w)+duration;event(w,a+" offered "+action+" to "+b+(accepted?": accepted.":": rejected."));return out;
}

inline json military_replenish(json& w,const std::string& tag,const std::string& key) {
    using namespace military_detail;military_initialize(w);auto& as=w["military"]["armies"];if(!as.contains(key))return result(false,"Unknown army.");auto& a=as[key];const auto p=str(a,"province");
    if(str(w,"id")=="japan_1400"){
        if(str(a,"owner")!=tag || !live(a))return result(false,"Choose your own army.");
        if(a.value("request_replacements",false)){
            if(tag!=str(w,"player_tag"))return result(false,"Already reinforcing.");
            a.erase("request_replacements");a.erase("replacement_credit");
            return result(true,"Replacement orders cancelled.");
        }
        if(!replacement_home(w,a))return result(false,"Only Peasant regiments resting on an owned, controlled core may receive replacements.");
        if(!japan_missing(a))return result(false,"No depleted surviving Peasant regiments.");
        if(str(a,"status")!="stationed" && str(a,"status")!="visiting")return result(false,"Rest this army before calling for replacements.");
        if(SupplyAtlas{}.line(w,tag,p).ratio<=0.)return result(false,"No friendly supply line from the capital.");
        a["request_replacements"]=true;
        return result(true,"Replacements requested. Daily deliveries use manpower and 1 gold per 100 men before inflation.");
    }
    if(str(a,"owner")!=tag||str(a,"status")!="stationed"||!w["provinces"].contains(p)||str(w["provinces"][p],"owner")!=tag||controller(w["provinces"][p])!=tag)return result(false,"Replenish a stationary army in controlled homeland.");
    if(!replacement_home(w,a))return result(false,"Replacements require an owned, controlled core province.");
    int missing=0;for(const auto& r:a["regiments"])if(number(r,"men")>0&&manpower::peasant(r))missing+=manpower::regiment_capacity(r)-number(r,"men");if(!missing)return result(false,"Regiments are already full.");auto& c=w["countries"][tag];const int food=(missing+199)/200;const double gold=state_finance::price(w,tag,(missing+99)/100);
    if(number(c,"manpower")<missing||real(c,"treasury")<gold||(!value_economy(w)&&number(c["resources"],"food")<food))return result(false,"Insufficient manpower, gold or provisions.");
    c["manpower"]=number(c,"manpower")-missing;
    manpower::record_spending(c,day(w),missing);
    c["treasury"]=state_finance::money(real(c,"treasury")-gold);if(!value_economy(w))c["resources"]["food"]=number(c["resources"],"food")-food;for(auto& r:a["regiments"])if(number(r,"men")>0&&manpower::peasant(r))r["men"]=manpower::regiment_capacity(r);update(a);return result(true,"Surviving regiments replenished.");
}

inline json military_retreat(json& w,const std::string& tag,const std::string& key) {
    using namespace military_detail;military_initialize(w);auto& as=w["military"]["armies"];if(!as.contains(key)||str(as[key],"owner")!=tag)return result(false,"Unknown army.");auto& a=as[key];const auto status=str(a,"status");if(status!="engaged"&&status!="sieging")return result(false,str(w,"id")=="japan_1400"?"Only an army in a battle or siege can withdraw.":"Retreat is available after Dusk in battle or siege.");const auto p=physical(a);std::string target;
    for(const auto& n:travel_neighbors(w["provinces"][p]))if(n.is_string()){const auto q=n.get<std::string>();if(allowed(w,q,tag)&&!war(w,tag,controller(w["provinces"][q]))){if(target.empty()||q<target)target=q;}}
    const auto origin=str(object(a,"movement"),"source");if(!origin.empty()&&allowed(w,origin,tag)&&!war(w,tag,controller(w["provinces"][origin])))target=origin;
    if(target.empty()){const int returned=disband_trapped(w,a);return result(true,"Army disbanded: no safe retreat. "+std::to_string(returned)+" manpower returned.");}dispatch(w,a,p,target,json::array(),true);event(w,str(a,"name",key)+" is withdrawing to "+target);
    if(str(w,"id")=="japan_1400" && status=="engaged"){
        // A voluntary withdrawal leaves the line now and has no rally bonus.
        a["routed_from"]=str(object(object(w["military"],"battles"),p),"id",p);
        a["movement"]["voluntary"]=true;
        return result(true,"Left the battle. Withdrawing to "+target+".");
    }
    return result(true,"Withdrawal started; the army remains at the battle origin until arrival, following v235 rules.");
}

inline json military_set_formation(json& w,const std::string& tag,const std::string& key,const std::string& formation) {
    using namespace military_detail;military_initialize(w);auto& as=w["military"]["armies"];
    if(!as.contains(key)||str(as[key],"owner")!=tag||!live(as[key]))return result(false,"Unknown army.");
    if(formation!="line"&&formation!="column"&&formation!="skirmish"&&formation!="wedge")return result(false,"Unknown formation.");
    as[key]["formation"]=formation;return result(true,"Formation changed.");
}

inline json military_merge(json& w,const std::string& tag,const std::vector<std::string>& keys) {
    using namespace military_detail;military_initialize(w);auto& as=w["military"]["armies"];if(keys.size()<2)return result(false,"Select at least two stationary armies.");
    std::set<std::string> seen;std::string province;
    for(const auto& key:keys){if(!seen.insert(key).second||!as.contains(key)||str(as[key],"owner")!=tag||str(as[key],"status")!="stationed")return result(false,"Merge requires distinct stationary armies you control.");const auto p=str(as[key],"province");if(province.empty())province=p;if(p!=province||controller(w["provinces"][p])!=tag)return result(false,"Armies must be in the same controlled province.");}
    for(const auto& key:keys){const auto& a=as[key];
        if(!str(a,"ronin_company").empty()||!str(a,"mercenary_company").empty())return result(false,"Ronin and mercenary armies cannot be merged.");
        for(const auto& r:array(a,"regiments"))if(!str(r,"ronin_company").empty()||!str(r,"mercenary_company").empty())return result(false,"Ronin and mercenary armies cannot be merged.");
    }
    std::string family,ronin_leader;
    for(const auto& key:keys)for(const auto& r:array(as[key],"regiments")){
        const auto& company=object(object(object(w,"ronin_court"),"companies"),str(r,"ronin_company"));
        if(company.empty())continue;
        const auto f=str(company,"family",str(object(object(w,"countries"),str(company,"origin")),"dynasty"));
        if(!family.empty()&&family!=f)return result(false,"Ronin companies of different families retain separate commands.");
        const auto locked=str(as[key],"general_id",str(company,"leader"));
        if(!ronin_leader.empty()&&ronin_leader!=locked)return result(false,"Ronin armies with different commanders cannot merge.");
        family=f;ronin_leader=locked;
    }
    auto& host=as[keys.front()];for(std::size_t i=1;i<keys.size();++i){auto& other=as[keys[i]];for(const auto& r:other["regiments"])host["regiments"].push_back(r);other["regiments"]=json::array();other["status"]="merged";other["merged_into"]=keys.front();other["men"]=0;other["composition"]={{"infantry",0},{"cavalry",0},{"artillery",0}};}update(host);
    if(!ronin_leader.empty()){
        const auto dismissed=str(host,"general_id");
        if(!dismissed.empty()&&dismissed!=ronin_leader&&object(object(w,"nation"),"leaders").contains(dismissed))
            w["nation"]["leaders"][dismissed]["available_after_day"]=day(w)+45;
        for(const auto& key:keys)w["nation"]["assignments"].erase(key);
        host["general_id"]=ronin_leader;host["leader_skills"]=object(object(object(w,"nation"),"leaders"),ronin_leader).value("skills",json::object());
        w["nation"]["assignments"][keys.front()]=ronin_leader;
    }
    const auto kept_leader=str(host,"general_id");
    for(const auto& key:keys)if(key!=keys.front()){
        const auto dismissed=str(as[key],"general_id");
        if(!dismissed.empty()&&dismissed!=kept_leader&&object(object(w,"nation"),"leaders").contains(dismissed))
            w["nation"]["leaders"][dismissed]["available_after_day"]=day(w)+45;
        w["nation"]["assignments"].erase(key);as[key].erase("general_id");
    }
    auto out=result(true,"Armies merged without changing regiment identities.");out["army_id"]=keys.front();return out;
}

inline json military_split(json& w,const std::string& tag,const std::string& key,const json& counts) {
    using namespace military_detail;military_initialize(w);auto& as=w["military"]["armies"];if(!as.contains(key)||str(as[key],"owner")!=tag||str(as[key],"status")!="stationed")return result(false,"Select a stationary army you control.");auto& a=as[key];if(controller(w["provinces"][str(a,"province")])!=tag)return result(false,"Army must be in controlled territory.");
    std::map<std::string,int> remaining;int requested=0;for(const auto& item:counts.items()){const auto& u=item.key();if(!valid_unit(u))return result(false,"Unknown regiment.");const int n=number(counts,u);if(n<0||n>number(object(a,"composition"),u))return result(false,"Invalid regiment selection.");remaining[u]=n;requested+=n;}
    int total=0;for(const auto& r:a["regiments"])if(number(r,"men")>0)++total;if(requested<1||requested>=total)return result(false,"Both resulting armies must remain nonempty.");json taken=json::array(),kept=json::array();for(const auto& r:a["regiments"]){const auto u=str(r,"unit");if(number(r,"men")>0&&remaining[u]>0){taken.push_back(r);--remaining[u];}else kept.push_back(r);}a["regiments"]=kept;update(a);const auto child=create(w,tag,str(a,"province"),"infantry",0);as[child]["regiments"]=taken;as[child]["status"]="stationed";as[child]["formation"]=str(a,"formation","line");as[child]["parent_id"]=key;update(as[child]);auto out=result(true,"Army split; wounds and morale preserved.");out["army_id"]=child;return out;
}

inline json military_stop_move(json& world,const std::string& owner, const std::string& id) {
        auto& armies = world.at("military").at("armies");
        auto at = armies.find(id);
        if (at == armies.end() || at->at("owner") != owner || at->at("status") != "moving")
            return systems::result(false,"Select an army moving along a route.");
        const auto movement = at->value("movement", json::object());
        const auto source = movement.value("source", std::string{});
        const int time = movement.value("arrival_day", 0) - movement.value("departure_day", 0);
        const int elapsed = std::max(0, world.at("day").get<int>() - movement.value("departure_day", 0));
        if (time <= 0 || elapsed * 2 >= time || !world.at("provinces").contains(source))
            return systems::result(false,"The current leg is already locked.");
        at->erase("movement");
        at->erase("reinforce_army");
        at->erase("reinforce_retry_day");
        (*at)["province"] = source;
        (*at)["status"] = world.at("provinces").at(source).at("controller") == owner ? "stationed" : "visiting";
        return systems::result(true,"Movement stopped at its source.");
    }

// Full-tag scheduling keeps J-prefixed clans distributed over the calendar.
inline int ai_review_day(const std::string& tag){std::uint32_t hash=2166136261u;for(unsigned char ch:tag){hash^=ch;hash*=16777619u;}return 1+static_cast<int>(hash%28);}
inline int japan_recruitment_day(const std::string& tag){return 1+(ai_review_day(tag)+13)%28;}

inline int military_ai_pay_day(const std::string& tag) {
    if(tag.empty())return 1;const char first=static_cast<char>(std::toupper(static_cast<unsigned char>(tag.front())));return first>='A'&&first<='Z'?first-'A'+1:1;
}

namespace military_detail {
// One breadth-first pass per ready formation, matching route()'s tie-breaking.
// Keep the real march time (roads, terrain and composition) for candidate ranking.
inline void japan_plan_fronts(json& w,const std::string& tag,const CapitalIndex& land_index,const MilitaryPlanningIndex& forces) {
    const auto& ps=w.at("provinces");
    const auto& own=forces.owned(tag);
    const auto& enemies=forces.enemies(tag);
    const bool rebels=war(w,tag,"Neutral");
    struct Candidate {std::string id,source;int days,size;};
    struct Front {int threat=0,committed=0,priority=0;bool defensive=false;std::vector<Candidate> ready;};
    std::map<std::string,Front> fronts;
    std::set<std::string> objectives;
    const auto& wars=object(w.at("military"),"wars");
    for(const auto& enemy:enemies) {
        const auto& conflict=object(wars,pair(tag,enemy));
        if(str(conflict,"objective_kind")!="battles")objectives.insert(str(conflict,"objective"));
    }
    // Many border segments have the same pair of rulers. Diplomacy stays
    // fixed during this clan's search. Never share results across clans.
    struct Relation { bool hostile, pass; };
    std::map<std::string,Relation> relations;
    auto relation=[&](const std::string& other) -> Relation {
        auto [it,added]=relations.try_emplace(other);
        if(added){
            const bool enemy=war(w,tag,other);
            it->second={enemy,enemy || other==tag || access(w,tag,other)};
        }
        return it->second;
    };
    const bool home_only=disloyal_subject(w,tag);
    auto can_enter=[&](const json& province) {
        if(home_only && str(province,"owner")!=tag)return false;
        if(!land(province))return false;
        const auto legal=str(province,"owner");
        if(neutral(legal))return true;
        const auto host=controller(province);
        return relation(legal).pass && (host==legal || relation(host).pass);
    };
    const auto holdings=land_index.controlled.find(tag);
    if(holdings!=land_index.controlled.end() && (!enemies.empty()||rebels)) {
        for(const auto& id:holdings->second)for(const auto& edge:travel_neighbors(ps.at(id)))if(edge.is_string()) {
            const auto& n=edge.get_ref<const std::string&>();
            const auto p=ps.find(n);
            if(p!=ps.end() && !neutral(str(*p,"owner")) && relation(controller(*p)).hostile && can_enter(*p))fronts.try_emplace(n);
        }
    }
    // Observe only our land, its immediate frontier and hostile approaches.
    // Never inspect the rest of an opponent's queued route.
    auto observe=[&](const std::string& enemy) {
        for(const auto& [id,a]:forces.owned(enemy))if(live(*a)) {
            const auto here=physical(*a);
            if(!ps.contains(here))continue;
            if(controller(ps.at(here))==tag || fronts.count(here))fronts[here].threat+=men(*a);
            if(str(*a,"status")!="moving")continue;
            const auto to=str(object(*a,"movement"),"target");
            if(to!=here && ps.contains(to) && controller(ps.at(to))==tag)fronts[to].threat+=men(*a);
        }
    };
    for(const auto& enemy:enemies)observe(enemy);
    if(rebels&&!enemies.count("Neutral"))observe("Neutral");
    const auto home=capital(w,tag);
    for(auto& [id,f]:fronts) {
        const auto& p=ps.at(id);
        const auto host=controller(p);
        f.defensive=host==tag;
        f.priority=f.defensive?(id==home?220:160):id==home?190:str(p,"owner")==tag?125:
            objectives.count(id)?95:id==capital(w,host)?65:30;
        if(!f.defensive&&id==jp_shogunate::kyoto&&jp_shogunate::japanese_capital(w,tag))f.priority+=55;
        if(!f.defensive&&id==capital(w,mandate_effects::holder(w))&&mandate_effects::access(w,tag))f.priority+=65;
    }

    for(const auto& [id,a]:own)if(live(*a)&&!a->contains("reinforce_army")) {
        const auto status=str(*a,"status");
        const auto source=physical(*a);
        const bool resting=status=="stationed"||status=="visiting";
        if(resting && !a->value("request_replacements",false) && japan_missing(*a))military_replenish(w,tag,id);
        if(fronts.empty())continue;
        if(!resting || fronts.count(source)) {
            auto goal=source;
            if(status=="moving") {
                const auto& mv=object(*a,"movement");
                const auto& path=array(mv,"route");
                goal=!path.empty() && path.back().is_string()?path.back().get<std::string>():str(mv,"target");
            }
            if(auto it=fronts.find(goal);it!=fronts.end() && status!="returning")it->second.committed+=men(*a);
            continue;
        }
        if(morale(*a)<.5 || !ps.contains(source))continue;
        const int size=men(*a);
        std::deque<std::pair<std::string,int>> queue{{source,0}};
        std::set<std::string> visited{source};
        std::vector<std::string> next;
        std::size_t found=0;
        while(!queue.empty() && found<fronts.size()) {
            const auto [cur,days]=queue.front();queue.pop_front();next.clear();
            for(const auto& edge:travel_neighbors(ps.at(cur)))if(edge.is_string())next.push_back(edge.get<std::string>());
            std::sort(next.begin(),next.end());
            for(const auto& n:next) {
                if(!visited.insert(n).second)continue;
                const auto next_province=ps.find(n);
                if(next_province==ps.end() || !can_enter(*next_province))continue;
                const auto front=fronts.find(n);
                const bool hostile=!neutral(str(*next_province,"owner")) && relation(controller(*next_province)).hostile;
                if(hostile && front==fronts.end())continue;
                const int arrival=days+travel_days(w,*a,cur,n);
                if(front!=fronts.end()) {front->second.ready.push_back({id,source,arrival,size});++found;}
                if(!hostile)queue.emplace_back(n,arrival);
            }
        }
    }
    std::vector<std::string> ranked;
    for(auto& [id,f]:fronts)if(!f.ready.empty()) {
        std::sort(f.ready.begin(),f.ready.end(),[](const Candidate& a,const Candidate& b){
            return a.days!=b.days?a.days<b.days:a.size!=b.size?a.size>b.size:a.id<b.id;
        });
        f.priority-=std::min(25,f.ready.front().days/2);
        ranked.push_back(id);
    }
    std::stable_sort(ranked.begin(),ranked.end(),[&](const auto& a,const auto& b){return fronts.at(a).priority>fronts.at(b).priority;});
    std::set<std::string> reserved;
    int orders=0;
    for(const auto& target:ranked) {
        if(orders>=3)break;
        const auto& p=ps.at(target);const auto& f=fronts.at(target);
        const int required=f.defensive?std::max(1,f.threat):
            std::max(fort(p)?1000:1,static_cast<int>(f.threat*1.25/std::max(.5,systems::effect(p,"battle")))+1);
        if(f.committed>=required)continue;
        int available=f.committed;
        std::vector<const Candidate*> group;
        for(const auto& a:f.ready)if(!reserved.count(a.id)) {
            if(f.committed+a.size>=required){group={&a};available=f.committed+a.size;break;}
            group.push_back(&a);available+=a.size;
            if(available>=required)break;
        }
        if(available<required)continue;
        // For a contested attack, gather small stacks on friendly land first.
        const bool rally=!f.defensive && !f.committed && group.size()>1;
        const auto& destination=rally?group.front()->source:target;
        for(const auto* a:group) {
            if(orders>=3)break;
            if(destination==a->source){reserved.insert(a->id);continue;}
            if(military_order_move(w,tag,a->id,destination).value("ok",false)){reserved.insert(a->id);++orders;}
        }
    }
}
} // namespace military_detail

inline void military_ai_step(json& w,const std::string& human,bool monthly=false) {
    using namespace military_detail;military_initialize(w);auto& m=w["military"];auto& as=m["armies"];const int today=day(w);
    if(number(m,"last_ai_day",-1)==today)return;m["last_ai_day"]=today;
    const CapitalScope capital_scope(w);const auto& province_index=capital_scope.view();
    const ContactScope contacts(w,province_index.owned);
    // Retreat at the same Dusk window as the player, before ordering offensives.
    for(const auto& battle:object(m,"battles").items())if(str(battle.value(),"status")=="active")for(const auto& keyv:array(battle.value(),"participants"))if(keyv.is_string()) {
        const auto key=keyv.get<std::string>();if(!as.contains(key))continue;auto& a=as[key];const auto tag=str(a,"owner");if(tag==human||neutral(tag)||!live(a)||str(a,"status")!="engaged")continue;
        if(men(a)<number(object(battle.value(),"initial_men"),key,men(a))*.25||morale(a)<.2)military_retreat(w,tag,key);
    }
    std::vector<std::string> owners;for(const auto& c:w["countries"].items())if(c.key()!=human&&!neutral(c.key()))owners.push_back(c.key());
    MilitaryPlanningIndex army_index(w);
    WarReview review;
    const bool japan=str(w,"id")=="japan_1400";
    for(const auto& tag:owners) {
        auto& country=w["countries"][tag];if(country.value("unconditional_surrender",false))continue;
        const int training_day=japan?japan_recruitment_day(tag):military_ai_pay_day(tag);
        const auto& date=object(w,"date");
        const bool economy_due=date.contains("day")?number(date,"day")==training_day:monthly;
        if(japan && economy_due) {
            // Only abandon a single ordinary order. Army-bound detachments and
            // multi-order queues may be deliberate and must retain their progress.
            const auto& queue=array(country,"recruitment_queue");
            if(queue.size()==1 && !queue.front().contains("reinforce_army")) {
                const auto& order=queue.front();
                const auto& site=object(w.at("provinces"),str(order,"province"));
                const auto* model=japan_units::find(str(order,"unit"));
                if(!recruitable(site,tag) || (model && needs_local_training(order) && !has_training_site(site,*model)))
                    military_cancel_recruitment(w,tag);
            }
        }
        if(economy_due&&country["recruitment_queue"].empty()&&national_men(w,tag)+200<=force_capacity(w,tag)) {
            int infantry=0,cavalry=0,artillery=0;
            for(const auto& [id,a]:army_index.owned(tag))if(live(*a))for(const auto& r:array(*a,"regiments"))if(number(r,"men")>0){
                const auto type=str(r,"unit");
                if(japan_units::battery(type))++artillery;
                else if(japan_units::mounted(type))++cavalry;
                else ++infantry;
            }
            const auto home=capital(w,tag);
            auto training_site=[&](const std::string& type)->std::string {
                if(!japan)return home;
                const auto* model=japan_units::find(type);
                const auto& ps=w.at("provinces");
                auto eligible=[&](const std::string& id){
                    return model && recruitable(ps.at(id),tag) && has_training_site(ps.at(id),*model);
                };
                if(!home.empty() && eligible(home))return home;
                const auto holdings=province_index.owned.find(tag);
                if(holdings!=province_index.owned.end())for(const auto& id:holdings->second)if(eligible(id))return id;
                return {};
            };
            const bool guns=infantry>=6 && artillery<infantry/6 && unit_available(w,tag,"artillery");
            const bool horses=!guns && infantry>=4 && cavalry<infantry/3;
            std::string preferred=guns?"artillery":horses?"cavalry":"infantry";
            if(japan){
                // Rotate affordable, researched models without consuming a battle RNG draw.
                const bool ranged=infantry%3==2;
                std::vector<const char*> choices;
                for(const auto& u:japan_units::all){
                    if(guns!=u.battery() || horses!=u.mounted())continue;
                    if(!guns && !horses && ranged!=(std::string_view(u.group)=="ranged"))continue;
                    if(!unit_available(w,tag,u.id))continue;
                    if(training_site(u.id).empty())continue;
                    const double cost=recruitment_price(w,country,tag,u.id,unit(u.id));
                    if(real(country,"treasury")>=cost+u.upkeep*6.)choices.push_back(u.id);
                }
                if(!choices.empty())preferred=choices[(today/30+training_day+infantry)%choices.size()];
            }
            if(!home.empty() && number(country,"manpower")>=regiment_size){
                std::vector<std::string> candidates{preferred,"infantry"};
                if(japan)candidates.push_back("militia");
                for(const auto& type:candidates){
                    const auto destination=training_site(type);
                    if(destination.empty())continue;
                    const auto rule=unit(type);
                    const double cost=japan?recruitment_price(w,country,tag,type,rule):rule.gold+(value_economy(w)?(type=="infantry"?2:type=="cavalry"?5:8):0);
                    if(real(country,"treasury")>=cost && military_queue_recruit(w,tag,destination,type).value("ok",false))break;
                }
            }
        }
        // Weekly review uses the same validated CB/coalition planner as players.
        const int phase=number(country,"index",military_ai_pay_day(tag));
        const auto& ai_rules=object(war_rules(w),"ai");const int review_days=std::max(1,number(ai_rules,"review_days",7));
        // Give every clan an embassy review before it starts a war. Do not
        // open a second front voluntarily or disrupt defensive calls.
        if(m.value("ai_war_enabled",true)&&today>=3&&(today+phase)%review_days==0&&real(country,"war_exhaustion")<75.
            && (!japan || (today>28 && today>=number(country,"jp_next_offensive") && army_index.enemies(tag).empty()))
            && !is_military_subject(str(object(subjects(w),tag),"kind"))) {
            std::set<std::string> rivals;int existing=0;
            for(const auto& relation:object(m,"relations").items())if(str(relation.value(),"status")=="war"){const auto& wars=object(m,"wars");const auto wi=wars.find(relation.key());if(wi!=wars.end()&&(str(*wi,"a")==tag||str(*wi,"b")==tag))++existing;}
            const auto own=province_index.owned.find(tag);
            const auto& provinces=w.at("provinces");
            if(own!=province_index.owned.end())for(const auto& id:own->second)
                for(const auto& nv:array(provinces.at(id),"neighbors"))if(nv.is_string()) {
                    auto neighbor=provinces.find(nv.get_ref<const std::string&>());
                    if(neighbor==provinces.end())continue;
                    const auto& other=province_owner(*neighbor);
                    if(other!=tag && !neutral(other) && !rivals.count(other) && land(*neighbor) &&
                       w.at("countries").contains(other) && !war(w,tag,other))rivals.insert(other);
                }
            const auto difficulty=str(w,"difficulty",str(w,"ai_difficulty","Normal"));const double threshold=(difficulty=="Easy"||difficulty=="easy")?1.35:(difficulty=="Hard"||difficulty=="hard")?.95:1.15;
            double best=real(ai_rules,"minimum_score",.35);json best_plan;
            if(mandate_effects::access(w,tag)&&mandate_effects::holder(w)!=tag)rivals.insert(mandate_effects::holder(w));
            for(const auto& rival:rivals) {const auto& rel=object(object(m,"relations"),pair(tag,rival));if(str(rel,"status")=="alliance"||number(rel,"non_aggression_until",-1)>=today)continue;
                if(military_war_blocker(w,province_index.active,tag,rival))continue;
                const int regard=japan?opinion(w,tag,rival):0;
                if(japan && !clan_war_candidate(w,tag,rival,regard)&&!mandate_effects::challenge(w,tag,rival))continue;
                const auto options=military_war_options(w,tag,rival,&review);
                if(options.empty())continue;
                const auto& cb=options.begin().key();
                json goal;double best_development=-1.;for(const auto& candidate:options[cb]["goals"]){double development=0.;if(candidate[1].is_string())for(const auto& d:object(object(object(w,"provinces"),candidate[1].get<std::string>()),"development").items())if(d.value().is_number())development+=d.value().get<double>();if(goal.is_null()||development>best_development||(development==best_development&&candidate.dump()>goal.dump())){goal=candidate;best_development=development;}}
                auto plan=military_war_estimate(w,tag,rival,cb,goal,json::array(),&options);
                if(!plan.value("valid",false))continue;
                json calls=json::array();
                for(const auto& call:plan["calls"].items())if(call.value()=="")calls.push_back(call.key());
                if(!calls.empty())plan=military_war_estimate(w,tag,rival,cb,goal,calls,&options);
                if(!plan.value("valid",false))continue;
                plan["selected_allies"]=calls;
                std::set<std::string> opponents,committed;
                for(const auto& p:plan["defenders"])opponents.insert(p.get<std::string>());
                for (const auto& ally : plan["attackers"])
                    for (const auto& enemy : army_index.enemies(ally.get_ref<const std::string&>()))
                        if (province_index.active.count(enemy) && !opponents.count(enemy)) committed.insert(enemy);
                double enemy=real(plan,"defense_strength");for(const auto& p:committed)enemy+=.75*strength(w,p);
                const double own=real(plan,"attack_strength");const int cost=number(plan,"cost");if(own<std::max(200.,enemy)*threshold||real(country,"stability",75.)-cost<10.)continue;
                const auto kyoto=jp_shogunate::kyoto;const bool wants_kyoto=jp_shogunate::japanese_capital(w,tag)&&str(object(object(w,"provinces"),kyoto),"owner")==rival;
                const double strategic=(wants_kyoto?real(ai_rules,"kyoto_desire",.8):0.)+(cb=="take_mandate"?real(ai_rules,"mandate_desire",1.):0.);
                for(const auto& call:plan["defensive_calls"].items())if(call.value()!="")enemy+=strength(w,call.key())*real(ai_rules,"uncalled_enemy_ally_risk",.35);
                if(own<std::max(200.,enemy)*threshold)continue;
                const double score=strategic+(own/std::max(200.,enemy)-1.)*real(ai_rules,"strength_weight",1.5)+(cb=="conquest"||cb=="reconquest"?real(ai_rules,"title_weight",.6):0.)+std::min(1.,best_development/30.)*real(ai_rules,"development_weight",.15)+real(country,"stability",75.)/100.*real(ai_rules,"stability_weight",.25)-real(country,"war_exhaustion")/100.*real(ai_rules,"exhaustion_weight",.4)-existing*real(ai_rules,"existing_war_weight",.45)-cost/100.;
                const double priority=score-std::clamp(regard*.012,-.55,.55);
                if(priority>=best&&(best_plan.is_null()||priority>best)){best=priority;best_plan=plan;}
            }
            const double daily_chance=(difficulty=="Easy"||difficulty=="easy")?.04:(difficulty=="Hard"||difficulty=="hard")?.16:.09;
            // A Japanese clan decides once per review, not once per day.
            // A raid without a claim is a much weaker reason to mobilise.
            const double chance=japan ? daily_chance*(str(best_plan,"cb")=="no_cb"?.25:1.)
                                      : 1.-std::pow(1.-daily_chance,review_days);
            if (!best_plan.is_null() && random_unit(w)<chance
                && military_declare_war(w,tag,str(best_plan,"target"),str(best_plan,"cb"),best_plan["goal"],best_plan["selected_allies"]).value("ok",false)){
                if(japan)country["jp_next_offensive"]=today+365;
                army_index.update_relations();
            }
        }
        if(today%3)continue;
        // Concentrate every local stationary formation, as the Python planner does.
        const auto& owned_armies = army_index.owned(tag);
        std::map<std::string,std::vector<std::string>> local;
        for (const auto& [id, army] : owned_armies)
            if (str(*army,"status")=="stationed" && !(japan && army->contains("reinforce_army"))) local[str(*army,"province")].push_back(id);
        // Merges and any orders below can change the observed regiment strength.
        army_index.invalidate(tag);
        for(const auto& group:local)if(group.second.size()>1)military_merge(w,tag,group.second);
        if(japan){japan_plan_fronts(w,tag,province_index,army_index);continue;}
        std::set<std::string> targets;const auto home=province_index.controlled.find(tag);if(home!=province_index.controlled.end())for(const auto& id:home->second)for(const auto& nv:travel_neighbors(w["provinces"][id]))if(nv.is_string()){const auto n=nv.get<std::string>();if(w["provinces"].contains(n)&&war(w,tag,controller(w["provinces"][n])))targets.insert(n);}
        int orders=0;std::set<std::string> assigned;
        for(const auto& target:targets) {
            int defenders=0,committed=0;for(const auto& a:as.items())if(live(a.value())){if(physical(a.value())==target&&war(w,tag,str(a.value(),"owner")))defenders+=men(a.value());if(str(a.value(),"owner")==tag&&a.value().contains("movement")&&str(a.value()["movement"],"target")==target)committed+=men(a.value());}
            const int required=std::max(fort(w["provinces"][target])?1000:1,static_cast<int>(defenders*1.25/std::max(.5,systems::effect(w["provinces"][target],"battle")))+1);if(committed>=required)continue;
            struct Candidate {std::size_t length;std::string key;int men;};std::vector<Candidate> candidates;int available=committed;
            for (const auto& [id, army] : owned_armies) {
                if (str(*army,"status") != "stationed" || !(morale(*army) >= .5) || assigned.count(id)) continue;
                const auto path = route(w,str(*army,"province"),target,tag);
                if (path.size() <= 1) continue;
                const int soldiers = men(*army);
                candidates.push_back({path.size(),id,soldiers});
                available += soldiers;
            }
            std::sort(candidates.begin(),candidates.end(),[](const Candidate& a,const Candidate& b){return a.length!=b.length?a.length<b.length:a.key<b.key;});if(candidates.empty())continue;
            std::vector<std::string> group;int strength=committed;for(const auto& candidate:candidates){group.push_back(candidate.key);strength+=candidate.men;if(strength>=required)break;}
            std::string rally;bool multiple=false;for(const auto& key:group){const auto p=str(as[key],"province");if(rally.empty())rally=p;else if(rally!=p)multiple=true;}
            if(available<required||(!committed&&multiple)) {
                if(available<required){rally="";for(const auto& nv:travel_neighbors(w["provinces"][target]))if(nv.is_string()){const auto n=nv.get<std::string>();if(w["provinces"].contains(n)&&controller(w["provinces"][n])==tag&&(rally.empty()||n<rally))rally=n;}}
                if(rally.empty())continue;for(const auto& candidate:candidates)if(orders<3&&str(as[candidate.key],"province")!=rally&&!route(w,str(as[candidate.key],"province"),rally,tag,true).empty()){if(military_order_move(w,tag,candidate.key,rally).value("ok",false)){assigned.insert(candidate.key);++orders;}}continue;
            }
            if(strength<required||orders+static_cast<int>(group.size())>3)continue;
            for(const auto& key:group)if(military_order_move(w,tag,key,target).value("ok",false)){assigned.insert(key);++orders;}
        }
    }
}

inline void military_deliver_reinforcements(json& w,json& army) {
    using namespace military_detail;
    const auto status=str(army,"status");
    if((status!="stationed"&&status!="visiting")||day(w)<number(army,"reinforce_retry_day"))return;
    auto& armies=w["military"]["armies"];
    const auto tag=str(army,"owner");
    auto key=str(army,"reinforce_army");
    auto target=armies.find(key);
    std::set<std::string> seen;
    while(target!=armies.end()&&str(*target,"owner")==tag&&str(*target,"status")=="merged"&&seen.insert(key).second){
        key=str(*target,"merged_into");
        target=armies.find(key);
    }
    if(target==armies.end()||str(*target,"owner")!=tag||!live(*target)||&*target==&army){
        army.erase("reinforce_army");
        army.erase("reinforce_retry_day");
        return;
    }
    army["reinforce_army"]=key;
    const auto from=str(army,"province");
    const auto destination=reinforcement_destination(*target);
    const auto target_status=str(*target,"status");
    if(from==destination&&(target_status=="stationed"||target_status=="visiting")&&reinforcement_transit(w,from,tag)){
        for(const auto& regiment:army["regiments"])target->at("regiments").push_back(regiment);
        army["regiments"]=json::array();
        update(army);
        update(*target);
        event(w,"Reinforcements joined "+str(*target,"name",key)+".");
        return;
    }
    if(from!=destination&&reinforcement_transit(w,destination,tag)){
        const auto path=route(w,from,destination,tag,true);
        if(path.size()>1){
            // Recheck the receiving army and border access at the end of each leg.
            dispatch(w,army,from,path[1]);
            return;
        }
    }
    army["reinforce_retry_day"]=day(w)+5;
}

inline void military_tick(json& w,int current_day,bool monthly=false,
                          std::optional<military_detail::CapitalScope>* post_combat=nullptr) {
    using namespace military_detail;military_initialize(w);auto& m=w["military"];if(current_day<=number(m,"last_day",-1))return;m["current_day"]=current_day;m["last_day"]=current_day;auto& as=m["armies"];
    const bool japan=str(w,"id")=="japan_1400";
    SupplyAtlas training_lines;
    // Recruitment and AI need the same land census. Count manpower at the
    // start of the day and reuse the census unless a siege transfers control.
    CapitalIndex::LimitsByOwner daily_limits;
    for(const auto& item:w["countries"].items()){
        auto& limits=daily_limits[item.key()];
        limits.rate=manpower::conscription_rate(item.value());
        limits.force=600+(japan ? number(item.value(),"jp_event_army_limit") : 0);
    }
    if(japan) {
        const auto shogun=jp_shogunate::holder(w);
        if(!shogun.empty())daily_limits[shogun].force+=jp_shogunate::force_bonus;
    }
    std::optional<CapitalScope> local;
    auto& census=post_combat?*post_combat:local;
    CapitalIndex::Occupation occupation;
    for(const auto& wi:m["wars"])if(wi.value("active",false)){occupation.at_war=true;break;}
    census.emplace(w,&occupation,&daily_limits);
    // Province recruitment remains serial. Orders bound to an army can train
    // concurrently at distinct sites while sharing the national queue and resources.
    const bool uses_value_economy = value_economy(w);
    auto personnel = uses_value_economy ? men_by_owner(w) : std::map<std::string,int>{};
    for(auto& item:w["countries"].items()) {
        const auto& tag=item.key();auto& c=item.value();const auto& cap=daily_limits.at(tag);
        const int force=japan?std::max(0,cap.force):cap.force;
        c["manpower_capacity"]=cap.reserve;c["manpower_daily"]=number(c,"mobilization_pending")>0?real(c,"mobilization_daily"):real(c,"growth_manpower_last_month")/30.;
        c["army_capacity"]=force;manpower::recover(c,cap.reserve);
        auto& q=c["recruitment_queue"];json valid=json::array();
        for(const auto& order:q) {
            const auto p=str(order,"province"),type=str(order,"unit");
            // Grandfather artillery ordered on pre-tree saves. All new orders pass the gate on enqueue.
            if(w["provinces"].contains(p)&&str(w["provinces"][p],"owner")==tag&&
               (type=="artillery"||unit_available(w,tag,type))&&number(order,"remaining")>0)valid.push_back(order);
        }
        q=std::move(valid);
        bool regular_turn=false;
        std::set<std::string> training_sites;
        for(auto order=q.begin();order!=q.end();){
            const auto target=str(*order,"reinforce_army");
            if(target.empty()){
                if(regular_turn){++order;continue;}
                regular_turn=true;
            }
            const auto site=str(*order,"province"),type=str(*order,"unit");
            if(!training_sites.insert(site).second||controller(w["provinces"][site])!=tag
                ||current_day<=number(*order,"queued_day")||current_day<=number(*order,"last_training_day",-1)){
                ++order;
                continue;
            }
            if(japan && needs_local_training(*order) &&
               !has_training_site(w["provinces"][site],*japan_units::find(type))){++order;continue;}
            const auto rule=unit(type);
            const double gold=recruitment_price(w,c,tag,type,rule);
            const int men=uses_value_economy?personnel[tag]:0;
            if(*recruitment_supply_blocker(w,c,rule,gold,men,force)){++order;continue;}
            (*order)["last_training_day"]=current_day;
            int progress=1;
            if(japan && !target.empty()){
                const double amount=training_lines.line(w,tag,site).ratio+real(*order,"supply_fraction");
                progress=static_cast<int>(amount);
                (*order)["supply_fraction"]=amount-progress;
            }
            (*order)["training_days"]=number(*order,"training_days")+progress;
            if(number(*order,"training_days")<rule.training){++order;continue;}
            c["treasury"]=state_finance::money(real(c,"treasury")-gold);
            c["manpower"]=number(c,"manpower")-regiment_size;
            manpower::record_spending(c,current_day,regiment_size);
            if(uses_value_economy)personnel[tag]+=regiment_size;
            else{
                c["resources"]["food"]=number(c["resources"],"food")-rule.food;
                c["resources"]["iron"]=number(c["resources"],"iron")-rule.iron;
            }
            const auto recruit=create(w,tag,site,type);
            auto& detachment=as[recruit];
            if(!target.empty())detachment["reinforce_army"]=target;
            else{
                for(auto& [key,host]:as.items()){
                    if(key==recruit||str(host,"owner")!=tag||str(host,"province")!=site||str(host,"status")!="stationed"||host.contains("reinforce_army"))continue;
                    for(const auto& regiment:detachment["regiments"])host["regiments"].push_back(regiment);
                    detachment["regiments"]=json::array();
                    update(detachment);
                    update(host);
                    break;
                }
            }
            event(w,tag+" completed "+type+" recruitment at "+str(w["provinces"][site],"name",site));
            (*order)["training_days"]=0;
            (*order)["remaining"]=number(*order,"remaining")-1;
            if(number(*order,"remaining")<=0)order=q.erase(order);
            else ++order;
        }
    }
    // Complete ordinary movement legs before resolving contact and occupation.
    std::set<std::string> arrived;
    std::set<std::string> home_only;
    { const MilitaryPlanningIndex loyalty_index(w);
      for(const auto& subject:object(object(w,"nation"),"subjects").items())
          if(disloyal_subject(w,subject.key()))home_only.insert(subject.key()); }
    for(auto& entry:as.items()) {
        auto& a=entry.value();if(!live(a))continue;
        const auto tag=str(a,"owner");
        if(home_only.count(tag)&&str(a,"status")!="returning"){
            const auto source=physical(a);
            if(str(object(w["provinces"],source),"owner")!=tag){
                const auto home=capital(w,tag);if(!home.empty())dispatch(w,a,source,home,json::array(),true);
            }else if(a.contains("movement")&&str(object(w["provinces"],str(a["movement"],"target")),"owner")!=tag)
                land_army(w,a,source);
        }
        if(!a.contains("movement"))continue;const auto status=str(a,"status");if(status=="engaged"||status=="sieging")continue;
        if(current_day<number(a["movement"],"arrival_day"))continue;const json mv=a["movement"];const auto target=str(mv,"target"),source=str(mv,"source");
        if(!allowed(w,target,tag)){if(allowed(w,source,tag)&&source!=target)dispatch(w,a,target,source,json::array(),true);else a["status"]="blocked";continue;}
        arrived.insert(entry.key());if(status=="returning"){land_army(w,a,target);if(a.contains("routed_from")){if(!mv.value("voluntary",false))for(auto& r:a["regiments"])if(number(r,"men")>0)r["morale"]=std::max(real(r,"morale"),real(object(w,"battle_rules"),"rally_morale",.25));a.erase("routed_from");}continue;}a["status"]="engaged";a["province"]=target;
    }
    std::map<std::string,std::vector<std::string>> groups;
    for(const auto& entry:as.items())if(live(entry.value())&&men(entry.value())>0&&!routed(entry.value()))groups[physical(entry.value())].push_back(entry.key());
    bool captured=false;
    for(const auto& group:groups) {
        const auto& province=group.first;const auto& keys=group.second;if(!w["provinces"].contains(province))continue;
        const bool combat=opposed(w,keys);
        const bool resolving=japan && (combat || str(object(m["battles"],province),"status")=="active");
        if(combat) {
            for(const auto& key:keys)if(str(as[key],"status")=="moving")land_army(w,as[key],province);
            fight(w,province,keys,&arrived);for(const auto& key:keys)if(live(as[key])&&men(as[key])>0&&str(as[key],"status")!="returning")as[key]["status"]="engaged";
        }
        else if(m["battles"].contains(province))m["battles"][province]["status"]="resolved";
        if(resolving)japan_remember_battle(w,object(m["battles"],province),keys);
        const auto& district=w.at("provinces").at(province);
        const auto before=controller(district);
        occupations(w,province,keys);
        if(controller(district)!=before)captured=true;
        if(!opposed(w,keys))for(const auto& key:keys)if(live(as[key])&&str(as[key],"status")=="engaged") {
            const auto tag=str(as[key],"owner");if(neutral(str(w["provinces"][province],"owner"))||!war(w,tag,controller(w["provinces"][province]))) {if(as[key].contains("movement"))arrive_or_continue(w,as[key]);else land_army(w,as[key],province);}
        }
    }
    if(captured){
        // Only control can change during combat. Rebuild once after the last
        // capture so provisions, frontiers and scores see the new borders.
        const bool at_war=occupation.at_war;
        occupation={};
        occupation.at_war=at_war;
        census.emplace(w,&occupation);
    }
    // Rest, food and field attrition. Homeland immunity from the source remains.
    SupplyAtlas supply;
    for(auto& [key,army]:as.items()){
        if(!live(army))continue;
        if((str(army,"status")=="stationed"||str(army,"status")=="visiting")&&!arrived.count(key)){
            if(japan)japan_rest(w,army,supply);
            else for(auto& regiment:army["regiments"])
                if(number(regiment,"men")>0)regiment["morale"]=std::min(1.,real(regiment,"morale",1.)+.02);
        }
        if(army.contains("reinforce_army"))military_deliver_reinforcements(w,army);
    }
    attrition(w);
    auto& ownership_counts=occupation.counts;
    auto& province_weights=occupation.weights;
    auto& occupation_weights=occupation.by_pair;
    std::set<std::string> fighting;
    for(auto& entry:m["wars"].items())if(entry.value().value("active",false)) {
        auto& wi=entry.value();const auto a=str(wi,"a"),b=str(wi,"b");fighting.insert(a);fighting.insert(b);const double weight_a=province_weights[a],weight_b=province_weights[b],occupied_a=occupation_weights[{a,b}],occupied_b=occupation_weights[{b,a}];
        const double occupation=30.*occupied_b/std::max(1.,weight_b)-30.*occupied_a/std::max(1.,weight_a);const auto ca=capital(w,a),cb=capital(w,b);const double capitals=10.*(!cb.empty()&&controller(w["provinces"][cb])==a)-10.*(!ca.empty()&&controller(w["provinces"][ca])==b);
        if(monthly){const auto declaration_goal=array(object(object(m,"declarations"),str(wi,"declaration_id")),"goal");const auto objective=declaration_goal.size()>1&&declaration_goal[1].is_string()?declaration_goal[1].get<std::string>():str(wi,"objective"),leader=str(wi,"attacker");const double sign=leader==a?1.:-1.;const auto declaration=object(object(m,"declarations"),str(wi,"declaration_id"));std::set<std::string> first{leader},second{leader==a?b:a};for(const auto& p:array(declaration,"attackers"))if(p.is_string())first.insert(p.get<std::string>());for(const auto& p:array(declaration,"defenders"))if(p.is_string())second.insert(p.get<std::string>());
            double battles=real(wi,"battle_score")*sign;if(!declaration.empty()){battles=0.;for(const auto& other:m["wars"].items())if(other.value().value("active",false)&&str(other.value(),"declaration_id")==str(wi,"declaration_id"))battles+=real(other.value(),"battle_score")*(str(other.value(),"attacker")==str(other.value(),"a")?1.:-1.);}
            const bool battle_goal=str(wi,"objective_kind")=="battles";const auto host=w["provinces"].contains(objective)?controller(w["provinces"][objective]):std::string{};const double gain=real(object(war_rules(w),"objective_scoring"),"monthly_gain",2.),limit=real(object(war_rules(w),"objective_scoring"),"cap",25.);double current=real(wi,"objective_score")*sign;
            if((battle_goal&&battles>0.)||(!objective.empty()&&first.count(host)))current=std::min(limit,current+gain);else if(((battle_goal&&battles<0.)||(!objective.empty()&&second.count(host)))&&current_day-number(wi,"start_day")>=30)current=std::max(-limit,current-gain);wi["objective_score"]=sign*current;}
        wi["occupation_score"]=occupation;wi["capital_score"]=capitals;wi["score"]=std::clamp(real(wi,"battle_score")+real(wi,"siege_score")+real(wi,"objective_score")+occupation+capitals,-100.,100.);
    }
    const auto upkeep_totals=upkeep_by_owner(w);
    for(auto& c:w["countries"].items()) {const int total=ownership_counts[c.key()].first,occupied=ownership_counts[c.key()].second;
        const int losses=number(c.value(),"military_losses")+number(c.value(),"attrition_losses"),prior=number(c.value(),"_exhaustion_losses");const double rate=fighting.count(c.key())?.05+.15*occupied/std::max(1,total):-.2;c.value()["war_exhaustion"]=std::clamp(real(c.value(),"war_exhaustion")+rate+std::max(0,losses-prior)*.002,0.,100.);c.value()["_exhaustion_losses"]=losses;const auto upkeep=upkeep_totals.find(c.key());c.value()["monthly_army_upkeep"]=std::ceil((upkeep==upkeep_totals.end()?0.:upkeep->second)-1e-9);}
    if(m.value("ai_enabled",false))military_ai_step(w,str(w,"player_country",str(w,"player_tag")),monthly);
}

inline json military_summary(const json& w,const std::string& tag,const ProvinceIds* holdings=nullptr) {
    using namespace military_detail;
    const auto& country=object(object(w,"countries"),tag);
    // The view can follow a peace deal, a law or a building change. Read
    // current holdings once, tallying training sites while each is in hand.
    const bool japan=str(w,"id")=="japan_1400";
    const double rate=manpower::conscription_rate(country);
    int reserve_capacity=0,force=base_force_capacity(w,tag,japan);
    std::array<int,japan_units::all.size()> training_counts{};
    ProvinceIds dutch_sites;
    const auto& ps=object(w,"provinces");
    auto tally=[&](const std::string& id,const json& p){
        if(controller(p)!=tag)return;
        force+=military_buildings(p,japan);
        if(!land(p))return;
        if(state_finance::text_view(p,"resource")!="none")
            reserve_capacity+=manpower::population_capacity_at_rate(p,rate);
        if(!japan)return;
        const auto& buildings=object(p,"buildings");
        for(std::size_t i=0;i<japan_units::all.size();++i){
            const auto& u=japan_units::all[i];
            if(!has_training_site(p,u,buildings))continue;
            ++training_counts[i];
            if(u.dutch())dutch_sites.push_back(id);
        }
    };
    if(holdings){
        for(const auto& id:*holdings)tally(id,ps.at(id));
    }else for(const auto& [id,p]:ps.items())if(province_owner(p)==tag)tally(id,p);
    const int recovery=reserve_capacity/730;
    json out={{"manpower_capacity",reserve_capacity},{"manpower_daily",number(country,"mobilization_pending")>0?real(country,"mobilization_daily"):real(country,"growth_manpower_last_month")/30.},
        {"manpower_recovery",recovery},{"manpower",number(country,"manpower")},{"manpower_spent_today",manpower::spent_today(country,day(w))},
        {"army_capacity",std::max(0,force)},{"men",national_men(w,tag)},{"monthly_upkeep",military_monthly_upkeep(w,tag)},
        {"armies",json::array()},{"wars",json::array()},{"recruitment_queue",array(country,"recruitment_queue")}};
    if(japan){
        out["matchlocks_unlocked"]=unit_available(w,tag,"matchlock");
        const auto& phases=object(object(w,"battle_rules"),"japan_phases");
        auto& roster=out["unit_roster"]=json::array();
        for(std::size_t i=0;i<japan_units::all.size();++i){
            const auto& u=japan_units::all[i];
            const auto r=unit(u.id);
            out["recruitment_prices"][u.id]={{"gold",recruitment_price(w,country,tag,u.id,r)},{"days",r.training}};
            auto needed=json::array();
            if(*u.primary)needed.push_back(u.primary);
            if(*u.secondary)needed.push_back(u.secondary);
            auto buildings=json::array();
            if(*u.site)buildings.push_back(u.site);
            if(*u.second_site)buildings.push_back(u.second_site);
            const int sites=training_counts[i];
            const auto missing=requirements(u,&country);
            roster.push_back({{"id",u.id},{"name",frontier::unit_name(country,u.id,u.name)},{"code",u.code},{"group",u.group},
                {"gold",u.gold},{"days",u.days},{"travel",u.travel},{"upkeep",u.upkeep},{"daily",u.daily},
                {"fire",real(object(phases,"Fire"),u.id,u.fire)},{"shock",real(object(phases,"Shock"),u.id,u.shock)},
                {"foreign",u.foreign},{"buildings",std::move(buildings)},{"sites",sites},{"requires",std::move(needed)},{"requirement",requirements(u)},
                {"available",missing.empty()},{"reason",missing.empty()?"":"Research "+missing+" first."}});
            if(u.dutch()){
                // The inspector knows local building levels, but the live
                // charter and occupied slots are authoritative here.
                auto& row=roster.back();
                row["site_requirement"]="Established Dutch settlement";
                row["wait_months"]=dutch::wait_months;
                auto& ids=row["site_ids"]=json::array();
                int free=0;
                for(const auto& id:dutch_sites){
                    ids.push_back(id);
                    const auto& orders=out["recruitment_queue"];
                    if(std::none_of(orders.begin(),orders.end(),[&](const json& order){return str(order,"province")==id;}))++free;
                }
                row["free_sites"]=free;
            }
        }
    }
    const int manpower_used=number(out,"men"),capacity=number(out,"army_capacity");
    int queued=0;
    json training=json::object();
    SupplyAtlas training_lines;
    for(const auto& order:out["recruitment_queue"]){
        queued+=number(order,"remaining");
        if(!order.contains("reinforce_army") && str(w,"id")!="japan_1400")continue;
        const auto site=str(order,"province"),type=str(order,"unit");
        if(training.contains(site))continue;
        const auto rule=unit(type);
        const double price=recruitment_price(w,country,tag,type,rule);
        std::string reason=recruitment_supply_blocker(w,country,rule,price,manpower_used,capacity);
        const auto& province=object(object(w,"provinces"),site);
        if(province.empty()||str(province,"owner")!=tag)reason="The recruitment province was lost.";
        else if(controller(province)!=tag)reason="Training suspended while the province is occupied.";
        else if(needs_local_training(order) && valid_unit(type)){
            const auto msg=site_message(province,*japan_units::find(type));
            if(!msg.empty())reason=msg;
        }
        training[site]={{"days",rule.training},{"gold",price},{"reason",reason}};
        if(str(w,"id")=="japan_1400" && order.contains("reinforce_army")){
            const auto line=training_lines.line(w,tag,site);
            training[site]["supply"]=line.ratio;
            if(reason.empty() && line.ratio==0.)training[site]["reason"]="No supply from the capital. Restore access or cancel the order.";
        }
    }
    out["recruitment_training"]=std::move(training);
    out["manpower_queued"]=queued*regiment_size;
    out["recruitment_queue_slots"]=std::max(0,recruitment_limit-queued);
    out["recruitment_army_slots"]=value_economy(w)?std::max(0,(capacity-manpower_used)/regiment_size-queued):recruitment_limit;
    for(const auto& a:object(object(w,"military"),"armies").items())if(str(a.value(),"owner")==tag&&live(a.value()))out["armies"].push_back(a.value());
    for(const auto& wi:object(object(w,"military"),"wars").items())if(wi.value().value("active",false)&&(str(wi.value(),"a")==tag||str(wi.value(),"b")==tag)) {json view=wi.value();view["score_for_country"]=real(wi.value(),"score")*(str(wi.value(),"a")==tag?1.:-1.);out["wars"].push_back(view);}
    return out;
}
} // namespace wc
