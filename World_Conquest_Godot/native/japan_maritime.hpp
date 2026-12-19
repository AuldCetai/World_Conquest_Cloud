#pragma once
#include "economy.hpp"
#include "people.hpp"

namespace wc::jp_maritime {
using systems::result;
inline bool available(const json& w,const string& tag){
    const auto& c=obj(obj(w,"countries"),tag);
    return text(w,"id")=="japan_1400" && !c.empty() && tag!="Neutral" && !c.value("eliminated",false);
}
inline std::set<string> officers(const json& w,const string& tag){
    std::set<string> ids;
    const auto& c=obj(obj(w,"countries"),tag);
    if(c.contains("court_people"))for(const auto& item:c.at("court_people")){
        if(item.is_string() && admiral(w,tag,item.get_ref<const string&>()))ids.insert(item);
    }
    return ids;
}
inline double hire_cost(const json& w,const string& tag){
    return state_finance::price(w,tag,num(people::rules(w),"hire_admiral_cost",50.));
}
inline string hire_block(const json& w,const string& tag,const json& config){
    if(!available(w,tag))return "Maritime commands require an active Japanese clan.";
    if(officers(w,tag).size()>=command_limit)return "Your court already has three living admirals.";
    bool usable=false;
    for(const auto& [id,site]:obj(config,"_harbor_sites").items())
        if(port_block(obj(obj(w,"provinces"),id),tag).empty()){usable=true;break;}
    if(!usable)return "Build a Harbor in a coastal province you control first.";
    if(num(obj(obj(w,"countries"),tag),"treasury")<hire_cost(w,tag))return "Insufficient gold to hire an admiral.";
    return "";
}
inline json hire(json& w,const string& tag,const json& config){
    const auto block=hire_block(w,tag,config);
    if(!block.empty())return result(false,block);
    auto response=people::hire(w,tag,"admiral");
    if(!response.value("ok",false))return response;
    auto& p=w.at("people").at("records").at(text(response,"person"));
    // Legacy court creation uses a generic role + number. Give a simulated
    // Japanese officer a family name, while preserving authored names.
    if(text(p,"name").find("admiral ")==0){
        constexpr const char* houses[]={"Kawana","Mizuno","Hoshino","Kuroda","Shimizu","Fukuda","Arai","Morita","Okabe","Kagawa","Asano"};
        constexpr const char* names[]={"Hidemasa","Yoshitsugu","Tadayori","Motonobu","Harunaga","Masayuki","Sadayoshi","Nobuhisa","Terumasa","Katsumori","Yoritsune","Takayoshi","Harumasa"};
        const auto n=int(num(w.at("people"),"next_id"));
        const bool regional=tag=="JJOS"||frontier::external_realm(w,tag);
        const string family=regional?people::service_family(w,tag):houses[n%11];
        p["name"]=family+" "+(regional?people::service_name(w,tag,"admiral"):string(names[n%13]));
        p["dynasty"]=family;
    }
    response["message"]=text(p,"name")+" has joined your court as an admiral.";
    return response;
}
inline json assignments(const json& w,const string& tag,const json& config){
    json out=json::object();
    each_command(w,config,tag,[&](const string& id,const string& person,const string& mission,const Benefits&){
        out[id]={{"person",person},{"mission",mission}};
    });
    return out;
}
inline void reconcile(json& w,const json& config){
    if(text(w,"id")!="japan_1400")return;
    for(auto& [tag,c]:w.at("countries").items()){
        if(!c.contains("jp_maritime"))continue;
        auto active=assignments(w,tag,config);
        if(c.at("jp_maritime").size()>active.size())
            people::notify(w,tag,"A maritime command has ended. Check your admirals and control of the harbor.");
        if(active.empty())c.erase("jp_maritime");
        else c["jp_maritime"]=std::move(active);
    }
}

inline double commission(const json& w,const string& tag,const string& mission){
    return state_finance::price(w,tag,mission=="escort"?10.:mission=="patrol"?8.:6.);
}
inline string order_block(const json& w,const string& tag,const json& config,const json& active,
                          const string& id,const string& who,const string& mission){
    if(!available(w,tag) || !obj(config,"_harbor_sites").contains(id))return "Choose a Japanese sea port.";
    const auto blocked=port_block(obj(obj(w,"provinces"),id),tag);
    if(!blocked.empty())return blocked;
    const auto reason=readiness(w,tag,who);
    if(!reason.empty())return reason;
    if(!mission_ok(mission))return "Choose a maritime duty.";
    if(active.contains(id)){
        if(text(active.at(id),"person")!=who)return "Recall the current port commander before replacing them.";
        if(text(active.at(id),"mission")==mission)return "Already on this duty.";
    }else if(active.size()>=command_limit)return "Recall one of your three active commanders first.";
    for(const auto& [base,order]:active.items())if(base!=id && text(order,"person")==who)
        return "Recall this admiral from "+text(obj(obj(w,"provinces"),base),"name",base)+" first.";
    if(num(obj(obj(w,"countries"),tag),"treasury")<commission(w,tag,mission))return "Insufficient gold for this commission.";
    return "";
}
inline json order(json& w,const string& tag,const json& config,const json& in){
    if(!available(w,tag))return result(false,"Maritime commands require an active Japanese clan.");
    const auto id=text(in,"province"),who=text(in,"person"),mission=text(in,"mission"),action=text(in,"action");
    auto active=assignments(w,tag,config);
    auto& c=w.at("countries").at(tag);
    if(action=="recall"){
        if(!active.contains(id) || text(active.at(id),"person")!=who)return result(false,"No matching command to recall.");
        active.erase(id);
        if(active.empty())c.erase("jp_maritime");else c["jp_maritime"]=std::move(active);
        return result(true,"Admiral recalled to court.");
    }
    if(action!="post")return result(false,"Choose a port duty or recall the admiral.");
    const auto reason=order_block(w,tag,config,active,id,who,mission);
    if(!reason.empty())return result(false,reason);
    const auto cost=commission(w,tag,mission);
    c["treasury"]=state_finance::money(num(c,"treasury")-cost);
    active[id]={{"person",who},{"mission",mission}};
    c["jp_maritime"]=std::move(active);
    return result(true,text(officer(w,who),"name")+" received new orders at "+text(w.at("provinces").at(id),"name",id)+".");
}
inline json view(const json& w,const string& tag,const json& config,const json& construction=json::object()){
    if(!available(w,tag))return result(false,"Maritime commands are available only in Japan.");
    const auto total=totals(w,config,tag);
    const auto active=assignments(w,tag,config);
    const auto& c=w.at("countries").at(tag);
    json out={{"ok",true},{"limit",command_limit},{"trade_limit",trade_limit},{"treasury",num(c,"treasury")},
              {"hire_cost",hire_cost(w,tag)},{"hire_block",hire_block(w,tag,config)},{"posts",active},
              {"dues",total.dues},{"trade_pp",total.trade},{"upkeep",total.upkeep},
              {"ports",json::object()},{"admirals",json::object()}};
    for(const auto& who:officers(w,tag)){
        auto person=people::view_person(w,officer(w,who));
        for(const auto& [id,post]:active.items())if(text(post,"person")==who)person["base"]=id;
        out["admirals"][who]=std::move(person);
    }
    for(const auto& [id,site]:obj(config,"_harbor_sites").items()){
        const auto& p=obj(obj(w,"provinces"),id);
        if(text(p,"owner")!=tag || !p.value("habitable",false) || p.value("water",false))continue;
        const auto build=construction_check(w,config,id,"Harbor",tag,construction);
        const auto reason=port_block(p,tag);
        auto& row=out["ports"][id];
        row={{"name",text(p,"name",id)},{"level",harbor(p)},{"blocked",reason},{"unrest",num(p,"unrest")},
             {"fishery",num(obj(p,"buildings"),"Fishery")},{"build",build},{"quotes",json::object()}};
        if(!build.contains("cost"))row["build"]["cost"]=construction_cost(w,tag,"Harbor",obj(obj(config,"buildings"),"Harbor"),harbor(p));
        if(!reason.empty())continue;
        for(const auto& [who,person]:out.at("admirals").items())for(const auto mission:{"patrol","escort","fishing"}){
            const auto b=benefits(p,person,mission);
            row["quotes"][who][mission]={{"dues",state_finance::money(b.dues)},{"upkeep",b.upkeep},
                {"trade_pp",b.trade},{"unrest",state_finance::money(b.unrest)},{"cost",commission(w,tag,mission)},
                {"reason",order_block(w,tag,config,active,id,who,mission)}};
        }
    }
    return out;
}

// Choose at most one new post per clan per month. Orders and hiring use
// exactly the same costs, capacity limits and availability as player actions.
inline void ai(json& w,const string& tag,const json& config,const string& port){
    const auto& c=w.at("countries").at(tag);
    if(tag==text(w,"player_tag") || num(c,"treasury")<65 || num(c,"bankrupt_until")>num(w,"day"))return;
    const auto& p=w.at("provinces").at(port);
    const auto& active=obj(c,"jp_maritime");
    const auto& prior=obj(active,port);
    const auto current=text(prior,"mission");
    string duty=num(p,"unrest")>=12?"patrol":num(obj(c,"last_economy_report"),"trade")>=12?"escort":"fishing";
    if(current=="patrol" && num(p,"unrest")>3)return;
    if(current==duty || (current!="patrol" && !current.empty() && duty!="patrol"))return;
    string who=text(prior,"person");
    if(who.empty()){
        if(active.size()>=command_limit)return;
        auto candidates=officers(w,tag);
        for(const auto& posted:active)candidates.erase(text(posted,"person"));
        for(const auto& candidate:candidates)if(readiness(w,tag,candidate).empty()){who=candidate;break;}
        if(who.empty()){
            if(num(c,"treasury")<hire_cost(w,tag)+commission(w,tag,duty)+65.)return;
            who=text(hire(w,tag,config),"person");
        }
    }
    if(!who.empty())order(w,tag,config,{{"action","post"},{"person",who},{"mission",duty},{"province",port}});
}
inline void month(json& w,int month_index,const json& config){
    if(text(w,"id")!="japan_1400" || month_index<=1 || num(w,"jp_maritime_month")>=month_index)return;
    reconcile(w,config);
    w["jp_maritime_month"]=month_index;
    std::map<string,std::pair<double,string>> best;
    for(const auto& [id,site]:obj(config,"_harbor_sites").items()){
        auto& p=w.at("provinces");
        if(!p.contains(id) || !harbor(p.at(id)))continue;
        auto& port=p.at(id);
        const auto tag=text(port,"owner");
        if(!available(w,tag) || !port_block(port,tag).empty())continue;
        const auto& post=obj(obj(w.at("countries").at(tag),"jp_maritime"),id);
        if(text(post,"mission")=="patrol"){
            const auto b=benefits(port,officer(w,text(post,"person")),"patrol");
            port["unrest"]=std::max(0.,num(port,"unrest")-b.unrest);
        }
        if(tag==text(w,"player_tag"))continue;
        const double score=(post.empty()?50.:0.)+(num(port,"unrest")>=12?25.:0.)+harbor(port)+num(port,"unrest")*.1;
        if(!best.count(tag) || score>best.at(tag).first)best[tag]={score,id};
    }
    for(const auto& [tag,pick]:best)ai(w,tag,config,pick.second);
}
} // namespace wc::jp_maritime
