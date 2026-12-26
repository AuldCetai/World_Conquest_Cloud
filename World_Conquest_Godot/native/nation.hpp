#pragma once
// Native v235 domestic systems. See core/nation_systems.py and culture_policy.py.
// Countries keep estate/culture policy; dated titles stay on provinces. Projects,
// subjects, receipts and rebellion records are persisted under world.nation.
// nation_daily replaces society.hpp daily_unrest (do not run both).
#include "economy.hpp"
#include "society.hpp"
#include "people.hpp"
#include "sim_jobs.hpp"
#include <algorithm>
#include <array>
#include <cmath>
#include <map>
#include <set>
#include <stdexcept>
#include <string>
#include <vector>

namespace wc {
namespace nation_detail {
using economy_detail::object;using economy_detail::num;using economy_detail::integer;
using economy_detail::str;using economy_detail::flag;using economy_detail::owner;
using economy_detail::controlled;using economy_detail::habitable;
inline constexpr std::array<const char*,6> levels={"Hostile","Discriminated","Neutral","Accepted","Integrated","Primary"};
inline constexpr std::array<double,6> unrest={20.,10.,0.,-3.,-6.,-10.};
inline json result(bool ok,const std::string& message) {return {{"ok",ok},{"message",message}};}
inline bool neutral_tag(const std::string& tag) {return tag.empty()||tag=="Neutral"||tag=="neutral"||tag=="NEU"||tag=="---";}
inline bool known(const json& w,const std::string& tag) {return object(w,"countries").contains(tag)&&!neutral_tag(tag);}
inline bool title(const json& province,const std::string& role,const std::string& tag,int day) {
    const auto& titles=object(province,role);auto it=titles.find(tag);if(it==titles.end()) return false;
    if(!it->is_object()) return !it->is_boolean()||it->get<bool>();
    const auto expiry=it->find("expires_day");
    return integer(*it,"since_day",1)<=day&&(expiry==it->end()||expiry->is_null()||num(*expiry)>day);
}
inline int culture_index(const json& country,const std::string& culture) {
    if(str(country,"primary_culture","")==culture) return 5;
    auto state=str(object(country,"culture_acceptance"),culture,"Neutral");
    auto it=std::find_if(levels.begin(),levels.end(),[&](const char* s){return state==s;});
    return it==levels.end()?2:static_cast<int>(it-levels.begin());
}
inline bool active(const json& country,const std::string& kind) {
    return flag(country,"nomadic")?kind=="clansmen":kind!="clansmen";
}
inline bool active_foreign(const json& country,const json& estate) {
    const auto index=culture_index(country,str(estate,"culture",""));
    return !flag(country,"nomadic")&&(index==3||index==4);
}
inline double loyalty(const json& estate,const std::string& kind,const json& rules) {
    (void)kind;(void)rules;return std::clamp(num(estate,"loyalty",50.),0.,100.);
}
inline double loyalty_equilibrium(const json& estate,const std::string& kind,const json& rules) {
    double value=num(estate,"loyalty_equilibrium_base",50.);
    if(estate.contains("privileges"))for(const auto& privilege:estate["privileges"])value+=num(object(object(object(rules,"estate_privileges"),kind),str(privilege)),"loyalty");
    return std::clamp(value,0.,100.);
}
inline double disloyalty(const json& country,const json& rules) {
    double value=0.;
    for(auto it=object(country,"estates").begin();it!=object(country,"estates").end();++it)
        if(it.key()!="crown"&&active(country,it.key())) value+=std::max(0.,40.-loyalty(it.value(),it.key(),rules))*num(it.value(),"power")/100.;
    for(const auto& e:object(country,"foreign_estates")) if(active_foreign(country,e))
        value+=std::max(0.,40.-loyalty(e,str(e,"type",""),rules))*num(e,"power")/100.;
    return value;
}
template<class Modifier>
inline double weighted_cultural_unrest(const json& parts, Modifier modifier) {
    double total = 0., value = 0.;
    for (const auto& culture : parts.items()) {
        const double amount = std::max(0.,num(culture.value()));
        total += amount;
        value += amount * modifier(culture.key());
    }
    return total ? value / total : 0.;
}
inline double cultural_unrest(const json& country,const json& parts) {
    double total=0.;for(const auto& part:parts)total+=std::max(0.,num(part));
    const double primary=total>0?num(parts,str(country,"primary_culture",""))/total:1.;
    if(primary>=.5)return 0.;
    return std::max(0.,1.-2.*primary)*weighted_cultural_unrest(parts,[&](const std::string& culture) {
        return unrest[culture_index(country,culture)];
    });
}
inline double development(const json& p) {double n=0.;for(const auto& v:object(p,"development")) n+=std::max(0.,num(v));return n;}
inline std::string title_case(std::string s) {if(!s.empty()&&s[0]>='a'&&s[0]<='z')s[0]=static_cast<char>(s[0]-'a'+'A');return s;}
inline double round3(double value) {
    if(value==0.||!std::isfinite(value)||std::fabs(value)>9.e12)return value;
    int exponent=0;double fraction=std::frexp(std::fabs(value),&exponent);
    auto product=static_cast<std::uint64_t>(std::ldexp(fraction,53))*1000ULL;std::uint64_t rounded=0;
    int shift=53-exponent;
    if(shift>=64)rounded=0;
    else if(shift>0){rounded=product>>shift;auto remainder=product-(rounded<<shift),half=std::uint64_t{1}<<(shift-1);if(remainder>half||(remainder==half&&(rounded&1ULL)))++rounded;}
    else rounded=product<<(-shift);
    double result=static_cast<double>(rounded)/1000.;return std::signbit(value)?-result:result;
}
inline double garrisons(const json& world,const std::string& id,const std::string& tag) {
    double count=0.;const auto& m=object(world,"military");
    for(const auto& a:object(m,"armies")) {
        if(owner(a)!=tag||str(a,"province","")!=id||str(a,"status","")=="disbanded") continue;
        auto r=a.find("regiments");if(r!=a.end()&&r->is_array()) for(const auto& reg:*r) if(num(reg,"men")>0) ++count;
    }
    return count; // Original armies[] counts field regiments stationed here.
}
using GarrisonIndex = std::map<std::string,std::map<std::string,double>>;
inline GarrisonIndex garrison_index(const json& world) {
    GarrisonIndex result;
    for(const auto& a:object(object(world,"military"),"armies")) {
        if(str(a,"status","")=="disbanded")continue;
        auto regiments=a.find("regiments");if(regiments==a.end()||!regiments->is_array())continue;
        double count=0.;for(const auto& reg:*regiments)if(num(reg,"men")>0)++count;
        if(count)result[str(a,"province","")][owner(a)]+=count;
    }
    return result;
}
inline double indexed_garrisons(const GarrisonIndex& index,const std::string& id,const std::string& tag) {
    auto province=index.find(id);if(province==index.end())return 0.;
    auto country=province->second.find(tag);return country==province->second.end()?0.:country->second;
}
} // namespace nation_detail

// Neutral land has no unrest calculation or rebellion lifecycle. Only its linked
// obsolete rebel army is removed; neutral combatants on owned land are preserved.
inline void nation_clear_neutral_province(json& world,const std::string& id,json& p) {
    p.erase("ai_unrest");
    p["unrest"]=0.;auto& n=world["nation"];n["rebel_progress"].erase(id);
    if(n["rebellions"].contains(id)) {
        const auto army=nation_detail::str(n["rebellions"][id],"army_id","");
        if(world.contains("military")&&world["military"].contains("armies")&&world["military"]["armies"].contains(army)) {
            auto& a=world["military"]["armies"][army];a["status"]="disbanded";a["men"]=0;a["regiments"]=json::array();a.erase("movement");
        }
        n["rebellions"].erase(id);
    }
}
inline void nation_normalize_unrest(json& world) {
    int corrected=0;
    for(auto& p:world["provinces"].items()){
        auto& value=p.value();if(value.contains("unrest")&&(!value["unrest"].is_number()||!std::isfinite(value["unrest"].get<double>())))throw std::invalid_argument("Invalid province unrest.");
        if(nation_detail::num(value,"unrest")<0)++corrected;
        value["unrest"]=std::clamp(nation_detail::num(value,"unrest"),0.,100.);
        if(nation_detail::owner(value)=="Neutral")nation_clear_neutral_province(world,p.key(),value);
    }
    if(corrected)world["log"].push_back("Loaded negative unrest normalized to zero in "+std::to_string(corrected)+" provinces.");
}

inline void nation_initialize(json& world,const json& rules) {
    using namespace nation_detail;
    if(!world.contains("nation")||!world["nation"].is_object()) world["nation"]=json::object();
    auto& state=world["nation"];
    for(const auto& k:{"subjects","projects","rebellions","rebel_progress","receipts","leaders","assignments"})
        if(!state.contains(k)||!state[k].is_object()) state[k]=json::object();
    if(!state.contains("last_day"))state["last_day"]=0;
    if(!state.contains("next_leader"))state["next_leader"]=1;
    state["schema"]=1;
    for(const auto& leader:state["leaders"])if(leader.contains("available_after_day")&&
        (!leader["available_after_day"].is_number_integer()||num(leader,"available_after_day")<0||num(leader,"available_after_day")>1000000))
        throw std::invalid_argument("Invalid saved commander availability.");
    if(str(world,"id","")=="japan_1400")for(const auto& g:state["leaders"].items())
        if(!g.value().contains("jp_command"))military_detail::japan_command::init(world,g.key());
    for(auto& c:world["countries"]) {
        if(!c.contains("estates"))c["estates"]=object(rules,"estates");
        if(!c.contains("foreign_estates"))c["foreign_estates"]=json::object();
        if(!c.contains("culture_acceptance"))c["culture_acceptance"]=json::object();
        if(!c.contains("tradition"))c["tradition"]=0.;
    }
    // Packed campaign rows already passed initialization. A first claim
    // creates its dictionary on demand when the project actually finishes.
    for(auto& p:world["provinces"]) if(!province_ram::packed(p))
        for(const auto& k:{"cores","claims"}) if(!p.contains(k))p[k]=json::object();
}

inline json nation_culture_shares(const json& world,const std::string& tag,const std::string& group="cultures",const ProvinceIds* owned=nullptr) {
    return national_group_totals(world,tag,group,owned);
}

inline std::string nation_culture_status(const json& world,const std::string& tag,const std::string& culture) {
    return nation_detail::levels[nation_detail::culture_index(economy_detail::object(economy_detail::object(world,"countries"),tag),culture)];
}
// Preserve displaced basic estates and legacy excess without deleting privileges.
inline void nation_limit_foreign_estates(json& c){
    if(!c.contains("dormant_foreign_estates"))c["dormant_foreign_estates"]=json::object();
    while(c["foreign_estates"].size()>4){auto it=std::prev(c["foreign_estates"].end());c["dormant_foreign_estates"][it.key()]=it.value();c["foreign_estates"].erase(it);}
}
inline void nation_promote_estates(json& c,const std::string& culture,const std::string& previous){
    using namespace nation_detail;std::vector<std::string> promoted;
    for(const auto& e:object(c,"foreign_estates").items())if(str(e.value(),"culture","")==culture)promoted.push_back(e.key());
    for(const auto& key:promoted){auto incoming=c["foreign_estates"][key];const auto kind=str(incoming,"type","");if(!object(c,"estates").contains(kind)||kind=="crown"||kind=="clansmen")continue;
        auto displaced=c["estates"][kind];displaced["culture"]=previous;displaced["type"]=kind;
        c["foreign_estates"].erase(key);c["foreign_estates"][previous+" "+title_case(kind)]=displaced;
        incoming.erase("culture");incoming.erase("type");c["estates"][kind]=incoming;
    }nation_limit_foreign_estates(c);systems::estate_weights(c);
}
inline json nation_change_acceptance_ready(json& world,const json& rules,const std::string& tag,const std::string& culture,int direction,int day,const json* shares=nullptr) {
    using namespace nation_detail;
    if(!known(world,tag)||(direction!=1&&direction!=-1)||
       !(shares ? shares->contains(culture) : nation_culture_shares(world,tag).contains(culture)))
        return result(false,"Choose a culture present in your country.");
    auto& c=world["countries"][tag];int cooldown=integer(rules,"culture_status_cooldown_days",3);
    int remaining=integer(c,"culture_change_day",-cooldown)+cooldown-day;
    if(remaining>0)return result(false,"Culture status can change again in "+std::to_string(remaining)+" days.");
    int old=culture_index(c,culture),next=old+direction;
    if(old==5)return result(false,"Promote another Integrated culture to change your sole Primary culture.");
    if(next<0||next>=6)return result(false,"This culture is already at the lowest status.");
    if(next==5) {
        const auto totals=shares?*shares:nation_culture_shares(world,tag);
        if(num(totals.at(culture),"percentage")<=50.)return result(false,"A Primary culture requires more than 50% of national population.");
        auto previous=str(c,"primary_culture","");if(!previous.empty())c["culture_acceptance"][previous]="Integrated";
        nation_promote_estates(c,culture,previous);c["primary_culture"]=culture;c["culture_acceptance"].erase(culture);systems::estate_weights(c);
    }else c["culture_acceptance"][culture]=levels[next];
    c["religious_dirty"]=true;const std::set<std::string> affected{tag};systems::refresh_religion(world,&affected);
    c["culture_change_day"]=day;
    return result(true,culture+": "+levels[old]+" -> "+levels[next]+".");
}
inline json nation_change_acceptance(json& world,const json& rules,const std::string& tag,const std::string& culture,int direction,int day) { nation_initialize(world,rules);return nation_change_acceptance_ready(world,rules,tag,culture,direction,day); }
inline json nation_accept_foreign_estate_ready(json& world,const json& rules,const std::string& tag,const std::string& culture,const std::string& kind,const json* known_shares=nullptr) {
    using namespace nation_detail;
    if(!known(world,tag))return result(false,"Unknown country.");auto& c=world["countries"][tag];
    if(flag(c,"nomadic"))return result(false,"Nomadic nations use Clansmen instead of foreign estates.");
    const auto local_shares = known_shares ? json{} : nation_culture_shares(world,tag);
    const auto& shares = known_shares ? *known_shares : local_shares;
    if(!shares.contains(culture)||!object(rules,"estates").contains(kind)||kind=="crown"||kind=="clansmen")return result(false,"Choose a present foreign culture and a social estate.");
    int status=culture_index(c,culture);if(status!=3&&status!=4)return result(false,"Foreign estates require Accepted or Integrated status.");
    const auto id=culture+" "+title_case(kind);
    if(c["foreign_estates"].contains(id))return result(false,"This foreign estate already exists.");
    if(c["foreign_estates"].size()>=4)return result(false,"At most four foreign estates may be accepted.");
    if(object(c,"dormant_foreign_estates").contains(id)){c["foreign_estates"][id]=c["dormant_foreign_estates"][id];c["dormant_foreign_estates"].erase(id);systems::estate_weights(c);return result(true,"Foreign estate restored with its privileges and wealth.");}
    auto& native=c["estates"][kind];double grant=num(native,"power")*std::min(1.,num(shares[culture],"percentage")/100.);
    native["power"]=num(native,"power")-grant;
    c["foreign_estates"][id]={{"culture",culture},{"type",kind},{"power",grant},{"loyalty",num(native,"loyalty",50.)},{"embellishment",10.},{"wealth",0.},{"privileges",json::array()}};
    systems::estate_weights(c);return result(true,"Accepted estate: "+id+".");
}
inline json nation_accept_foreign_estate(json& world,const json& rules,const std::string& tag,const std::string& culture,const std::string& kind) { nation_initialize(world,rules);return nation_accept_foreign_estate_ready(world,rules,tag,culture,kind); }
inline json nation_toggle_privilege_ready(json& world,const json& rules,const std::string& tag,const std::string& estate_name,const std::string& privilege) {
    using namespace nation_detail;
    if(!known(world,tag))return result(false,"Unknown country.");auto& c=world["countries"][tag];
    bool foreign=c["foreign_estates"].contains(estate_name);
    auto* estate=foreign?&c["foreign_estates"][estate_name]:c["estates"].contains(estate_name)?&c["estates"][estate_name]:nullptr;
    std::string kind=foreign?str(*estate,"type",""):estate_name;
    if(!foreign&&!active(c,kind))return result(false,"This estate is suspended.");
    if(!estate||!object(object(rules,"estate_privileges"),kind).contains(privilege))return result(false,"Unknown estate privilege.");
    if(!estate->contains("privileges"))(*estate)["privileges"]=json::array();auto& selected=(*estate)["privileges"];
    for(auto it=selected.begin();it!=selected.end();++it)if(str(*it)==privilege){selected.erase(it);return result(true,"Privilege revoked.");}
    if(foreign&&!active_foreign(c,*estate))return result(false,"Restore foreign culture acceptance before granting privileges.");
    selected.push_back(privilege);return result(true,"Privilege granted.");
}
inline json nation_toggle_privilege(json& world,const json& rules,const std::string& tag,const std::string& estate_name,const std::string& privilege) { nation_initialize(world,rules);return nation_toggle_privilege_ready(world,rules,tag,estate_name,privilege); }

inline std::string nation_subject_root(const json& world,std::string tag,bool military_only=false) {
    using namespace nation_detail;std::set<std::string> seen;
    const auto& subjects=object(object(world,"nation"),"subjects");
    while(subjects.contains(tag)) {
        if(!seen.insert(tag).second)throw std::invalid_argument("Cyclic subject contract");
        const auto& contract=subjects[tag];if(military_only&&!is_military_subject(str(contract,"kind","")))break;
        tag=str(contract,"overlord",tag);
    }
    return tag;
}
inline bool nation_subject_of(const json& world,const std::string& subject,const std::string& overlord) {
    return subject!=overlord&&nation_subject_root(world,subject)==overlord;
}
inline json nation_war_participants(const json& world,const std::string& leader) {
    using namespace nation_detail;std::set<std::string> found={leader};bool changed=true;
    while(changed){changed=false;for(auto it=object(object(world,"nation"),"subjects").begin();it!=object(object(world,"nation"),"subjects").end();++it)
        if(is_military_subject(str(it.value(),"kind",""))&&found.count(str(it.value(),"overlord",""))&&found.insert(it.key()).second)changed=true;}
    json out=json::array();for(const auto& tag:found)out.push_back(tag);return out;
}
// Derived from the existing monthly census and accounts; no new daily map scan.
inline json nation_liberty_desire(const json& world,const std::string& tag){
    using namespace nation_detail;
    const auto& contract=object(object(object(world,"nation"),"subjects"),tag);
    const auto lord=str(contract,"overlord","");if(lord.empty())return {{"value",0.},{"breakdown",json::object()}};
    const auto& c=object(object(world,"countries"),tag);const auto& o=object(object(world,"countries"),lord);
    const auto income=[](const json& c){return std::max(0.,num(object(c,"last_economy_report"),"income"));};
    const double opinion=military_detail::opinion(world,tag,lord);
    json parts={{"Relative development",30.*num(c,"governed_development")/std::max(1.,num(o,"governed_development"))},
        {"Relative income",25.*income(c)/std::max(1.,income(o))},
        {"Relative army strength",30.*military_detail::strength(world,tag)/std::max(200.,military_detail::strength(world,lord))},
        {"Relations with overlord",-opinion*.1},{"Tributary autonomy",str(contract,"kind","")=="tributary"?20.:0.}};
    double total=0.;for(const auto& part:parts)total+=part.get<double>();
    return {{"value",economy_money(std::clamp(total,0.,100.))},{"breakdown",parts}};
}

inline json nation_establish_subject_ready(json& world,const std::string& overlord,const std::string& subject,const std::string& kind,int day) {
    using namespace nation_detail;auto& subjects=world["nation"]["subjects"];
    if(!known(world,overlord)||!known(world,subject)||(kind!="vassal"&&kind!="tributary")||overlord==subject||subjects.contains(subject)||subjects.contains(overlord)||nation_subject_of(world,overlord,subject)||economy_detail::at_war(world,overlord,subject))
        return result(false,"Invalid subject agreement; peace and independent parties are required.");
    subjects[subject]={{"overlord",overlord},{"kind",kind},{"since_day",day}};
    world["countries"][subject]["overlord"]=overlord;world["countries"][subject]["subject_kind"]=kind;
    return result(true,title_case(kind)+" agreement established.");
}
inline json nation_establish_subject(json& world,const json& rules,const std::string& overlord,const std::string& subject,const std::string& kind,int day) {
    nation_initialize(world,rules);
    return nation_establish_subject_ready(world,overlord,subject,kind,day);
}
inline json nation_subject_eligibility(const json& world,const std::string& overlord,const std::string& subject,const std::string& kind,int day) {
    using namespace nation_detail;
    if(!diplomatic_knows(world,overlord,subject))return result(false,unknown_diplomatic_target);
    auto key=overlord<subject?overlord+"|"+subject:subject+"|"+overlord;
    double opinion=num(object(object(object(world,"military"),"relations"),key),"opinion");
    auto strength=[&](const std::string& tag){double total=0.;for(const auto& p:object(world,"provinces"))if(owner(p)==tag)total+=1.+development(p);return total;};
    if(num(world["countries"][overlord],"prestige")<systems::diplomatic_cost(world,"subject"))return result(false,"Insufficient prestige for a subject offer.");
    if(systems::text(world,"id")=="japan_1400")opinion=military_detail::opinion(world,subject,overlord);
    else opinion+=systems::diplomatic_modifier(world,overlord);
    if(opinion<50.||strength(overlord)<strength(subject)*1.5)return result(false,systems::text(world,"id")=="japan_1400"?
        "Subject offer declined. Requires 50 opinion and at least 1.5 times their developed power.":
        "Subject offer declined: needs opinion50 and at least1.5 times their developed power.");
    if(kind=="vassal")for(auto it=object(world,"countries").begin();it!=object(world,"countries").end();++it)if(economy_detail::at_war(world,overlord,it.key())) {
        auto pair=subject<it.key()?subject+"|"+it.key():it.key()+"|"+subject;
        if(num(object(object(object(world,"military"),"relations"),pair),"truce_until")>day)return result(false,"Subject offer declined: a truce prevents joining the overlord war.");
    }
    return result(true,"");
}
inline json nation_offer_subject(json& world,const json& rules,const std::string& overlord,const std::string& subject,const std::string& kind,int day) {
    const auto eligibility=nation_subject_eligibility(world,overlord,subject,kind,day);
    if(!eligibility.value("ok",false))return eligibility;
    auto agreement=nation_establish_subject(world,rules,overlord,subject,kind,day);if(agreement.value("ok",false))systems::reputation(world,overlord,-systems::diplomatic_cost(world,"subject"),0);return agreement;
}
inline bool nation_justified(const json& world,const std::string& owner_tag,const std::string& target,int day) {
    using namespace nation_detail;for(const auto& p:object(world,"provinces"))if(owner(p)==target&&(title(p,"claims",owner_tag,day)||title(p,"cores",owner_tag,day)))return true;return false;
}
inline std::string nation_free_adventurer(const json& world,const std::string& tag){
 using namespace nation_detail;std::set<std::string> busy;
 for(const auto& task:object(object(world,"actors"),"tasks"))busy.insert(str(task,"person",""));
 for(const auto& project:object(object(world,"nation"),"projects"))busy.insert(str(project,"agent",""));
 const auto& c=object(object(world,"countries"),tag);const auto& pool=object(c,"agent_pool");if(!pool.contains("adventurer"))return "";
 for(const auto& id:pool["adventurer"]){const auto name=id.get<std::string>();const auto& p=object(object(object(world,"people"),"records"),name);if(!p.empty()&&p.value("alive",true)&&!busy.count(name))return name;}return "";
}
inline json nation_project_availability(const json& world,const json& rules,const std::string& tag,const std::string& id,const std::string& kind,int day) {
    using namespace nation_detail;
    if(!known(world,tag))return result(false,"Only a non-neutral country can start a province project.");
    if(!object(world,"provinces").contains(id)||(kind!="claim"&&kind!="core"))return result(false,"Choose a land location.");
    const auto& p=world["provinces"][id];if(!habitable(p))return result(false,"Choose inhabitable land.");
    const auto holder=owner(p);
    if(kind=="claim") {
        if(neutral_tag(holder))return result(false,"Uncolonized land cannot be claimed.");
        if(nation_free_adventurer(world,tag).empty())return result(false,"Requires one free Adventurer for 90 days.");
        if(holder==tag||nation_subject_of(world,holder,tag)||nation_subject_of(world,tag,holder))return result(false,"Cannot fabricate on own, subject or overlord land.");
        if(title(p,"claims",tag,day)||title(p,"cores",tag,day))return result(false,"A core or claim already exists.");
    } else {
        if(neutral_tag(holder))return result(false,"Neutral land cannot be cored. Take ownership first.");
        if(holder!=tag||!controlled(p))return result(false,"Coring requires owned and controlled land.");
        if(title(p,"cores",tag,day))return result(false,"This location is already a core.");
    }
    if(object(object(world,"nation"),"projects").contains(kind+":"+tag+":"+id))return result(false,"This project is already in progress.");
    const int quality=title(p,"claims",tag,day)?integer(object(object(p,"claims"),tag),"quality",2):0;
    const double cost=kind=="core"?std::max(1.,development(p)*.5)*(quality==3?.67:1.):state_finance::price(world,tag,num(rules,"claim_cost"));
    if(kind=="core"){const auto ruler=str(object(world["countries"][tag],"household_people"),"ruler","");if(num(object(object(object(world,"people"),"records"),ruler),"legitimacy",100)<cost)return result(false,"Insufficient ruler legitimacy.");}
    if(kind=="claim"&&num(world["countries"][tag],"treasury")<cost)return result(false,"Insufficient treasury.");
    auto out=result(true,kind=="core"?"Core this owned and controlled location.":"Fabricate a claim on this location.");out["cost"]=cost;out["currency"]=kind=="core"?"ruler legitimacy":"gold";out["required_days"]=kind=="claim"?90:int(std::ceil(730.*(quality==3?.5:quality==2?.75:quality==1?.9:1.)));return out;
}
inline void nation_release_project_advisor(json& world,const json& project,const std::string& key) {
    using namespace nation_detail;
    const auto advisor=str(project,"advisor","");if(advisor.empty())return;
    const auto& records=object(object(world,"people"),"records");
    if(records.contains(advisor)&&str(records[advisor],"advisor_task","")==key)world["people"]["records"][advisor].erase("advisor_task");
}
inline json nation_start_project_ready(json& world,const json& rules,const std::string& tag,const std::string& id,const std::string& kind,int day,const std::string& requested_advisor="auto") {
    using namespace nation_detail;
    auto available=nation_project_availability(world,rules,tag,id,kind,day);if(!available.at("ok"))return available;
    std::string advisor;int skill=0,quality=1;
    if(kind=="claim"){
        const auto& employed=world["countries"][tag].value("employed_advisors",json::array());
        auto available=[&](const std::string& who){const auto& p=object(object(world,"people"),"records");return std::find(employed.begin(),employed.end(),who)!=employed.end()&&p.contains(who)&&p[who].value("alive",true)&&str(p[who],"advisor_task","").empty();};
        if(requested_advisor=="auto"){for(const auto& who:employed)if(who.is_string()&&available(who.get<std::string>())){int level=integer(object(world["people"]["records"][who.get<std::string>()],"skills"),"diplomatic");if(advisor.empty()||level>skill){advisor=who.get<std::string>();skill=level;}}}
        else if(!requested_advisor.empty()){if(!available(requested_advisor))return result(false,"Advisor must be employed, alive and available.");advisor=requested_advisor;skill=integer(object(world["people"]["records"][advisor],"skills"),"diplomatic");}
        if(!advisor.empty())quality=skill>=4?3:skill>=2?2:1;
    }
    auto key=kind+":"+tag+":"+id;auto& projects=world["nation"]["projects"];
    double cost=available.at("cost");auto& c=world["countries"][tag];
    if(kind=="claim")c["treasury"]=economy_money(num(c,"treasury")-cost);else {const auto ruler=str(object(c,"household_people"),"ruler","");world["people"]["records"][ruler]["legitimacy"]=num(world["people"]["records"][ruler],"legitimacy",100)-cost;}
    const auto& province=world["provinces"][id];const int claim=nation_detail::title(province,"claims",tag,day)?integer(object(object(province,"claims"),tag),"quality",2):0;
    int days=kind=="claim"?90:static_cast<int>(std::ceil(730.*(claim==3?.5:claim==2?.75:claim==1?.9:1.)));
    if(kind=="claim"){systems::reputation(world,tag,0,.5);}
    projects[key]={{"kind",kind},{"owner",tag},{"province",id},{"tag",tag},{"start_day",day},{"progress",0},{"required_days",days}};
    if(kind=="claim"){projects[key]["agent"]=nation_free_adventurer(world,tag);projects[key]["claim_quality"]=quality;projects[key]["claim_lifetime_days"]=quality==1?365:quality==2?1825:3650;projects[key]["advisor"]=advisor;if(!advisor.empty())world["people"]["records"][advisor]["advisor_task"]=key;}
    auto out=result(true,title_case(kind)+" project started.");out["required_days"]=days;out["cost"]=cost;return out;
}
inline json nation_start_project(json& world,const json& rules,const std::string& tag,const std::string& id,const std::string& kind,int day,const std::string& requested_advisor="auto") {
    nation_initialize(world,rules);
    return nation_start_project_ready(world,rules,tag,id,kind,day,requested_advisor);
}
inline json nation_cancel_invalid_projects(json& world) {
    using namespace nation_detail;json events=json::array();
    auto& projects=world["nation"]["projects"];
    for(auto it=projects.begin();it!=projects.end();) {
        const auto& j=it.value();auto id=str(j,"province",""),tag=str(j,"owner",""),kind=str(j,"kind","");auto p=object(world,"provinces").find(id);
        const auto agent=str(j,"agent","");const auto& person=object(object(object(world,"people"),"records"),agent);
        bool invalid=(!agent.empty()&&(person.empty()||!person.value("alive",true)))||!known(world,tag)||p==object(world,"provinces").end()||(kind!="claim"&&kind!="core");
        if(!invalid)invalid=!habitable(*p)||(kind=="core"?neutral_tag(owner(*p))||owner(*p)!=tag:owner(*p)==tag||nation_subject_of(world,owner(*p),tag)||nation_subject_of(world,tag,owner(*p)));
        if(invalid){events.push_back({{"type","cancelled"},{"province",id},{"owner",tag}});nation_release_project_advisor(world,j,it.key());it=projects.erase(it);}else ++it;
    }
    return events;
}

inline double nation_tribute_ready(json& world,const json& rules,const std::string& tag,int month,double gross_income) {
    using namespace nation_detail;auto& n=world.at("nation");
    auto receipt="tribute:"+std::to_string(month)+":"+tag;if(n["receipts"].contains(receipt))return 0.;n["receipts"][receipt]=month;
    if(!n["subjects"].contains(tag))return 0.;const auto& contract=n["subjects"][tag];auto target=str(contract,"overlord","");
    if(!known(world,target)||!known(world,tag))return 0.;auto& c=world["countries"][tag];
    double share=num(rules,"vassal_income_share",.1)*(str(contract,"kind","")=="tributary"?1.25:1.);
    double amount=std::min(std::max(0.,num(c,"treasury")),std::max(0.,economy_money(gross_income*share)));
    c["treasury"]=economy_money(num(c,"treasury")-amount);auto& lord=world["countries"][target];lord["treasury"]=economy_money(num(lord,"treasury")+amount);return amount;
}
inline double nation_tribute(json& world,const json& rules,const std::string& tag,int month,double gross_income) {
    nation_initialize(world,rules);return nation_tribute_ready(world,rules,tag,month,gross_income);
}
inline json nation_monthly_ready(json& world,const json& rules,const std::string& tag,int month,double gross_income=0.) {
    using namespace nation_detail;if(!known(world,tag))return result(false,"Unknown country.");
    auto& n=world.at("nation");double paid=nation_tribute_ready(world,rules,tag,month,gross_income);
    auto receipt="estates:"+std::to_string(month)+":"+tag;if(n["receipts"].contains(receipt))return result(false,"Already settled estates this month.");n["receipts"][receipt]=month;
    auto& c=world["countries"][tag];const auto& budget=object(c,"budget");
    // v235 trade_type_1 replaces individual stock requirements with the frozen
    // household/building ducat provisioning test, exactly as runtime.py does.
    auto provisioning=economy_estate_availability(world,tag);
    auto update=[&](json& estate,const std::string& kind) {
        double target=loyalty_equilibrium(estate,kind,rules);if(kind=="commoners"||kind=="burghers")target-=std::max(0.,num(budget,"taxation",50.)-50.)*.3;
        if(kind=="clergy")target+=num(budget,"cultural",25.)*.15;
        estate["goods_shortage"]=provisioning;
        estate["loyalty_equilibrium_modifier"]=target-loyalty_equilibrium(estate,kind,rules)-num(provisioning,"penalty")/0.15;
        estate["loyalty_equilibrium"]=std::clamp(loyalty_equilibrium(estate,kind,rules)+num(estate,"loyalty_equilibrium_modifier"),0.,100.);
        if(integer(world,"day")>1)estate["loyalty"]=economy_money(std::clamp(num(estate,"loyalty",50.)+(num(estate,"loyalty_equilibrium",50.)-num(estate,"loyalty",50.))*.15,0.,100.));
    };
    for(auto it=c["estates"].begin();it!=c["estates"].end();++it)if(active(c,it.key()))update(it.value(),it.key());
    for(auto& e:c["foreign_estates"])if(active_foreign(c,e))update(e,str(e,"type",""));
    double upkeep=0.;for(const auto& leader:object(n,"leaders"))if(owner(leader)==tag&&!flag(leader,"retired"))upkeep+=num(rules,"general_monthly_upkeep",2.);
    upkeep=state_finance::price(world,tag,upkeep);c["treasury"]=economy_money(num(c,"treasury")-upkeep);c["tradition"]=round3(std::max(0.,num(c,"tradition")-.5));
    for(auto it=n["receipts"].begin();it!=n["receipts"].end();)if(num(it.value(),month)<month-2)it=n["receipts"].erase(it);else++it;
    auto out=result(true,"Estates and national obligations settled.");out["tribute"]=paid;out["general_upkeep"]=upkeep;return out;
}
inline json nation_monthly(json& world,const json& rules,const std::string& tag,int month,double gross_income=0.) {
    nation_initialize(world,rules);return nation_monthly_ready(world,rules,tag,month,gross_income);
}

inline json nation_daily_ready(json& world,const json& rules,int day) {
    using namespace nation_detail;auto events=nation_cancel_invalid_projects(world);auto& n=world.at("nation");
    if(day<=integer(n,"last_day"))return events;n["last_day"]=day;
    for(auto it=n["projects"].begin();it!=n["projects"].end();) {
        auto& j=it.value();auto id=str(j,"province",""),tag=str(j,"owner",""),kind=str(j,"kind","");auto& p=world["provinces"][id];
        if(kind=="core"&&!controlled(p)){++it;continue;}
        j["progress"]=integer(j,"progress")+1;
        if(integer(j,"progress")>=integer(j,"required_days",kind=="claim"?90:180)) {
            json expiry=(kind=="core"||integer(j,"claim_quality",2)==3)?json(nullptr):json(day+integer(j,"claim_lifetime_days",integer(rules,"claim_lifetime_days",1825)));
            p[kind=="core"?"cores":"claims"][tag]={{"since_day",day},{"expires_day",expiry}};
            if(kind=="claim")p["claims"][tag]["quality"]=integer(j,"claim_quality",2);
            if(kind=="core"){
                p["unrest"]=std::max(0.,num(p,"unrest")-20.);
                p.erase("ai_unrest");
            }
            events.push_back({{"type",kind},{"province",id},{"owner",tag}});nation_release_project_advisor(world,j,it.key());it=n["projects"].erase(it);
        }else ++it;
    }
    // Read shared inputs once. Province jobs own disjoint rows; spending from
    // estates, spawning revolts and mutating the shared maps stay in ID order.
    struct UnrestInputs {
        const json* country;
        double exhaustion,stability,taxes,estates,research;
        bool peaceful_ai;
    };
    const bool japan=state_finance::text_view(world,"id")=="japan_1400";
    const auto player=state_finance::text_view(world,"player_tag");
    const auto& military=object(world,"military");
    const auto& sieges=object(military,"sieges");
    std::set<std::string_view> fighting;
    if(japan)for(const auto& war:object(military,"wars"))if(flag(war,"active")){
        fighting.insert(state_finance::text_view(war,"a"));
        fighting.insert(state_finance::text_view(war,"b"));
    }
    auto& countries=world.at("countries");
    const auto inputs=[&]{
        std::map<std::string_view,UnrestInputs> table;
        for(const auto& [tag,c]:countries.items()){
            if(tag=="Neutral")continue;
            table.emplace(tag,UnrestInputs{&c,num(c,"war_exhaustion")*.45,
                std::max(0.,60.-num(c,"stability",75.))*.5,
                std::max(0.,num(object(c,"budget"),"taxation",50.)-50.)*.25,
                disloyalty(c,rules),
                (world.contains("jp_research_month")?10.*num(object(c,"jp_tech_effects"),"unrest_points"):0.)+mandate_effects::unrest(world,tag),
                japan && !player.empty() && tag!=player && !fighting.count(tag)});
        }
        return table;
    }();
    const double threshold=num(rules,"rebellion_threshold",100.);
    const auto stationed=garrison_index(world);
    auto& provinces=world.at("provinces");
    const auto& rebellions=n.at("rebellions");
    const auto& progress_by_province=n.at("rebel_progress");

    struct Row {
        const std::string* id;
        json* province;
        enum Action { keep, neutral, progress, revolt } action=keep;
        double value=0.;
    };
    std::vector<Row> rows;
    rows.reserve(provinces.size());
    for(auto it=provinces.begin();it!=provinces.end();++it)rows.push_back({&it.key(),&it.value()});
    sim_jobs::parallel_for(rows.size(),128,[&](std::size_t begin,std::size_t end){
        for(auto index=begin;index<end;++index){
            auto& row=rows[index];
            auto& p=*row.province;
            const auto& id=*row.id;
            const auto& tag=owner(p);
            if(tag=="Neutral"){row.action=Row::neutral;continue;}
            if(!habitable(p)||state_finance::text_view(p,"resource")=="none")continue;
            const auto entry=inputs.find(tag);
            if(entry==inputs.end())continue;
            const auto& input=entry->second;
            auto& unrest_value=p["unrest"];
            const double current=num(unrest_value);
            const auto previous=progress_by_province.find(id);
            const double progress=previous==progress_by_province.end()?0.:num(*previous);
            const bool occupied=!controlled(p),rebelling=rebellions.contains(id);
            const bool quiet=input.peaceful_ai && !occupied && !rebelling && !progress &&
                current<45. && !flag(p,"authority_recovering") && !stationed.count(id) && !sieges.contains(id);

            // A quiet AI province keeps its target for at most a week. Store
            // [owner, next review, target] so reload cannot delay a review.
            // Movement toward that target and the revolt test remain daily.
            double target=-1.;
            auto cached=p.find("ai_unrest");
            if(quiet && cached!=p.end() && cached->is_array() && cached->size()==3){
                const auto& receipt=*cached;
                const double due=num(receipt[1]);
                if(receipt[0]==tag && due>day && due<=day+6)target=num(receipt[2],-1.);
            }
            if(target<0. || target>100.){
                const double acceptance=cultural_unrest(*input.country,object(object(p,"demographics"),"cultures"));
                target=std::clamp((title(p,"cores",tag,day)?0.:35.)+input.exhaustion+
                    input.stability+input.taxes+input.estates+input.research+acceptance+
                    (occupied?15.:0.)+num(p,"religious_unrest")-std::min(15.,indexed_garrisons(stationed,id,tag)*3.),0.,100.);
                if(quiet){
                    uint32_t hash=2166136261u;
                    for(unsigned char c:id)hash=(hash^c)*16777619u;
                    const int next=day+1+(int(hash%7)+6-day%7)%7;
                    p["ai_unrest"]=json::array({tag,next,target});
                }else if(cached!=p.end())p.erase(cached);
            }
            const double updated=round3(std::clamp(current+(target-current)/60.,0.,100.));
            if(updated!=current || !unrest_value.is_number_float())unrest_value=updated;
            if(rebelling)continue;
            row.value=current>=55?std::max(0.,progress+(current-55.)/45.):std::max(0.,progress-1.);
            if(row.value>=threshold)row.action=Row::revolt;
            else if(row.value!=progress || previous==progress_by_province.end())row.action=Row::progress;
        }
    });
    for(const auto& row:rows){
        if(row.action==Row::keep)continue;
        auto& p=*row.province;
        const auto& id=*row.id;
        if(row.action==Row::neutral){nation_clear_neutral_province(world,id,p);continue;}
        if(row.action==Row::progress){n["rebel_progress"][id]=row.value;continue;}
        const auto& tag=owner(p);
        const int regiments=systems::rebel_regiments(countries.at(tag),std::clamp(2+static_cast<int>(development(p)/5.),3,10));
        n["rebellions"][id]={{"owner",tag},{"start_day",day},{"army_id",nullptr},{"occupation_since",nullptr}};
        n["rebel_progress"][id]=0.;
        events.push_back({{"type","rebellion"},{"province",id},{"owner",tag},{"regiments",regiments}});
    }
    for(auto& leader:n["leaders"])if(day>=integer(leader,"until_day"))leader["retired"]=true;
    for(auto it=n["assignments"].begin();it!=n["assignments"].end();) {
        auto key=str(it.value());if(!n["leaders"].contains(key)||flag(n["leaders"][key],"retired")) {
            if(object(object(world,"military"),"armies").contains(it.key())) {auto& previous=world["military"]["armies"][it.key()];previous["leader_skills"]={{"fire",0},{"shock",0},{"maneuver",0},{"siege",0}};previous.erase("general_id");}
            it=n["assignments"].erase(it);
        }else++it;
    }
    return events;
}
inline json nation_daily(json& world,const json& rules,int day) {
    nation_initialize(world,rules);return nation_daily_ready(world,rules,day);
}

// Optional four explicit 0..2 rolls permit exact source-fixture comparison.
// Otherwise the native PRNG is saved in nation.rng_state, so loading a save
// cannot reroll the next general. Randomness is intentionally native, not Python.
inline json nation_hire_general_ready(json& world,const json& rules,const std::string& tag,int day,const json& rolls=json(),bool opening_commander=false) {
    using namespace nation_detail;if(!known(world,tag))return result(false,"Unknown country.");
    auto& c=world["countries"][tag];
    const auto ruler=systems::text(object(c,"household_people"),"ruler");
    const double legitimacy_cost=opening_commander?0.:systems::num(object(object(world,"country_rules"),"people"),"general_legitimacy_cost",10.);
    if(!object(object(world,"people"),"records").contains(ruler)||num(world["people"]["records"][ruler],"legitimacy",100)<legitimacy_cost)return result(false,"The ruler lacks legitimacy to appoint a general.");
    if(!rolls.is_null()&&(!rolls.is_array()||rolls.size()!=4))return result(false,"General skills need four0..2 rolls.");
    if(rolls.is_array())for(const auto& v:rolls)if(!v.is_number_integer()||num(v)<0||num(v)>2)return result(false,"General rolls must be whole0..2.");
    auto& n=world["nation"];int number=integer(n,"next_leader",1);n["next_leader"]=number+1;
    std::string digits=std::to_string(number);if(digits.size()<5)digits=std::string(5-digits.size(),'0')+digits;
    auto id="general-"+digits;int base=static_cast<int>(num(c,"tradition")/25.);json skills=json::object();int index=0;
    for(const auto& stat:{"fire","shock","maneuver","siege"}) {
        int roll=0;
        if(rolls.is_array())roll=rolls[index].get<int>();
        else {std::uint64_t state=n.value("rng_state",std::uint64_t(0x2355eed));if(!state)state=1;state^=state<<13;state^=state>>7;state^=state<<17;n["rng_state"]=state;roll=static_cast<int>(state%3);}
        skills[stat]=std::min(6,base+roll);++index;
    }
    world["people"]["records"][ruler]["legitimacy"]=std::max(0.,num(world["people"]["records"][ruler],"legitimacy",100)-legitimacy_cost);
    n["leaders"][id]={{"owner",tag},{"name","General "+digits},{"skills",skills},{"hired_day",day},{"until_day",day+integer(rules,"general_service_days",7300)},{"retired",false}};
    people::link_general(world,id);
    military_detail::japan_command::init(world,id);
    auto out=result(true,"General hired.");out["general"]=id;out["leader"]=n["leaders"][id];return out;
}
inline json nation_hire_general(json& world,const json& rules,const std::string& tag,int day,const json& rolls=json()) {
    nation_initialize(world,rules);
    return nation_hire_general_ready(world,rules,tag,day,rolls);
}
inline bool nation_army_active(const json& world,const std::string& id){const auto& army=economy_detail::object(economy_detail::object(economy_detail::object(world,"military"),"armies"),id);const auto status=economy_detail::str(army,"status","");return military_detail::live(army)&&military_detail::men(army)>0&&status!="destroyed"&&status!="retired";}
inline json nation_assign_general_ready(json& world,const std::string& tag,const std::string& army,const std::string& leader) {
    using namespace nation_detail;auto& n=world["nation"];
    if(!object(object(world,"military"),"armies").contains(army)||!n["leaders"].contains(leader))return result(false,"Choose your available general and a stationary army.");
    auto& a=world["military"]["armies"][army];const auto& g=n["leaders"][leader];auto status=str(a,"status","");
    if(owner(a)!=tag||owner(g)!=tag||(status!="stationed"&&status!="visiting")||flag(g,"retired"))return result(false,"Choose your available general and a stationary army.");
    const auto previous=str(a,"general_id","");
    if(previous==leader)return result(true,"General already assigned.");
    // Contract commands are permanent, including same-family replacements.
    for(const auto& regiment:military_detail::array(a,"regiments"))
        if(!str(regiment,"ronin_company","").empty())return result(false,"Ronin commanders cannot be changed.");
    const int day=integer(world,"day");
    if(integer(g,"available_after_day",-1)>day)return result(false,"This general is unavailable until day "+std::to_string(integer(g,"available_after_day"))+".");
    for(const auto& item:n["assignments"].items())if(str(item.value())==leader&&item.key()!=army&&nation_army_active(world,item.key()))
        return result(false,"This general already commands another army.");
    const auto& person=object(object(object(world,"people"),"records"),str(g,"person_id",""));
    if(!person.empty()&&!flag(person,"alive",true))return result(false,"This general is no longer alive.");
    // A surviving general whose army was destroyed is not an active transfer.
    // Publish stale-assignment cleanup only after all order checks succeeded.
    for(auto it=n["assignments"].begin();it!=n["assignments"].end();)if(str(it.value())==leader&&it.key()!=army){
        if(world["military"]["armies"].contains(it.key()))world["military"]["armies"][it.key()].erase("general_id");
        it=n["assignments"].erase(it);
    }else ++it;
    if(!previous.empty()&&n["leaders"].contains(previous))n["leaders"][previous]["available_after_day"]=day+45;
    n["assignments"][army]=leader;a["leader_skills"]=g["skills"];a["general_id"]=leader;return result(true,"General assigned.");
}
inline json nation_assign_general(json& world,const json& rules,const std::string& tag,const std::string& army,const std::string& leader) {
    nation_initialize(world,rules);
    return nation_assign_general_ready(world,tag,army,leader);
}
inline void nation_record_combat_tradition(json& world,const std::string& tag,int month,int day,int combat_rounds) {
    using namespace nation_detail;if(!known(world,tag))return;
    auto receipt="tradition:"+std::to_string(month)+":"+tag+":"+std::to_string(day);auto& n=world["nation"];
    if(n["receipts"].contains(receipt))return;n["receipts"][receipt]=month;
    auto& c=world["countries"][tag];c["tradition"]=std::min(100.,num(c,"tradition")+std::min(2.,combat_rounds*.05));
}

// Connect spawned armies by setting nation.rebellions[province].army_id. The
// military module handles their combat. This pass resolves defeat/secession;
// an unconnected rebellion event remains pending instead of vanishing.
inline json nation_resolve_rebellions_ready(json& world,const json& rules,int day) {
    using namespace nation_detail;json events=json::array();auto& rebels=world.at("nation")["rebellions"];
    for(auto it=rebels.begin();it!=rebels.end();) {
        auto& r=it.value();const auto id=it.key();if(!world["provinces"].contains(id)){it=rebels.erase(it);continue;}
        auto& p=world["provinces"][id];auto tag=str(r,"owner","");
        if(owner(p)=="Neutral"){++it;nation_clear_neutral_province(world,id,p);continue;}
        if(!r.contains("army_id")||r["army_id"].is_null()){++it;continue;}
        auto army=str(r["army_id"]);const auto& armies=object(object(world,"military"),"armies");auto ai=armies.find(army);
        double men=0.;if(ai!=armies.end()){if(ai->contains("regiments"))for(const auto& reg:(*ai)["regiments"])men+=num(reg,"men");else men=num(*ai,"men");}
        bool occupied=str(p,"controller",owner(p))=="Neutral";
        if(occupied){if(!r.contains("occupation_since")||r["occupation_since"].is_null())r["occupation_since"]=day;}else r["occupation_since"]=nullptr;
        if(men<=0.) {
            if(occupied)p["controller"]=owner(p);p["unrest"]=std::max(0.,num(p,"unrest")-30.);
            events.push_back({{"type","rebellion_defeated"},{"province",id},{"owner",tag}});it=rebels.erase(it);continue;
        }
        if(occupied&&day-integer(r,"occupation_since")>=integer(rules,"rebellion_secession_days",360)) {
            if(str(world,"id","")=="japan_1400")p["jp_seceded_from"]=tag;
            p["owner"]="Neutral";p["controller"]="Neutral";p["unrest"]=0.;world["nation"]["rebel_progress"].erase(id);refresh_social_status(p);auto& a=world["military"]["armies"][army];a["status"]="disbanded";a["men"]=0;a["regiments"]=json::array();
            events.push_back({{"type","secession"},{"province",id},{"owner",tag}});it=rebels.erase(it);continue;
        }
        ++it;
    }
    return events;
}
inline json nation_resolve_rebellions(json& world,const json& rules,int day) {
    nation_initialize(world,rules);return nation_resolve_rebellions_ready(world,rules,day);
}
inline json nation_summary(const json& world,const json& rules,const std::string& tag) {
    using namespace nation_detail;const auto& c=object(object(world,"countries"),tag);json domestic=json::object(),foreign=json::object(),projects=json::object();
    json leaders=json::object(),assignments=json::object(),rebellions=json::object();
    for(const auto& item:object(object(world,"nation"),"leaders").items())if(owner(item.value())==tag){
        auto row=item.value();row["unavailable_days"]=std::max(0,integer(row,"available_after_day",-1)-integer(world,"day"));
        row["assigned_army"]="";for(const auto& assignment:object(object(world,"nation"),"assignments").items())if(str(assignment.value())==item.key()&&nation_army_active(world,assignment.key()))row["assigned_army"]=assignment.key();
        leaders[item.key()]=row;
    }
    for(const auto& item:object(object(world,"nation"),"assignments").items())if(owner(object(object(object(world,"military"),"armies"),item.key()))==tag)assignments[item.key()]=item.value();
    for(const auto& item:object(object(world,"nation"),"rebellions").items())if(owner(item.value())==tag)rebellions[item.key()]=item.value();
    for(auto it=object(c,"estates").begin();it!=object(c,"estates").end();++it){auto row=it.value();row["active"]=active(c,it.key());row["effective_loyalty"]=loyalty(row,it.key(),rules);row["loyalty_equilibrium"]=std::clamp(loyalty_equilibrium(row,it.key(),rules)+num(row,"loyalty_equilibrium_modifier"),0.,100.);domestic[it.key()]=row;}
    for(auto it=object(c,"foreign_estates").begin();it!=object(c,"foreign_estates").end();++it){auto row=it.value();row["active"]=active_foreign(c,row);row["effective_loyalty"]=loyalty(row,str(row,"type",""),rules);row["loyalty_equilibrium"]=std::clamp(loyalty_equilibrium(row,str(row,"type",""),rules)+num(row,"loyalty_equilibrium_modifier"),0.,100.);foreign[it.key()]=row;}
    for(auto it=object(object(world,"nation"),"projects").begin();it!=object(object(world,"nation"),"projects").end();++it)if(owner(it.value())==tag)projects[it.key()]=it.value();
    return {{"estates",domestic},{"foreign_estates",foreign},{"dormant_foreign_estates",object(c,"dormant_foreign_estates")},{"projects",projects},{"cultures",nation_culture_shares(world,tag)},
        {"primary_religion",str(c,"primary_religion","")},{"religious_unity",num(c,"religious_unity",100.)},{"heretic_tolerance",num(c,"effective_heretic_tolerance",-5.)},{"heathen_tolerance",num(c,"effective_heathen_tolerance",-5.)},{"authority",num(c,"effective_authority",100.)},{"primary_culture",str(c,"primary_culture","")},{"culture_acceptance",object(c,"culture_acceptance")},
        {"disloyalty_unrest",disloyalty(c,rules)},{"subject",object(object(object(world,"nation"),"subjects"),tag)},{"liberty_desire",nation_liberty_desire(world,tag)},
        {"rebellions",rebellions},{"leaders",leaders},
        {"assignments",assignments},{"tradition",num(c,"tradition")}};
}
} // namespace wc
