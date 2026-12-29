#pragma once
#include "nation.hpp"
#include "japan_population.hpp"

// Japan-only optional saved model. Market troops never exist in a field army;
// regiment provenance survives merge/split and is the contract's authority.
namespace wc::jp_service {
using systems::json;using systems::obj;using systems::num;using systems::text;
inline bool enabled(const json& w){return text(w,"id")=="japan_1400";}
inline void court_review(json& w);
inline int month(const json& w){return (int(num(obj(w,"date"),"year",1400))-1400)*12+int(num(obj(w,"date"),"month",1));}
inline const json& rules(const json& w){return obj(obj(w,"country_rules"),"ronin_court");}
inline bool owns(const json& w,const std::string& tag){const auto& c=obj(obj(w,"countries"),tag);const auto& seat=obj(obj(w,"provinces"),text(c,"capital"));if(military_detail::national_land(seat)&&text(seat,"owner")==tag)return true;for(const auto& p:obj(w,"provinces"))if(military_detail::national_land(p)&&text(p,"owner")==tag)return true;return false;}
inline std::string origin_name(const json& w,const std::string& tag){return text(obj(obj(w,"countries"),tag),"short_name",text(obj(obj(obj(w,"ronin_court"),"origins"),tag),"name",tag));}
inline void note(json& w,const std::string& line){w["log"].push_back(line);if(w["log"].size()>150)w["log"].erase(w["log"].begin());}
inline std::string family(const json& w,const std::string& origin){return text(obj(obj(obj(w,"ronin_court"),"origins"),origin),"dynasty",text(obj(obj(w,"countries"),origin),"dynasty",origin_name(w,origin)));}
inline int men(const json& company){int result=0;for(const auto& r:military_detail::array(company,"regiments"))result+=int(num(r,"men"));return result;}
inline std::string commander(json& w,const std::string& origin,bool cadet=false){
    const auto house=family(w,origin);std::string person;
    const auto ruler=text(obj(obj(obj(w,"countries"),origin),"household_people"),"ruler");
    const auto& records=w["people"]["records"];
    auto available=[&](const json& p){
        if(!people::alive(p)||people::age(w,p)<16)return false;
        const auto leader=text(p,"leader_id");if(leader.empty())return true;
        for(const auto& company:obj(obj(w,"ronin_court"),"companies"))if(text(company,"leader")==leader)return false;
        for(const auto& [army,g]:obj(obj(w,"nation"),"assignments").items())if(g==leader&&military_detail::live(obj(obj(obj(w,"military"),"armies"),army))&&num(obj(obj(obj(w,"military"),"armies"),army),"men")>0)return false;
        return true;
    };
    if(!cadet&&records.contains(ruler)&&available(records[ruler]))person=ruler;
    if(!cadet&&person.empty())for(const auto& [id,p]:records.items())if(text(p,"dynasty")==house&&available(p)){person=id;break;}
    if(person.empty()){
        person=people::create(w,origin,house+" "+people::house::given(origin+std::to_string(w["people"]["next_id"].get<int>()),false),"general",people::year(w)-28,house);
        w["people"]["records"][person]["source"]="Simulated cadet of the displaced family";
    }
    auto& p=w["people"]["records"][person];people::add(p["roles"],"general");
    auto leader=text(p,"leader_id");
    if(leader.empty()||!obj(obj(w,"nation"),"leaders").contains(leader)){
        const int next=w["nation"].value("next_leader",1);w["nation"]["next_leader"]=next+1;
        leader="general-"+std::string(std::max(0,5-int(std::to_string(next).size())),'0')+std::to_string(next);
        json skills;for(const auto key:{"fire","shock","maneuver","siege"})skills[key]=int(num(obj(p,"skills"),"military"))/2;
        w["nation"]["leaders"][leader]={{"owner",origin},{"name",text(p,"name")},{"skills",skills},{"person_id",person},{"hired_day",int(num(w,"day"))},{"until_day",1000000},{"retired",false}};
        p["leader_id"]=leader;military_detail::japan_command::init(w,leader);people::general_details(w,leader);
    }
    return leader;
}
inline std::string add_company(json& w,const std::string& origin,json regiments,const std::string& label="",bool mercenary=false){
    auto& model=w["ronin_court"];const int n=model["next_id"].get<int>();model["next_id"]=n+1;
    const auto id="ronin-"+std::to_string(n);
    for(auto& regiment:regiments)regiment["ronin_company"]=id;
    model["companies"][id]={{"id",id},{"origin",origin},{"family",family(w,origin)},{"name",label.empty()?origin_name(w,origin)+" retainers":label},{"leader",commander(w,origin,mercenary)},
        {"regiments",std::move(regiments)},{"employer",""},{"contract",""},{"deadline_month",-1},{"created_day",int(num(w,"day"))}};
    return id;
}
inline json infantry(json& w,int count){json regs=json::array();for(int i=0;i<count;++i){const int n=w["military"].value("next_regiment_id",1);w["military"]["next_regiment_id"]=n+1;regs.push_back({{"regiment_id","reg-"+std::to_string(n)},{"unit","infantry"},{"men",200},{"morale",1.},{"fortitude",1.}});}return regs;}
#include "mercenary_pool.inc.hpp"
inline void validate(const json& w){
    if(!enabled(w)||!w.contains("ronin_court"))return;
    const auto& m=w.at("ronin_court");
    if(!m.is_object()||m.value("version",0)!=1||!m.at("next_id").is_number_integer()||num(m,"next_id")<1||!m.at("companies").is_object()||!m.at("origins").is_object()||!m.at("court").is_object())throw std::invalid_argument("Invalid ronin/court model.");
    std::set<std::string> seen;
    for(const auto& [id,c]:m.at("companies").items()){
        if(text(c,"id")!=id||text(c,"origin").empty()||!c.at("regiments").is_array()||!c.at("deadline_month").is_number_integer()||!obj(obj(w,"nation"),"leaders").contains(text(c,"leader")))throw std::invalid_argument("Invalid ronin company.");
        if(id.rfind("ronin-",0)!=0||std::stoll(id.substr(6))>=m.at("next_id").get<int>())throw std::invalid_argument("Ronin sequence would reuse a company ID.");
        if(!obj(w,"countries").contains(text(c,"origin"))&&!m.at("origins").contains(text(c,"origin")))throw std::invalid_argument("Unknown ronin origin.");
        const auto contract=text(c,"contract");const auto employer=text(c,"employer");
        if((employer.empty()&&!contract.empty())||(!employer.empty()&&contract!="gold"&&contract!="promise"))throw std::invalid_argument("Invalid ronin contract.");
        if(!employer.empty()&&!obj(w,"countries").contains(employer))throw std::invalid_argument("Unknown ronin employer.");
        if(!employer.empty()&&!c.at("regiments").empty())throw std::invalid_argument("Hired ronin troops duplicated in market.");
        for(const auto& r:c.at("regiments")){const auto key=text(r,"regiment_id");if(key.empty()||!seen.insert(key).second||text(r,"ronin_company")!=id||!r.at("men").is_number_integer()||num(r,"men")<0||num(r,"men")>200)throw std::invalid_argument("Invalid ronin regiment.");}
    }
    for(const auto& a:obj(obj(w,"military"),"armies"))for(const auto& r:military_detail::array(a,"regiments"))if(seen.count(text(r,"regiment_id")))throw std::invalid_argument("Ronin regiment appears in market and army.");
    for(const auto& value:obj(m.at("court"),"support"))if(!value.is_number()||!std::isfinite(value.get<double>())||value.get<double>()<0||value.get<double>()>100)throw std::invalid_argument("Invalid imperial support.");
}
inline void initialize(json& w,bool new_campaign=false){
    if(!enabled(w))return;
    if(w.contains("ronin_court")){validate(w);court_review(w);initialize_mercenaries(w);return;}
    w["ronin_court"]={{"version",1},{"next_id",1},{"companies",json::object()},{"origins",json::object()},
        {"court",{{"support",json::object()},{"last_influence",json::object()}}}};
    // Existing campaigns initialize an empty market. Opening bands belong only
    // to new campaigns; loading never grants additional soldiers.
    if(new_campaign)for(const auto& spec:military_detail::array(rules(w),"starting_companies")){
        const auto tag=text(spec,"origin");w["ronin_court"]["origins"][tag]={{"name",text(spec,"name")},{"dynasty",text(spec,"dynasty")},{"cores",spec.value("cores",json::array())}};
        add_company(w,tag,infantry(w,int(num(spec,"regiments",2))),text(spec,"name")+" retainers");
    }
    court_review(w);initialize_mercenaries(w);
}
inline int relation(const json& w,const std::string& origin,const std::string& employer){
    const auto& c=obj(obj(obj(w,"ronin_court"),"companies"),origin);(void)c;
    if(obj(w,"countries").contains(origin))return military_detail::clan_opinion(w,origin,employer);
    return std::clamp(int(num(military_detail::relation(w,origin,employer),"opinion")), -200,200);
}
inline json quote(const json& w,const std::string& tag,const json& company){
    const auto origin=text(company,"origin");const int opinion=relation(w,origin,tag);
    const double multiplier=(1.+std::max(0,-opinion)*.04+std::max(0.,num(obj(obj(w,"countries"),tag),"infamy"))*.05);
    const double price=state_finance::money((men(company)/200.)*num(rules(w),"gold_per_regiment",10)*multiplier*mandate_effects::hiring_multiplier(w,tag));
    const auto cap=text(obj(obj(w,"countries"),tag),"capital");const auto& p=obj(obj(w,"provinces"),cap);
    const bool home=military_detail::national_land(p)&&text(p,"owner")==tag&&military_detail::controller(p)==tag;
    const bool listed=text(company,"employer").empty()&&men(company)>0&&pool_available(w,tag,text(company,"kind","ronin"));
    return {{"gold",price},{"opinion",opinion},{"multiplier",multiplier},{"can_gold",listed&&home&&num(w["countries"][tag],"treasury")>=price},{"can_promise",listed&&home&&opinion>=0&&company.value("allows_promise",text(company,"kind","ronin")=="ronin")},{"has_capital",home}};
}
inline json hire(json& w,const std::string& tag,const std::string& id,const std::string& kind){
    if(!enabled(w)||!obj(obj(w,"ronin_court"),"companies").contains(id))return systems::result(false,"Unknown ronin company.");
    auto& c=w["ronin_court"]["companies"][id];const auto q=quote(w,tag,c);
    if((kind!="gold"&&kind!="promise")||!q.value(kind=="gold"?"can_gold":"can_promise",false))return systems::result(false,"Company unavailable, hostile relations, insufficient funds or no secure capital.");
    const auto origin=text(c,"origin"),cap=text(w["countries"][tag],"capital"),leader=text(c,"leader");
    if(kind=="gold")w["countries"][tag]["treasury"]=state_finance::money(num(w["countries"][tag],"treasury")-num(q,"gold"));
    const auto army=military_detail::create(w,tag,cap,"infantry",0);auto& a=w["military"]["armies"][army];
    a["regiments"]=c["regiments"];a["status"]="stationed";a["name"]=text(c,"name");military_detail::update(a);
    c["regiments"]=json::array();c["employer"]=tag;c["contract"]=kind;c["deadline_month"]=-1;c.erase("pledge_core");c.erase("deadline_dom");c["restored"]=false;
    auto& g=w["nation"]["leaders"][leader];g["owner"]=tag;g["retired"]=false;g["until_day"]=1000000;
    const auto person=text(g,"person_id");if(!person.empty())people::add(w["countries"][tag]["court_people"],person);
    // One leader cannot remain assigned to an old army after exile/rehiring.
    for(auto it=w["nation"]["assignments"].begin();it!=w["nation"]["assignments"].end();)if(it.value()==leader)it=w["nation"]["assignments"].erase(it);else ++it;
    w["nation"]["assignments"][army]=leader;a["general_id"]=leader;a["leader_skills"]=g["skills"];
    note(w,origin_name(w,origin)+" retainers entered the service of "+origin_name(w,tag)+".");
    return {{"ok",true},{"message","Ronin company hired at the capital."},{"army_id",army}};
}
inline void defeat(json& after,const json& before,const std::string& winner,const std::string& loser){
    if(!enabled(after)||winner==loser)return;
    initialize(after);
    after["military"]["relations"][military_detail::pair(winner,loser)]["opinion"]=-100;
    const auto receipt=loser+":"+std::to_string(int(num(before,"day")));
    if(!japanese_capital(before,loser)||!owns(before,loser)||owns(after,loser)||obj(after["ronin_court"],"exiles").contains(receipt))return;
    after["ronin_court"]["exiles"][receipt]=true;
    const auto ruler=text(obj(before["countries"][loser],"household_people"),"ruler");
    const double legitimacy=std::clamp(num(obj(obj(before["people"],"records"),ruler),"legitimacy",100),0.,100.);
    long long population=0;std::vector<std::string> provinces;
    for(const auto& [id,p]:before["provinces"].items())if(military_detail::national_land(p)&&text(p,"owner")==loser){population+=int(num(p,"urban"))+int(num(p,"rural"));provinces.push_back(id);}
    int levy=int(std::floor(population*.1*legitimacy/100./200.))*200;
    json regs=json::array();
    for(auto& a:after["military"]["armies"])if(text(a,"owner")==loser){
        for(const auto& r:military_detail::array(a,"regiments"))if(num(r,"men")>0){
            const auto prior=text(r,"ronin_company");
            if(after["ronin_court"]["companies"].contains(prior)){
                auto& hired=after["ronin_court"]["companies"][prior];hired["regiments"].push_back(r);hired["employer"]="";hired["contract"]="";hired["deadline_month"]=-1;
            }else regs.push_back(r);
        }
        a["regiments"]=json::array();military_detail::update(a);a["status"]="destroyed";a.erase("journey");
    }
    for(auto& g:after["military"]["garrisons"])if(text(g,"owner")==loser){
        for(const auto& r:military_detail::array(g,"regiments"))if(num(r,"men")>0){
            const auto prior=text(r,"ronin_company");
            if(after["ronin_court"]["companies"].contains(prior)){auto& hired=after["ronin_court"]["companies"][prior];hired["regiments"].push_back(r);hired["employer"]="";hired["contract"]="";hired["deadline_month"]=-1;}
            else regs.push_back(r);
        }
        g["regiments"]=json::array();
    }
    int remaining=levy;
    for(const auto& id:provinces){auto& p=after["provinces"][id];const int take=std::min(remaining,int(num(p,"urban"))+int(num(p,"rural")));const int rural=std::min(take,int(num(p,"rural")));p["rural"]=int(num(p,"rural"))-rural;p["urban"]=int(num(p,"urban"))-(take-rural);remaining-=take;jp_population::event_change(p,month(after),-take);refresh_social_status(p);if(!remaining)break;}
    for(const auto& r:infantry(after,levy/200))regs.push_back(r);
    if(!regs.empty()){add_company(after,loser,std::move(regs));note(after,origin_name(after,loser)+" survives as a displaced ronin company.");}
}
inline bool core(const json& w,const std::string& id,const json& p,const std::string& origin){
    if(military_detail::title(w,p,"cores",origin))return true;
    const auto& cores=military_detail::array(obj(obj(obj(w,"ronin_court"),"origins"),origin),"cores");return std::find(cores.begin(),cores.end(),id)!=cores.end();
}
inline bool deadline_due(const json& w,const json& c){
    const int due=int(num(c,"deadline_month",-1));if(due<0)return false;
    if(month(w)!=due)return month(w)>due;
    const auto& d=obj(w,"date");const int m=int(num(d,"month",1)),y=int(num(d,"year",1400));
    static constexpr int lengths[]={31,28,31,30,31,30,31,31,30,31,30,31};
    const int days=lengths[std::clamp(m,1,12)-1]+(m==2&&y%4==0&&(y%100!=0||y%400==0)?1:0);
    return num(d,"day",1)>=std::min(int(num(c,"deadline_dom",1)),days);
}
inline void daily(json& w){
    if(!enabled(w))return;
    // Validate at start/load. A normal day only reviews the current court;
    // it must not revalidate every field regiment or review rulers twice.
    if(!w.contains("ronin_court"))initialize(w);else court_review(w);
    auto& companies=w["ronin_court"]["companies"];
    bool promises=false;for(const auto& c:companies)promises|=text(c,"contract")=="promise"&&!text(c,"employer").empty()&&!c.value("restored",false);
    for(auto& [id,c]:companies.items()){
        const auto origin=text(c,"origin"),employer=text(c,"employer");
        const auto leader=text(c,"leader"),person=text(obj(obj(w["nation"],"leaders"),leader),"person_id");
        if(!obj(w["people"],"records").contains(person)||!people::alive(w["people"]["records"][person])){
            c["leader"]=commander(w,origin,text(c,"kind")=="mercenary");
            if(!employer.empty())for(auto& [aid,a]:w["military"]["armies"].items())for(const auto& r:military_detail::array(a,"regiments"))if(text(r,"ronin_company")==id){const auto replacement=text(c,"leader");w["nation"]["leaders"][replacement]["owner"]=employer;a["general_id"]=replacement;a["leader_skills"]=w["nation"]["leaders"][replacement]["skills"];w["nation"]["assignments"][aid]=replacement;break;}
        }
        if(employer.empty())continue;
        if(text(c,"contract")=="promise"&&!c.value("restored",false)&&promises){
            const auto pledged=text(c,"pledge_core");
            bool restored=false;for(const auto& [pid,p]:w["provinces"].items())if(text(p,"owner")==origin&&core(w,pid,p,origin)&&(pledged.empty()||pid==pledged)){restored=true;break;}
            if(restored){c["restored"]=true;note(w,origin_name(w,origin)+" has been restored; the ronin pledge is fulfilled.");continue;}
            if(int(num(c,"deadline_month",-1))<0)for(const auto& [pid,p]:w["provinces"].items())if(military_detail::controller(p)==employer&&text(p,"owner")!=origin&&core(w,pid,p,origin)){c["deadline_month"]=month(w)+12;c["deadline_dom"]=int(num(obj(w,"date"),"day",1));c["pledge_core"]=pid;note(w,"The "+origin_name(w,origin)+" restoration pledge is due in twelve months.");break;}
        }
        const bool breached=text(c,"contract")=="promise"&&!c.value("restored",false)&&deadline_due(w,c);
        if(!breached&&owns(w,employer))continue;
        json returned=json::array();
        for(auto& [aid,a]:w["military"]["armies"].items()){
            if(text(a,"owner")!=employer)continue;json kept=json::array();
            for(const auto& r:military_detail::array(a,"regiments"))if(text(r,"ronin_company")==id){if(num(r,"men")>0)returned.push_back(r);}else kept.push_back(r);
            if(kept.size()!=a["regiments"].size()){
                a["regiments"]=std::move(kept);military_detail::update(a);
                a.erase("general_id");a["leader_skills"]={{"fire",0},{"shock",0},{"maneuver",0},{"siege",0}};w["nation"]["assignments"].erase(aid);
                if(a["regiments"].empty())a["status"]="destroyed";
            }
        }
        c["regiments"]=std::move(returned);c["employer"]="";c["contract"]="";c["deadline_month"]=-1;
        if(breached){w["military"]["relations"][military_detail::pair(origin,employer)]["opinion"]=-100;note(w,origin_name(w,origin)+" retainers abandoned a broken restoration promise.");}
    }
}
inline json view(const json& w,const std::string& tag){
    json rows=json::array();
    for(const auto& [id,c]:obj(obj(w,"ronin_court"),"companies").items()){
    if(!text(c,"employer").empty()&&text(c,"employer")!=tag)continue;
    auto row=c;row["kind"]=text(c,"kind","ronin");row["promise_targets"]=json::array();for(const auto& [pid,p]:obj(w,"provinces").items())if(core(w,pid,p,text(c,"origin")))row["promise_targets"].push_back({{"id",pid},{"name",text(p,"name",pid)}});row["person_id"]=text(obj(obj(obj(w,"nation"),"leaders"),text(c,"leader")),"person_id");row["origin_name"]=origin_name(w,text(c,"origin"));row["quote"]=quote(w,tag,c);row["men"]=men(c);row["commander"]=text(obj(obj(obj(w,"nation"),"leaders"),text(c,"leader")),"name");
    if(!text(c,"employer").empty()){int count=0;for(const auto& a:obj(obj(w,"military"),"armies"))for(const auto& r:military_detail::array(a,"regiments"))if(text(r,"ronin_company")==id)count+=int(num(r,"men"));row["men"]=count;}
    row.erase("regiments");rows.push_back(std::move(row));}return {{"ok",true},{"companies",rows},{"ronin_available",pool_available(w,tag,"ronin")},{"mercenary_available",pool_available(w,tag,"mercenary")}};}
inline json army_contracts(const json& w,const std::string& tag,const std::string& army){
    const auto& a=obj(obj(obj(w,"military"),"armies"),army);json rows=json::array();if(text(a,"owner")!=tag)return systems::result(false,"Choose your own army.");std::set<std::string> seen;
    for(const auto& r:military_detail::array(a,"regiments")){const auto id=text(r,"ronin_company");const auto& c=obj(obj(obj(w,"ronin_court"),"companies"),id);if(c.empty()||text(c,"employer")!=tag||!seen.insert(id).second)continue;rows.push_back({{"id",id},{"origin",text(c,"origin")},{"origin_name",origin_name(w,text(c,"origin"))},{"contract",text(c,"contract")}});}
    return {{"ok",true},{"contracts",rows}};
}
inline json restoration_targets(const json& w,const std::string& tag,const std::string& army,const std::string& company){
    const auto contracts=army_contracts(w,tag,army);bool valid=false;for(const auto& row:military_detail::array(contracts,"contracts"))valid|=text(row,"id")==company&&text(row,"contract")=="promise";
    if(!valid)return systems::result(false,"No restoration contract with this army.");const auto origin=text(w["ronin_court"]["companies"][company],"origin");json provinces=json::array();
    for(const auto& [id,p]:obj(w,"provinces").items())if(core(w,id,p,origin))provinces.push_back({{"id",id},{"name",text(p,"name",id)}});
    return {{"ok",true},{"origin_name",origin_name(w,origin)},{"provinces",provinces}};
}
inline std::string army_origin(const json& w,const std::string& army){
    const auto& a=obj(obj(obj(w,"military"),"armies"),army);
    for(const auto& r:military_detail::array(a,"regiments")){const auto id=text(r,"ronin_company");if(obj(obj(w,"ronin_court"),"companies").contains(id))return text(w["ronin_court"]["companies"][id],"origin");}return {};
}
inline json merge(json& w,const std::string& tag,const std::vector<std::string>& armies){return military_merge(w,tag,armies);}
inline json assign(json& w,const json& rules,const std::string& tag,const std::string& army,const std::string& leader){
    const auto origin=army_origin(w,army);const auto person=text(obj(obj(obj(w,"nation"),"leaders"),leader),"person_id");
    if(!origin.empty()&&text(obj(obj(obj(w,"people"),"records"),person),"dynasty")!=family(w,origin))return systems::result(false,"A ronin company must be led by a member of its origin family.");
    return nation_assign_general(w,rules,tag,army,leader);
}
inline json split(json& w,const std::string& tag,const std::string& army,const json& composition){
    const auto origin=army_origin(w,army);auto out=military_split(w,tag,army,composition);if(!out.value("ok",false)||origin.empty())return out;
    const auto aid=out.at("army_id").get<std::string>();if(army_origin(w,aid).empty())return out;
    // Cadet detachments retain the family's command, without spending a second
    // appointment cost or duplicating a founding leader's battle assignment.
    const auto f=family(w,origin);const auto person=people::create(w,origin,f+" "+people::service_name(w,aid,"general"),"general",people::year(w)-25,f);
    auto& p=w["people"]["records"][person];const int n=w["nation"].value("next_leader",1);w["nation"]["next_leader"]=n+1;const auto leader="general-"+std::string(std::max(0,5-int(std::to_string(n).size())),'0')+std::to_string(n);p["leader_id"]=leader;
    json skills={{"fire",int(num(obj(p,"skills"),"military"))/2},{"shock",int(num(obj(p,"skills"),"military"))/2},{"maneuver",0},{"siege",0}};
    w["nation"]["leaders"][leader]={{"owner",tag},{"name",text(p,"name")},{"skills",skills},{"person_id",person},{"hired_day",int(num(w,"day"))},{"until_day",1000000},{"retired",false}};
    auto& a=w["military"]["armies"][aid];a["general_id"]=leader;a["leader_skills"]=skills;w["nation"]["assignments"][aid]=leader;people::add(w["countries"][tag]["court_people"],person);people::general_details(w,leader);return out;
}
#include "imperial_governance.inc.hpp"
inline void ai(json& w,const std::string& tag){
    if(!enabled(w)||tag==text(w,"player_tag"))return;
    bool fighting=false;for(const auto& war:obj(obj(w,"military"),"wars"))if(war.value("active",false)&&(text(war,"a")==tag||text(war,"b")==tag))fighting=true;
    if(!fighting || !owns(w,tag))return;
    // Only occupied cores with a winning active war can fund a promise.
    // Scan them at most once per employer, after a real promise offer.
    std::vector<std::string> eligible;
    bool assessed=false;
    for(const auto& [id,c]:w["ronin_court"]["companies"].items()){
        const auto q=quote(w,tag,c);
        if(q.value("can_gold",false)&&num(w["countries"][tag],"treasury")>=num(q,"gold")*2+50){hire(w,tag,id,"gold");break;}
        if(!q.value("can_promise",false))continue;
        if(!assessed){
            assessed=true;
            const auto player=text(w,"player_tag");
            for(const auto& [pid,p]:w["provinces"].items()){
                const auto& defeated=province_owner(p);
                if(defeated==tag||defeated==player||military_detail::controller(p)!=tag)continue;
                const auto& war=obj(obj(obj(w,"military"),"wars"),military_detail::pair(tag,defeated));
                if(war.value("active",false)&&num(war,"score")*(text(war,"a")==tag?1.:-1.)>=80)eligible.push_back(pid);
            }
        }
        for(const auto& pid:eligible)if(core(w,pid,w.at("provinces").at(pid),text(c,"origin"))){
            hire(w,tag,id,"promise");return;
        }
    }
}
} // namespace wc::jp_service
