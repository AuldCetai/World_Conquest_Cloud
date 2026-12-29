#pragma once
#include "nation.hpp"
#include "intelligence.hpp"
namespace wc::actors {
inline std::string block(const nlohmann::json&,const std::string&,const std::string&,const std::string&);
inline nlohmann::json start(nlohmann::json&,const std::string&,const std::string&,const std::string&,bool);
}

namespace wc::estate_quests {
using systems::json;using systems::obj;using systems::num;using systems::text;
inline const json& settings(const json& w){return obj(systems::rules(w),"estate_quests");}
inline int day(const json& w){return int(num(w,"day",1));}
inline const json& active(const json& w,const std::string& tag){return obj(obj(obj(w,"estate_quests"),"active"),tag);}
inline std::string block(const json& w,const std::string& tag){
    const auto& c=obj(obj(w,"countries"),tag);const auto& cfg=settings(w);
    if(c.empty()||tag=="Neutral")return "No ruling nation selected.";
    if(!active(w,tag).empty())return "Complete the current Estate quest before calling another Diet.";
    if(day(w)<num(c,"last_diet",-365)+num(cfg,"cooldown_days",365))return "A Diet can be called once every 365 days.";
    if(num(c,"treasury")<state_finance::price(w,tag,num(cfg,"gold_cost",25))||num(c,"prestige")<state_finance::power(w,tag,num(cfg,"prestige_cost",5)))return "A Diet requires 25 gold and 5 prestige, modified by inflation and corruption.";
    return "";
}
inline std::string caption(const json& p,const std::string& id){return text(p,"display_name",text(p,"name",id));}
inline double development(const json& p){double value=0;for(const auto& part:obj(p,"development"))if(part.is_number())value+=part.get<double>();return value;}
inline json offers(const json& w,const json& nation_rules,const std::string& tag,const ProvinceIds* holdings=nullptr){
    json result=json::array();if(!block(w,tag).empty())return result;
    const auto& c=w.at("countries").at(tag);const auto& ps=w.at("provinces");const auto& cfg=settings(w);
    std::vector<std::string> owned;
    if(holdings)owned.assign(holdings->begin(),holdings->end());
    else for(const auto& [id,p]:ps.items())if(text(p,"owner")==tag&&p.value("habitable",false))owned.push_back(id);
    std::sort(owned.begin(),owned.end());if(owned.empty())return result;
    const auto faith=text(c,"primary_religion");std::string convert,conquer,develop;
    for(const auto& id:owned){const auto& p=ps.at(id);if(!p.value("habitable",false))continue;
        if(text(p,"controller",tag)!=tag)continue;
        if(develop.empty())develop=id;
        if(convert.empty()&&!faith.empty()&&num(obj(obj(p,"demographics"),"religions"),faith)<80)convert=id;
        if(conquer.empty())for(const auto& link:p.value("neighbors",json::array())){
            if(!link.is_string()||!ps.contains(link.get<std::string>()))continue;
            const auto target=link.get<std::string>();const auto& other=ps.at(target);
            if(other.value("habitable",false)&&text(other,"owner")!=tag&&text(other,"owner")!="Neutral"&&intelligence_explored(w,target,tag)){conquer=target;break;}
        }
    }
    for(const auto group:{"estates","foreign_estates"})for(const auto& [name,e]:obj(c,group).items()){
        if(!systems::active(c,group,name,e))continue;
        const auto kind=text(e,"type",name),estate=std::string(group)+":"+name;
        const auto begin=result.size();
        auto add=[&](const std::string& type,const std::string& target,const std::string& title,double baseline=0.,double goal=1.){
            const auto& spec=obj(obj(cfg,"types"),type);
            result.push_back({{"id",std::to_string(int(num(c,"last_diet",-365)))+":"+estate+":"+type+":"+target},
                {"estate",estate},{"estate_kind",kind},{"estate_culture",std::string(group)=="estates"?text(c,"primary_culture"):text(e,"culture")},
                {"type",type},{"target",target},{"title",title},{"baseline",baseline},{"goal",goal},{"faith",faith},
                {"duration_days",int(num(spec,"duration_days",730))},{"reward",spec.value("reward",json{{"gold",30},{"prestige",5}})},
                {"loyalty_reward",num(cfg,"loyalty_reward",15)},{"failure_loyalty",num(cfg,"failure_loyalty",15)},{"failure_legitimacy",num(cfg,"failure_legitimacy",10)}});
        };
        for(const auto& [id,spec]:obj(obj(nation_rules,"estate_privileges"),kind).items()){
            const auto selected=e.value("privileges",json::array());
            if(std::find(selected.begin(),selected.end(),id)==selected.end()){add("privilege",id,"Grant "+text(spec,"name",id));break;}
        }
        if(!develop.empty())add("development",develop,"Develop "+caption(ps.at(develop),develop),development(ps.at(develop)),development(ps.at(develop))+1);
        if((kind=="clergy"||kind=="crown")&&!convert.empty())add("conversion",convert,"Convert more people in "+caption(ps.at(convert),convert)+" to "+faith,num(obj(obj(ps.at(convert),"demographics"),"religions"),faith),std::min(100.,num(obj(obj(ps.at(convert),"demographics"),"religions"),faith)+20.));
        if((kind=="nobility"||kind=="clansmen"||kind=="crown")&&!conquer.empty())add("conquest",conquer,"Conquer "+caption(ps.at(conquer),conquer));
        // A single stable request per estate, favouring the estate's own concerns.
        if(result.size()>begin+1){const auto choice=begin+(static_cast<size_t>(day(w)/365)+begin)% (result.size()-begin);auto selected=result.at(choice);result.erase(result.begin()+begin,result.end());result.push_back(selected);}
    }
    return result;
}
inline double progress(const json& w,const std::string& tag,const json& quest){
    const auto& c=obj(obj(w,"countries"),tag);const auto estate=text(quest,"estate");const auto colon=estate.find(':');
    if(colon==std::string::npos)return 0;
    const auto group=estate.substr(0,colon),name=estate.substr(colon+1);const auto& e=obj(obj(c,group),name);
    if(e.empty()||!systems::active(c,group,name,e))return 0;
    const auto type=text(quest,"type"),target=text(quest,"target");
    if(type=="privilege"){const auto selected=e.value("privileges",json::array());return std::find(selected.begin(),selected.end(),target)!=selected.end()?1:0;}
    const auto& p=obj(obj(w,"provinces"),target);if(text(p,"owner")!=tag)return 0;
    if(type=="conquest")return 1;
    if(type=="development")return std::clamp(development(p)-num(quest,"baseline"),0.,1.);
    if(type=="conversion")return std::clamp((num(obj(obj(p,"demographics"),"religions"),text(quest,"faith"))-num(quest,"baseline"))/std::max(.01,num(quest,"goal")-num(quest,"baseline")),0.,1.);
    return 0;
}
inline void legitimacy(json& w,const std::string& tag,double delta){
    const auto ruler=text(obj(w["countries"][tag],"household_people"),"ruler");
    if(obj(obj(w,"people"),"records").contains(ruler)){auto& p=w["people"]["records"][ruler];p["legitimacy"]=std::clamp(num(p,"legitimacy",100)+delta,0.,100.);}
}
inline json accept(json& w,const json& rules,const std::string& tag,const std::string& id,const ProvinceIds* holdings=nullptr){
    const auto why=block(w,tag);if(!why.empty())return systems::result(false,why);
    // During a single AI review no province changes owner between quote and acceptance.
    for(auto quest:offers(w,rules,tag,holdings))if(text(quest,"id")==id){
        auto& c=w["countries"][tag];const auto& cfg=settings(w);
        c["treasury"]=state_finance::money(num(c,"treasury")-state_finance::price(w,tag,num(cfg,"gold_cost",25)));systems::reputation(w,tag,-state_finance::power(w,tag,num(cfg,"prestige_cost",5)),0);
        c["last_diet"]=day(w);quest["started_day"]=day(w);quest["deadline_day"]=day(w)+quest["duration_days"].get<int>();quest["status"]="active";
        auto& model=w["estate_quests"];if(!model.is_object())model=json::object();model["version"]=1;model["active"][tag]=quest;
        return systems::result(true,"Diet quest accepted: "+text(quest,"title"));
    }
    return systems::result(false,"This offer is no longer available. Reopen the Diet to review current requests.");
}
inline void advance(json& w){
    if(!w.contains("estate_quests"))return;
    auto& model=w["estate_quests"];std::vector<std::string> resolved;
    for(auto& [tag,q]:model["active"].items()){
        const bool success=day(w)<=num(q,"deadline_day")&&progress(w,tag,q)>=1.-1.e-8;
        if(!success&&day(w)<=num(q,"deadline_day"))continue;
        q["status"]=success?"completed":"failed";q["resolved_day"]=day(w);auto& c=w["countries"][tag];
        const auto key=text(q,"estate");const auto colon=key.find(':');
        if(colon!=std::string::npos&&obj(c,key.substr(0,colon)).contains(key.substr(colon+1))){auto& e=c[key.substr(0,colon)][key.substr(colon+1)];e["loyalty"]=std::clamp(num(e,"loyalty",50)+(success?num(q,"loyalty_reward",15):-num(q,"failure_loyalty",15)),0.,100.);}
        if(success){const auto& reward=obj(q,"reward");c["treasury"]=state_finance::money(num(c,"treasury")+num(reward,"gold"));systems::reputation(w,tag,num(reward,"prestige"),0);legitimacy(w,tag,num(reward,"legitimacy"));}
        else legitimacy(w,tag,-num(q,"failure_legitimacy",10));
        systems::estate_weights(c);auto& history=model["history"][tag];if(!history.is_array())history=json::array();history.push_back(q);while(history.size()>20)history.erase(history.begin());
        if(!w["log"].is_array())w["log"]=json::array();w["log"].push_back(std::string(success?"Estate quest completed: ":"Estate quest failed: ")+text(q,"title"));while(w["log"].size()>150)w["log"].erase(w["log"].begin());resolved.push_back(tag);
    }
    for(const auto& tag:resolved)model["active"].erase(tag);
}
inline json view(const json& w,const json& rules,const json& event_rules,const std::string& tag){
    auto current=active(w,tag);if(!current.empty())current["progress"]=progress(w,tag,current);
    json secret=json::object();const auto& status=obj(obj(obj(w,"events"),"objectives"),tag);
    if(!status.empty())for(const auto& entry:event_rules.value("secret_objectives",json::array()))if(text(entry,"id")==text(status,"id")){secret=entry;secret["completed"]=status.value("completed",false);break;}
    return {{"ok",true},{"active",current},{"history",obj(obj(w,"estate_quests"),"history").value(tag,json::array())},{"secret_objective",secret},
        {"offers",offers(w,rules,tag)},{"reason",block(w,tag)},{"gold_cost",state_finance::price(w,tag,num(settings(w),"gold_cost",25))},{"prestige_cost",state_finance::power(w,tag,num(settings(w),"prestige_cost",5))}};
}
inline void ai(json& w,const json& rules,const std::string& tag,const ProvinceIds* owned){
    if(!block(w,tag).empty()||num(w["countries"][tag],"treasury")<100)return;
    const auto choices=offers(w,rules,tag,owned);
    for(const auto wanted:{"privilege","conversion","development"})for(const auto& offer:choices){
        const auto type=text(offer,"type"),target=text(offer,"target"),key=text(offer,"estate");
        if(type!=wanted)continue;
        // Prefer actionable domestic requests; never launch a war just for a quest.
        if(type=="privilege"){
            const auto& spec=obj(obj(obj(rules,"estate_privileges"),text(offer,"estate_kind")),target);
            if(num(spec,"loyalty")<=0)continue;
            if(accept(w,rules,tag,text(offer,"id"),owned).value("ok",false))nation_toggle_privilege_ready(w,rules,tag,key.substr(key.find(':')+1),target);
            return;
        }
        if(type=="conversion"&&actors::block(w,tag,"convert",target).empty()){
            if(accept(w,rules,tag,text(offer,"id"),owned).value("ok",false))actors::start(w,tag,"convert",target,false);
            return;
        }
        if(type=="development"&&num(obj(w["countries"][tag],"budget"),"development",50)>=50){accept(w,rules,tag,text(offer,"id"),owned);return;}
    }
}
inline void validate(const json& w){
    if(!w.contains("estate_quests"))return;const auto& m=w.at("estate_quests");
    if(!m.is_object()||m.value("version",0)!=1||!m.contains("active")||!m["active"].is_object()||(m.contains("history")&&!m["history"].is_object()))throw std::invalid_argument("Invalid Estate quest model.");
    auto check=[&](const std::string& tag,const json& q,bool is_active){
        if(!obj(w,"countries").contains(tag)||!q.is_object())throw std::invalid_argument("Invalid Estate quest owner.");
        const auto type=text(q,"type"),estate=text(q,"estate"),status=text(q,"status");
        if((type!="privilege"&&type!="development"&&type!="conquest"&&type!="conversion")||estate.find(':')==std::string::npos||text(q,"id").empty()||text(q,"title").empty()||text(q,"target").empty()||!q.contains("started_day")||!q["started_day"].is_number_integer()||!q.contains("deadline_day")||!q["deadline_day"].is_number_integer()||num(q,"deadline_day")<=num(q,"started_day")||(is_active?status!="active":status!="completed"&&status!="failed"))throw std::invalid_argument("Invalid saved Estate quest.");
        if(type!="privilege"&&!obj(w,"provinces").contains(text(q,"target")))throw std::invalid_argument("Estate quest target no longer exists.");
        for(const auto field:{"baseline","goal","loyalty_reward","failure_loyalty","failure_legitimacy"})if(!q.contains(field)||!q[field].is_number()||!std::isfinite(q[field].get<double>())||num(q,field)<0)throw std::invalid_argument("Invalid Estate quest amount.");
        if(!q.contains("reward")||!q["reward"].is_object())throw std::invalid_argument("Invalid Estate quest reward.");
        for(const auto& [field,value]:q["reward"].items())if((field!="gold"&&field!="prestige"&&field!="legitimacy")||!value.is_number()||!std::isfinite(value.get<double>())||value.get<double>()<0)throw std::invalid_argument("Invalid Estate quest reward.");
    };
    for(const auto& [tag,q]:m["active"].items())check(tag,q,true);
    for(const auto& [tag,history]:obj(m,"history").items()){if(!history.is_array()||history.size()>20)throw std::invalid_argument("Invalid Estate quest history.");for(const auto& q:history)check(tag,q,false);}
}
} // namespace wc::estate_quests
