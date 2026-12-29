#pragma once
#include "world_systems.hpp"
#include "military.hpp"
#include "frontier.hpp"
#include "advisor_types.hpp"
#include <set>
#include <cctype>
#include <functional>

namespace wc::people {
using systems::json;using systems::obj;using systems::num;using systems::text;
inline const json& rules(const json& w){return obj(obj(w,"country_rules"),"people");}
inline int year(const json& w){return static_cast<int>(num(obj(w,"date"),"year",num(w,"start_year",1400)));}
inline int age(const json& w,const json& p){int value=year(w)-static_cast<int>(num(p,"birth_year",year(w)));const auto& date=obj(w,"date");if(num(date,"month",1)<num(p,"birth_month",1)||(num(date,"month",1)==num(p,"birth_month",1)&&num(date,"day",1)<num(p,"birth_day",1)))--value;return std::max(0,value);}
inline double random(json& w){auto& model=w["people"];auto seed=model.value("rng_state",std::uint64_t(247123));if(!seed)seed=1;seed^=seed<<13;seed^=seed>>7;seed^=seed<<17;model["rng_state"]=seed;return static_cast<double>(seed%1000000000ULL)/1000000000.;}
inline bool alive(const json& p){return p.value("alive",true);}
inline double death_chance(const json& w,const json& p){for(const auto& band:rules(w).at("mortality_bands"))if(age(w,p)<=num(band,"max_age"))return num(band,"chance");return .05;}
inline void add(json& array,const std::string& id){if(!array.is_array())array=json::array();if(!id.empty()&&std::find(array.begin(),array.end(),id)==array.end())array.push_back(id);}

inline std::string plain_name(std::string name){
    auto cut=name.find(" (");if(cut!=std::string::npos)name.resize(cut);
    cut=name.find(" [");if(cut!=std::string::npos)name.resize(cut);
    while(!name.empty()&&std::isspace(static_cast<unsigned char>(name.back())))name.pop_back();
    return name;
}
inline std::string name_pool(const json& w,const std::string& tag){
    if(ming::realm(w,tag))return "chinese";
    auto culture=text(obj(obj(w,"countries"),tag),"primary_culture");
    std::transform(culture.begin(),culture.end(),culture.begin(),[](unsigned char c){return char(std::tolower(c));});
    for(const auto& [key,value]:obj(rules(w),"name_aliases").items())if(culture.find(key)!=std::string::npos)return value.get<std::string>();
    return text(w,"id")=="japan_1400"?"japanese":"default";
}
inline std::string generated_name(json& w,const std::string& tag){
    const auto& country=obj(obj(w,"countries"),tag);
    if(frontier::member(country))return frontier::given(country,static_cast<unsigned>(random(w)*8));
    const auto& pool=military_detail::array(obj(rules(w),"name_pools"),name_pool(w,tag));
    if(pool.is_array()&&!pool.empty())return pool[std::min(pool.size()-1,static_cast<std::size_t>(random(w)*pool.size()))].get<std::string>();
    return "Aran";
}

inline std::string service_name(json& w,const std::string& tag,const std::string& role){
    const auto key=std::to_string(w["people"].value("next_id",1))+tag+role;
    unsigned n=2166136261u;for(unsigned char ch:key)n=(n^ch)*16777619u;
    const auto& country=obj(obj(w,"countries"),tag);
    if(frontier::member(country))return frontier::given(country,n);
    static const char* names[]={"Masayuki","Yoshitada","Nobumori","Tadayoshi","Yasuhisa","Mitsunori","Sadakatsu","Toshimitsu","Yorimasa","Harunobu","Takayasu","Morikazu"};
    if(text(w,"id")=="japan_1400" && tag!="JJOS" && !ming::realm(w,tag))return names[n%12];
    const auto& culture_names=military_detail::array(obj(rules(w),"name_pools"),name_pool(w,tag));if(!culture_names.empty())return culture_names[n%culture_names.size()].get<std::string>();return "Aran";
}
inline std::string service_family(json& w,const std::string& tag){
    const auto& country=obj(obj(w,"countries"),tag);
    if(frontier::member(country))return frontier::family(country,static_cast<unsigned>(random(w)*8));
    if(ming::realm(w,tag))return ming::family(static_cast<unsigned>(random(w)*12));
    if(tag=="JJOS"){
        static constexpr const char* houses[]={"Han","Sim","Choe","Min","Kim","Jeong","Yun","Pak","Seo","Jo","Kwon","Kang"};
        return houses[static_cast<unsigned>(random(w)*12)%12];
    }
    std::set<std::string> ruling;
    for(const auto& c:obj(w,"countries")){const auto id=text(obj(c,"household_people"),"ruler");const auto& p=obj(obj(w["people"],"records"),id);if(!c.value("eliminated",false)&&alive(p))ruling.insert(text(p,"dynasty"));}
    for(const auto& p:obj(w["people"],"records"))if(alive(p))for(const auto& role:military_detail::array(p,"roles"))if(role=="emperor")ruling.insert(text(p,"dynasty"));
    std::vector<std::string> choices;
    for(const auto& p:obj(w["people"],"records")){const auto family=text(p,"dynasty");if(!family.empty()&&!ruling.count(family)&&family.find("Generated")==std::string::npos&&family.find("Service family")==std::string::npos)choices.push_back(family);}
    if(text(w,"id")=="japan_1400")for(const auto* family:{"Nitta","Kusunoki","Wakiya","Yuki","Haga","Obata","Nagano","Makino","Omura","Amago","Yura","Sanada"})if(!ruling.count(family))choices.push_back(family);
    if(choices.empty())return "House "+service_name(w,tag,"general");
    std::sort(choices.begin(),choices.end());choices.erase(std::unique(choices.begin(),choices.end()),choices.end());return choices[std::min(choices.size()-1,static_cast<std::size_t>(random(w)*choices.size()))];
}
inline std::string create(json& w,const std::string& tag,const std::string& name,const std::string& role,int birth,const std::string& dynasty,const std::string& sex="male"){
    auto& m=w["people"];const auto id="person-"+std::to_string(m["next_id"].get<int>());m["next_id"]=m["next_id"].get<int>()+1;
    json skills=json::object();for(const auto key:{"administrative","diplomatic","military"})skills[key]=std::min(6,static_cast<int>(random(w)*7));
    m["records"][id]={{"id",id},{"name",name},{"country",tag},{"branch",tag},{"roles",json::array({role})},{"birth_year",birth},{"birth_month",1},{"birth_day",1},{"birth_precision","estimated"},{"alive",true},{"dynasty",dynasty},{"sex",sex},{"parents",json::array()},{"partner",""},{"skills",skills},{"provenance","generated"},{"legitimacy",100.0}};
    auto& person=m["records"][id];
    const auto title=role+" ";
    if(name.empty()||name.rfind(title,0)==0||name.rfind("General ",0)==0)person["name"]=(role=="agent"?"":dynasty+" ")+service_name(w,tag,role);
    if(role=="agent"){person["dynasty"]="";person["name"]=service_name(w,tag,"agent");}
    static const char* ambitions[]={"Preserve the family line","Earn renown in service","Protect the household","Build a lasting legacy"};
    person["life_goal"]=ambitions[(m["next_id"].get<int>()-1)%4];
    person["retainers"]=json::array();person["traits"]=json::array();
    return id;
}
inline void authored(json& w,const std::string& id,std::set<std::string>& loading){
    auto& records=w["people"]["records"];if(records.contains(id))return;
    const auto& catalog=obj(rules(w),"persons");if(!catalog.contains(id)||!loading.insert(id).second)throw std::invalid_argument("Missing/cyclic authored family reference.");
    const auto& spec=catalog[id];for(const auto& parent:spec.at("parents"))authored(w,parent.get<std::string>(),loading);
    const auto generated=create(w,"",spec.at("name"),"relative",spec.at("birth_year"),spec.at("dynasty"),text(spec,"sex","male"));auto row=records[generated];records.erase(generated);for(const auto& field:spec.items())row[field.key()]=field.value();row["id"]=id;records[id]=row;loading.erase(id);
    const auto partner=text(spec,"partner");if(!partner.empty()&&!records.contains(partner))authored(w,partner,loading);
}
inline bool collective(std::string name){
    std::transform(name.begin(),name.end(),name.begin(),[](unsigned char c){return char(std::tolower(c));});
    if(name.empty())return true;
    for(const auto key:{"unknown","court","rulers","diet","republic","signoria","boyars","communities","kingdom","sultanate","confederacy","tradition","era","and","leadership","community leaders","acting steward","reconstructed","representative","representatives","successor of","child of","dynastic spouse","consort of","counsellor"}){
        std::size_t offset=0;const std::string term=key;
        while((offset=name.find(term,offset))!=std::string::npos){const auto end=offset+term.size();if((!offset||!std::isalnum(static_cast<unsigned char>(name[offset-1])))&&(end==name.size()||!std::isalnum(static_cast<unsigned char>(name[end]))))return true;offset=end;}
    }return name.find(" / ")!=std::string::npos;
}
inline void sync_households(json& w){for(auto& c:w["countries"]){if(!c.contains("household_people"))continue;const auto& ids=obj(c,"household_people");for(const auto key:{"ruler","heir","consort"}){const auto id=text(ids,key);c["household"][key]=obj(w["people"],"records").contains(id)?text(w["people"]["records"][id],"name"):"None recorded";}}}
inline void ensure_active(json& w){
    std::set<std::string> active;for(const auto& p:obj(w,"provinces"))if(p.value("habitable",false)&&!p.value("water",false)&&text(p,"owner")!="Neutral")active.insert(text(p,"owner"));
    const auto& catalog=obj(rules(w),"courts");bool created=false;
    for(const auto& tag:active){auto& c=w["countries"][tag];if(c.contains("court_people"))continue;created=true;c["court_people"]=json::array();c["household_people"]={{"ruler",""},{"heir",""},{"consort",""}};
        if(catalog.contains(tag)){std::set<std::string> loading;const auto& spec=catalog[tag];for(const auto role:{"ruler","heir","consort"}){const auto id=text(spec,role);if(id.empty())continue;authored(w,id,loading);c["household_people"][role]=id;add(c["court_people"],id);auto& p=w["people"]["records"][id];add(p["roles"],role);if(text(p,"country").empty())p["country"]=tag;if(text(p,"branch").empty())p["branch"]=tag;}
            for(const auto& id:spec.at("members")){authored(w,id.get<std::string>(),loading);add(c["court_people"],id);}
        }else{
            auto name=text(c,"starting_ruler",text(obj(c,"household"),"ruler"));const bool reconstructed=collective(name)||name.find("TODO")!=std::string::npos;
            name=plain_name(name);if(reconstructed)name=generated_name(w,tag);
            const bool jianwen=ming::member(c)&&tag==ming::throne&&year(w)==1400;
            const auto dynasty=frontier::external(c)?text(c,"dynasty",jianwen?"Zhu":tag):"Local house of "+text(c,"short_name",tag);
            const bool tran_child=frontier::member(c)&&tag=="VDAI"&&year(w)==1400;
            const auto id=create(w,tag,name,"ruler",jianwen?1377:tran_child?1396:year(w)-(reconstructed?25+static_cast<int>(random(w)*30):35),dynasty);
            if(jianwen){auto& birth=w["people"]["records"][id];birth["birth_month"]=12;birth["birth_day"]=5;}
            auto& p=w["people"]["records"][id];p["provenance"]=reconstructed?"generated":"imported_scenario_unverified";p["source"]=reconstructed?"Reconstructed court representative":"Existing scenario starting_ruler; not independently verified";
            c["household_people"]["ruler"]=id;add(c["court_people"],id);
            const std::set<std::string> nonhereditary={"PAPA","TEUT","TRIE","COLO","MUNS","SALZ","VENE","GENO","FLOR","SWIZ","NOVG","NURN"};
            if(!tran_child&&!nonhereditary.count(tag)){const auto mate=create(w,tag,"Reconstructed consort of "+text(c,"short_name",tag),"consort",year(w)-30,"Reconstructed family of "+tag,"female");
                w["people"]["records"][mate]["partner"]=id;w["people"]["records"][id]["partner"]=mate;c["household_people"]["consort"]=mate;add(c["court_people"],mate);}
            // Reconstructed spouses remain explicitly generated, not historical claims.
        }
        const auto ruler=text(c["household_people"],"ruler");c["dynasty"]=text(w["people"]["records"][ruler],"dynasty");
        for(const auto office:{"administrative","diplomatic","military"}){const auto id=create(w,tag,text(c,"short_name",tag)+" "+office+" counsellor","advisor",year(w)-30-static_cast<int>(random(w)*20),"Generated "+std::string(office)+" family of "+tag);w["people"]["records"][id]["office"]=office;w["people"]["records"][id]["advisor_trait"]=advisor_types::names()[std::min(5,int(random(w)*6))];add(c["court_people"],id);}
    }
    if(created)sync_households(w);
}
inline void general_details(json& w,const std::string& leader){
 auto& g=w["nation"]["leaders"][leader];const auto id=text(g,"person_id");if(id.empty()||!obj(obj(w,"people"),"records").contains(id)||g.contains("service_talent"))return;
 auto& p=w["people"]["records"][id];static const char* personalities[]={"bold","patient","cautious","resolute"};static const char* talents[]={"marksman","shock_specialist","pathfinder","besieger"};static const char* stats[]={"fire","shock","maneuver","siege"};
 const int personality=int(random(w)*4)%4,talent=int(random(w)*4)%4;g["service_talent"]=talents[talent];p["personality"]=personalities[personality];p["talent"]=talents[talent];
 add(p["traits"],personalities[personality]);add(p["traits"],talents[talent]);g["skills"][stats[talent]]=std::min(6,int(num(obj(g,"skills"),stats[talent]))+1);p["combat_skills"]=g["skills"];
 for(const auto& [army,general]:obj(obj(w,"nation"),"assignments").items())if(general==leader&&obj(obj(w,"military"),"armies").contains(army))w["military"]["armies"][army]["leader_skills"]=g["skills"];
}
inline void link_general(json& w,const std::string& leader){
    if(!w.contains("people"))return;auto& g=w["nation"]["leaders"][leader];if(g.contains("person_id")){general_details(w,leader);return;}const auto tag=text(g,"owner");
    const auto family=service_family(w,tag);const auto id=create(w,tag,family+" "+service_name(w,tag,"general"),"general",year(w)-25-static_cast<int>(random(w)*25)-static_cast<int>(std::max(0.,num(w,"day")-num(g,"hired_day",num(w,"day")))/365.2425),family);g["name"]=w["people"]["records"][id]["name"];g["person_id"]=id;w["people"]["records"][id]["leader_id"]=leader;w["people"]["records"][id]["combat_skills"]=obj(g,"skills");add(w["countries"][tag]["court_people"],id);general_details(w,leader);
}
inline void validate(const json& w){
    const auto& model=obj(w,"people");if(model.value("version",0)!=1||!model.contains("records")||!model["records"].is_object()||!model.contains("rng_state")||!model["rng_state"].is_number_unsigned()||!model.contains("next_id")||!model["next_id"].is_number_integer()||model["next_id"].get<int>()<1)throw std::invalid_argument("Invalid saved person model.");
    if(!model.contains("last_month")||!model["last_month"].is_number_integer()||model["last_month"].get<int>() < -1)throw std::invalid_argument("Invalid person monthly receipt.");
    const auto& records=model["records"];for(const auto& item:records.items()){const auto& p=item.value();if(item.key().rfind("person-",0)==0&&std::stoll(item.key().substr(7))>=model["next_id"].get<int>())throw std::invalid_argument("Person sequence would reuse an ID.");if(!p.is_object()||text(p,"id")!=item.key()||!p.contains("alive")||!p["alive"].is_boolean()||!p.contains("parents")||!p["parents"].is_array()||!p.contains("roles")||!p["roles"].is_array()||!p.contains("birth_year")||!p["birth_year"].is_number_integer()||num(p,"birth_year")>year(w)||num(p,"birth_month",1)<1||num(p,"birth_month",1)>12||num(p,"birth_day",1)<1||num(p,"birth_day",1)>31)throw std::invalid_argument("Invalid saved person.");
        if(p.contains("legitimacy")&&(!p["legitimacy"].is_number()||!std::isfinite(num(p,"legitimacy"))||num(p,"legitimacy")<0||num(p,"legitimacy")>100))throw std::invalid_argument("Person legitimacy must be 0..100.");
        for(const auto key:{"administrative","diplomatic","military"})if(!obj(p,"skills").contains(key)||!p["skills"][key].is_number_integer()||num(p["skills"],key)<0||num(p["skills"],key)>6)throw std::invalid_argument("Person skills must be integers 0..6.");
        for(const auto& parent:p["parents"])if(!parent.is_string()||!records.contains(parent.get<std::string>())||parent==item.key()||num(records[parent.get<std::string>()],"birth_year")>=num(p,"birth_year"))throw std::invalid_argument("Invalid person ancestry.");
        const auto spouse=text(p,"partner");if(!spouse.empty()&&(!records.contains(spouse)||spouse==item.key()||text(records[spouse],"partner")!=item.key()))throw std::invalid_argument("Invalid spouse connection.");
    }
    for(const auto& c:obj(w,"countries")){for(const auto& id:obj(c,"household_people"))if(!id.is_string()||(!id.get<std::string>().empty()&&!records.contains(id.get<std::string>())))throw std::invalid_argument("Unknown household person.");if(c.contains("court_people"))for(const auto& id:c["court_people"])if(!id.is_string()||!records.contains(id.get<std::string>()))throw std::invalid_argument("Unknown court person.");}
}
inline void notify(json& w,const std::string& tag,const std::string& message);
#include "japan_house.inc.hpp"
inline void personal_details(json& w){
    for(auto& [id,p]:w["people"]["records"].items()){
        if(!p.contains("life_goal")){static const char* goals[]={"Preserve the family line","Earn renown in service","Protect the household","Build a lasting legacy"};unsigned hash=0;for(unsigned char ch:id)hash=hash*31+ch;p["life_goal"]=goals[hash%4];}
        if(!p.contains("retainers"))p["retainers"]=json::array();
        if(!p.contains("traits"))p["traits"]=json::array();
        bool agent=false,general=false;for(const auto& role:p["roles"]){agent|=role=="agent";general|=role=="general";}
        const auto prior_name=text(p,"name");auto name=plain_name(prior_name);
        if(name!=prior_name){p["name_notes"]=prior_name;p["name"]=name;}
        if(collective(name)||name.find("TODO")!=std::string::npos){if(!p.contains("name_notes"))p["name_notes"]=prior_name;p["name"]=generated_name(w,text(p,"country"));p["provenance"]="generated";}
        if(agent){p["dynasty"]="";if(name.rfind("merchant ",0)==0||name.rfind("adventurer ",0)==0||name.rfind("priest ",0)==0||name.rfind("agent ",0)==0)p["name"]=service_name(w,text(p,"country"),"agent");}
        if(general&&name.rfind("General ",0)==0){const auto family=service_family(w,text(p,"country"));p["dynasty"]=family;p["name"]=family+" "+service_name(w,text(p,"country"),"general");const auto leader=text(p,"leader_id");if(obj(w["nation"],"leaders").contains(leader))w["nation"]["leaders"][leader]["name"]=p["name"];}
    }
}
inline void initialize(json& w){
    const bool upgrade=!w.contains("people");if(upgrade)w["people"]={{"version",1},{"next_id",1},{"rng_state",std::uint64_t(247123)+static_cast<std::uint64_t>(num(w,"person_seed"))},{"last_month",-1},{"records",json::object()}};else validate(w);
    house::validate_clans(w);ensure_active(w);house::setup(w);std::vector<std::string> leaders;for(const auto& g:obj(obj(w,"nation"),"leaders").items())leaders.push_back(g.key());for(const auto& g:leaders)link_general(w,g);for(auto& person:w["people"]["records"])if(!person.contains("legitimacy"))person["legitimacy"]=100.0;sync_households(w);
    personal_details(w);sync_households(w);
    for(auto& c:w["countries"])if(c.contains("starting_ruler"))c["starting_ruler"]=plain_name(text(c,"starting_ruler"));
    if(upgrade)w["log"].push_back("The ruling households and their family records have been assembled.");
}
inline void notify(json& w,const std::string& tag,const std::string& message){if(tag==text(w,"player_tag")){w["log"].push_back(message);if(w["log"].size()>150)w["log"].erase(w["log"].begin());}}
inline void kill(json& w,const std::string& id){auto& p=w["people"]["records"][id];if(!alive(p))return;p["alive"]=false;p["death_year"]=year(w);p["death_day"]=w.at("day");p["age_at_death"]=age(w,p);notify(w,text(p,"country"),text(p,"name")+" has died.");
    const auto leader=text(p,"leader_id");if(!leader.empty()&&obj(obj(w,"nation"),"leaders").contains(leader)){if(house::japan(w))military_detail::japan_command::on_death(w,leader);w["nation"]["leaders"][leader]["retired"]=true;auto& assignments=w["nation"]["assignments"];for(auto it=assignments.begin();it!=assignments.end();)if(it.value()==leader){if(obj(obj(w,"military"),"armies").contains(it.key())){auto& a=w["military"]["armies"][it.key()];a.erase("general_id");a["leader_skills"]={{"fire",0},{"shock",0},{"maneuver",0},{"siege",0}};}it=assignments.erase(it);}else ++it;}
}
inline bool christian_monarchy(const json& w,const std::string& tag){const auto& c=obj(obj(w,"countries"),tag);return text(c,"government_type")=="monarchy"&&systems::family(w,text(c,"primary_religion"))=="Christian";}
inline std::string royal_marriage_block(const json& w,const std::string& tag,const std::string& other){
    if(other!="local"&&!diplomatic_knows(w,tag,other))return unknown_diplomatic_target;
    if(house::japan(w))return house::marriage_block(w,tag,other);
    const auto& countries=obj(w,"countries");const auto& contracts=obj(obj(w,"nation"),"subjects");
    if(tag==other||!countries.contains(tag)||!countries.contains(other)||!christian_monarchy(w,tag)||!christian_monarchy(w,other)||military_detail::capital(w,tag).empty()||military_detail::capital(w,other).empty())return "Royal marriages require two active Christian monarchies.";
    if(contracts.contains(tag)||contracts.contains(other)||military_detail::war(w,tag,other))return "Royal marriages require independent countries at peace with each other.";
    const auto& records=obj(obj(w,"people"),"records");const auto ruler=text(obj(countries[tag],"household_people"),"ruler");if(!records.contains(ruler)||!alive(records[ruler])||age(w,records[ruler])<18)return "The requesting ruler must be a living adult.";
    const auto spouse=text(records[ruler],"partner");if(!spouse.empty()&&records.contains(spouse)&&alive(records[spouse]))return "The ruler already has a consort.";
    if(systems::num(military_detail::relation(w,tag,other),"opinion")<num(obj(obj(w,"country_rules"),"royal_marriage"),"minimum_opinion",0))return "Relations are too poor for a royal marriage.";
    const double cost=state_finance::power(w,tag,num(obj(obj(w,"country_rules"),"royal_marriage"),"prestige_cost",5));if(num(countries[tag],"prestige")<cost)return "Insufficient prestige.";
    return "";
}
inline json royal_marriage(json& w,const std::string& tag,const std::string& other){
    if(house::japan(w))return house::wed(w,tag,other);
    const auto reason=royal_marriage_block(w,tag,other);if(!reason.empty())return systems::result(false,reason);
    auto& records=w["people"]["records"];auto& c=w["countries"][tag];auto& target=w["countries"][other];const auto ruler=text(c["household_people"],"ruler"),kin=text(target["household_people"],"ruler");const auto sex=text(records[ruler],"sex")=="female"?"male":"female";std::string spouse;
    for(const auto& id:target["court_people"]){const auto& p=records[id.get<std::string>()];const auto partner=text(p,"partner");if(alive(p)&&text(p,"sex")==sex&&age(w,p)>=18&&age(w,p)<=50&&(partner.empty()||!alive(records[partner]))&&text(p,"dynasty")==text(target,"dynasty")&&id!=kin){bool close=false;for(const auto& parent:p["parents"])if(parent==ruler)close=true;for(const auto& parent:records[ruler]["parents"])if(parent==id||std::find(p["parents"].begin(),p["parents"].end(),parent)!=p["parents"].end())close=true;if(!close){spouse=id.get<std::string>();break;}}}
    if(spouse.empty()){spouse=create(w,other,"Dynastic spouse of "+text(target,"short_name",other),"relative",year(w)-std::clamp(age(w,records[ruler])-4,18,35),text(target,"dynasty"),sex);records[spouse]["source"]="Simulated distant dynastic courtier created for royal marriage; not an authored historical person.";records[spouse]["branch"]=other;add(target["court_people"],spouse);}
    auto pair=[&](const std::string& id,const std::string& next){auto& p=records[id];const auto former=text(p,"partner");if(!former.empty()){add(p["previous_partners"],former);add(records[former]["previous_partners"],id);records[former]["partner"]="";}p["partner"]=next;};pair(ruler,spouse);pair(spouse,ruler);
    add(records[spouse]["roles"],"consort");add(c["court_people"],spouse);c["household_people"]["consort"]=spouse;
    const auto key=military_detail::pair(tag,other);w["royal_marriages"][key]={{"parties",json::array({tag,other})},{"persons",json::array({ruler,spouse})},{"since_day",w["day"]}};
    systems::reputation(w,tag,-state_finance::power(w,tag,num(obj(obj(w,"country_rules"),"royal_marriage"),"prestige_cost",5)),0);sync_households(w);notify(w,tag,"Royal marriage with "+text(target,"name",other)+" concluded.");return systems::result(true,"Royal marriage concluded.");
}
inline bool inherit_union(json& w,const std::string& junior,const std::string& deceased){
    if(!christian_monarchy(w,junior)||military_detail::capital(w,junior).empty()||obj(obj(w,"nation"),"subjects").contains(junior))return false;
    const auto& records=w["people"]["records"];const auto house=text(records[deceased],"dynasty");std::string senior;double best=-1e30;
    for(const auto& item:w["countries"].items()){const auto& tag=item.key();const auto ruler=text(obj(item.value(),"household_people"),"ruler");if(tag==junior||!christian_monarchy(w,tag)||military_detail::capital(w,tag).empty()||obj(obj(w,"nation"),"subjects").contains(tag)||military_detail::war(w,tag,junior)||!records.contains(ruler)||ruler==deceased||!alive(records[ruler])||text(records[ruler],"dynasty")!=house||text(records[ruler],"branch",tag)==text(records[deceased],"branch",junior))continue;double score=num(item.value(),"prestige")+military_detail::strength(w,tag);if(score>best){best=score;senior=tag;}}
    if(senior.empty())return false;auto& c=w["countries"][junior];w["nation"]["subjects"][junior]={{"overlord",senior},{"kind","personal_union"},{"since_day",w["day"]},{"dynasty",house},{"succession_person",deceased}};c["overlord"]=senior;c["subject_kind"]="personal_union";
    notify(w,junior,"The crown entered a personal union under "+text(w["countries"][senior],"name",senior)+".");notify(w,senior,"Inherited the crown of "+text(c,"name",junior)+" in personal union.");return true;
}
inline void sync_unions(json& w){for(const auto& item:obj(obj(w,"nation"),"subjects").items())if(text(item.value(),"kind")=="personal_union"){
    const auto senior=text(item.value(),"overlord");if(!w["countries"].contains(senior))continue;auto& c=w["countries"][item.key()];const auto& lord=w["countries"][senior];c["household_people"]=lord["household_people"];c["dynasty"]=lord["dynasty"];for(const auto& id:c["household_people"])if(id.is_string()&&!id.get<std::string>().empty())add(c["court_people"],id.get<std::string>());
}}
inline void succession(json& w){auto& records=w["people"]["records"];for(auto& entry:w["countries"].items()){auto& c=entry.value();if(!c.contains("household_people")||text(obj(obj(obj(w,"nation"),"subjects"),entry.key()),"kind")=="personal_union")continue;auto& household=c["household_people"];
    for(const auto role:{"heir","consort"}){const auto id=text(household,role);if(!id.empty()&&!alive(records[id]))household[role]="";}
    const auto prior=text(household,"ruler");if(!prior.empty()&&text(household,"heir").empty()){std::string chosen;for(const auto& id:c["court_people"]){const auto& candidate=records[id.get<std::string>()];if(!alive(candidate))continue;for(const auto& parent:candidate["parents"])if(parent==prior&&(chosen.empty()||num(candidate,"birth_year")<num(records[chosen],"birth_year")))chosen=id;}household["heir"]=chosen;}if(!prior.empty()&&alive(records[prior])){if(text(household,"heir").empty()){std::string chosen;for(const auto& id:c["court_people"]){const auto& candidate=records[id.get<std::string>()];if(!alive(candidate))continue;for(const auto& parent:candidate["parents"])if(parent==prior&&(chosen.empty()||num(candidate,"birth_year")<num(records[chosen],"birth_year")))chosen=id;}household["heir"]=chosen;}continue;}
    if(!prior.empty()&&text(household,"heir").empty()&&inherit_union(w,entry.key(),prior))continue;
    auto next=text(household,"heir");if(next.empty()){for(const auto& id:c["court_people"]){const auto& p=records[id.get<std::string>()];if(alive(p)&&text(p,"dynasty")==text(c,"dynasty")&&id!=prior){next=id;break;}}}
    if(next.empty()){next=create(w,entry.key(),"Successor of "+text(c,"short_name",entry.key()),"ruler",year(w)-30,text(c,"dynasty","New house"));add(c["court_people"],next);}
    household["ruler"]=next;household["heir"]="";for(auto it=records[next]["roles"].begin();it!=records[next]["roles"].end();)if(*it=="heir")it=records[next]["roles"].erase(it);else++it;const auto spouse=text(records[next],"partner");household["consort"]=!spouse.empty()&&alive(records[spouse])?spouse:"";add(records[next]["roles"],"ruler");c["dynasty"]=records[next]["dynasty"];notify(w,entry.key(),text(records[next],"name")+" succeeded as ruler.");
}sync_unions(w);}
inline void marriages(json& w){
    const std::set<std::string> celibate={"PAPA","TEUT","TRIE","COLO","MUNS","SALZ","VENE","GENO","FLOR","SWIZ","NOVG","NURN"};
    auto& records=w["people"]["records"];for(auto& item:w["countries"].items()){auto& c=item.value();const auto ruler=text(obj(c,"household_people"),"ruler");if(christian_monarchy(w,item.key())||celibate.count(item.key())||ruler.empty()||!records.contains(ruler)||!alive(records[ruler])||age(w,records[ruler])<18||age(w,records[ruler])>60)continue;
        auto& p=records[ruler];const auto former=text(p,"partner");if(!former.empty()&&alive(records[former]))continue;
        if(!former.empty()){add(p["previous_partners"],former);add(records[former]["previous_partners"],ruler);records[former]["partner"]="";}
        const auto mate=create(w,item.key(),"Spouse of "+text(p,"name"),"consort",year(w)-std::clamp(age(w,p)-4,18,40),"Generated family of "+item.key(),text(p,"sex")=="female"?"male":"female");p["partner"]=mate;records[mate]["partner"]=ruler;c["household_people"]["consort"]=mate;add(c["court_people"],mate);
    }
}
inline void month(json& w,int index){
    if(num(obj(w,"people"),"last_month",-1)>=index)return;if(num(w,"day")==1){w["people"]["last_month"]=index;return;}ensure_active(w);w["people"]["last_month"]=index;auto& records=w["people"]["records"];std::vector<std::string> roster;for(const auto& p:records.items())if(alive(p.value()))roster.push_back(p.key());
    for(const auto& id:roster)if(random(w)<death_chance(w,records[id]))kill(w,id);
    if(house::japan(w)){house::tick(w,index);return;}
    for(const auto& id:roster){auto& mother=records[id];if(!alive(mother)||text(mother,"sex")!="female"||age(w,mother)<18||age(w,mother)>45||index<num(mother,"last_birth_month",-1000)+num(rules(w),"birth_cooldown_months",12))continue;
        const auto father_id=text(mother,"partner");if(father_id.empty()||!records.contains(father_id))continue;const auto& father=records[father_id];if(!alive(father)||age(w,father)<18||age(w,father)>70||text(father,"sex")!="male")continue;if(random(w)>=num(rules(w),"monthly_birth_chance",.02))continue;
        const auto tag=text(father,"country",text(mother,"country"));const auto child=create(w,tag,"Child of "+text(father,"name")+" "+std::to_string(w["people"]["next_id"].get<int>()),"child",year(w),text(father,"dynasty"),random(w)<.5?"female":"male");auto& baby=records[child];baby["parents"]=json::array({father_id,id});baby["birth_month"]=num(obj(w,"date"),"month",1);baby["birth_day"]=num(obj(w,"date"),"day",1);baby["birth_precision"]="day";mother["last_birth_month"]=index;
        for(auto& c:w["countries"].items())if(c.value().contains("court_people")&&(text(obj(c.value(),"household_people"),"ruler")==father_id||text(obj(c.value(),"household_people"),"ruler")==id)){add(c.value()["court_people"],child);if(text(obj(c.value(),"household_people"),"heir").empty())c.value()["household_people"]["heir"]=child;notify(w,c.key(),text(baby,"name")+" was born.");}
    }
    succession(w);marriages(w);sync_households(w);
}
inline json view_person(const json& w,const json& p){auto out=p;out["name"]=plain_name(text(p,"name"));out["age"]=alive(p)?age(w,p):static_cast<int>(num(p,"age_at_death",num(p,"death_year",year(w))-num(p,"birth_year",year(w))));if(obj(w,"developer").value("show_person_chances",false)){out["monthly_death_chance"]=alive(p)?death_chance(w,p):0.;}return out;}
inline json court_view(const json& w,const std::string& tag){json rows=json::object();const auto& c=obj(obj(w,"countries"),tag);if(c.contains("court_people"))for(const auto& id:c["court_people"])rows[id.get<std::string>()]=view_person(w,w["people"]["records"][id.get<std::string>()]);return {{"ok",true},{"country",tag},{"household",obj(c,"household_people")},{"dynasty",text(c,"dynasty")},{"persons",rows},{"show_chances",obj(w,"developer").value("show_person_chances",false)}};}
inline json dynasty_view(const json& w,const std::string& name){std::set<std::string> included;const auto& records=w["people"]["records"];for(const auto& p:records.items())if(text(p.value(),"dynasty")==name)included.insert(p.key());auto roots=included;for(const auto& id:roots){const auto& p=records[id];const auto spouse=text(p,"partner");if(!spouse.empty())included.insert(spouse);for(const auto& parent:p["parents"])included.insert(parent.get<std::string>());if(p.contains("previous_partners"))for(const auto& partner:p["previous_partners"])included.insert(partner.get<std::string>());}
    if(house::japan(w)){
        for(const auto& [id,p]:records.items()){
            const auto adopted=text(p,"adopted_by");
            if(roots.count(id) && records.contains(adopted))included.insert(adopted);
            if(roots.count(adopted))included.insert(id);
            for(const auto& parent:p.at("parents"))if(roots.count(parent.get<std::string>()))included.insert(id);
        }
    }
    json rows=json::object();for(const auto& id:included)rows[id]=view_person(w,records[id]);return {{"ok",true},{"dynasty",name},{"persons",rows}};
}
// The candidate pool is distinct from the three paid Council appointments.
// Derive it from existing court identities: old larger pools remain dismissible.
inline json advisor_candidates(const json& w,const std::string& tag){
 json out=json::array();const auto& c=obj(obj(w,"countries"),tag);const auto& rs=obj(obj(w,"people"),"records");const auto& employed=military_detail::array(c,"employed_advisors");
 for(const auto& raw:military_detail::array(c,"court_people")){if(!raw.is_string())continue;const auto id=raw.get<std::string>();const auto& p=obj(rs,id);const auto& roles=military_detail::array(p,"roles");if(p.empty()||!alive(p)||text(p,"country")!=tag||std::find(roles.begin(),roles.end(),"advisor")==roles.end()||std::find(employed.begin(),employed.end(),id)!=employed.end())continue;out.push_back(id);}
 return out;
}
inline json hire(json& w,const std::string& tag,const std::string& role){if(role!="advisor"&&role!="admiral")return systems::result(false,"Choose advisor or admiral.");auto& c=w["countries"][tag];if(role=="advisor"&&advisor_candidates(w,tag).size()>=3)return systems::result(false,"Advisor candidate pool is full (3 maximum). Employ or release a candidate first.");const double price=state_finance::price(w,tag,num(rules(w),role=="advisor"?"hire_advisor_cost":"hire_admiral_cost",role=="advisor"?25:50));if(num(c,"treasury")<price)return systems::result(false,"Insufficient treasury.");const auto family=service_family(w,tag);const auto id=create(w,tag,family+" "+service_name(w,tag,role),role,year(w)-25-static_cast<int>(random(w)*20),family);add(c["court_people"],id);c["treasury"]=state_finance::money(num(c,"treasury")-price);return {{"ok",true},{"message",role=="advisor"?"Advisor candidate added to the pool; employ separately to receive benefits.":"Court person hired."},{"person",id}};}
inline void ai(json& w,const std::string& tag){if(tag==text(w,"player_tag"))return;auto& c=w["countries"][tag];bool advisor=false;if(c.contains("court_people"))for(const auto& id:c["court_people"])if(alive(w["people"]["records"][id.get<std::string>()]))for(const auto& role:w["people"]["records"][id.get<std::string>()]["roles"])advisor|=role=="advisor";if(!advisor&&num(c,"treasury")>100)hire(w,tag,"advisor");
    if(!house::japan(w)&&christian_monarchy(w,tag)&&num(c,"prestige")>=10)for(const auto& other:w["countries"].items()){if(other.key()==text(w,"player_tag")||!royal_marriage_block(w,tag,other.key()).empty())continue;royal_marriage(w,tag,other.key());break;}}
} // namespace wc::people
