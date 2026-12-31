#pragma once
#include "nation.hpp"
#include "frontier_goods.hpp"
#include "diplomatic_knowledge.hpp"
#include "social_status.hpp"

namespace wc::settlers {
using systems::json;using systems::obj;using systems::num;using systems::text;
inline bool eligible(const json& p){return state_finance::land(p)&&text(p,"owner")=="Neutral";}
inline bool controls(const json& p,const std::string& tag){
    return province_owner(p)==tag && text(p,"controller",tag)==tag && state_finance::land(p)
        && num(p,"urban")+num(p,"rural")>0;
}
inline const json& rules(const json& w){return obj(obj(obj(obj(w,"country_rules"),"actors"),"tasks"),"colonize");}
inline double distance(const json& a,const json& b){return std::hypot(num(a,"x")-num(b,"x"),num(a,"y")-num(b,"y"));}
inline bool sea_ferry(const json& p,const std::string& sid,const json& s){
    return p.value("coastal",false)&&s.value("coastal",false) &&
        (obj(p,"ferry_neighbors").contains(sid)||obj(s,"ferry_neighbors").contains(text(p,"id")));
}
inline bool adjacent(const json& p,const std::string& sid,const json& s){
    const auto& borders=military_detail::array(p,"neighbors");
    return std::find(borders.begin(),borders.end(),sid)!=borders.end() && !sea_ferry(p,sid,s);
}
inline bool sea_route(const json& w,const json& p,const std::string& sid,const json& s){
    return p.value("coastal",false)&&s.value("coastal",false)&&num(obj(s,"buildings"),"Harbor")>=1
        && (distance(s,p)<=num(rules(w),"sea_range",500.) || sea_ferry(p,sid,s));
}
template<class Visit> inline void homes(const json& w,const std::string& tag,Visit visit){
    const auto& ps=obj(w,"provinces");
    if(const auto ids=ContactScope::owned(w,tag)){
        for(const auto& id:*ids)if(controls(ps.at(id),tag))visit(id,ps.at(id));
    }else for(const auto& [id,s]:ps.items())if(controls(s,tag))visit(id,s);
}
inline std::string source(const json& w,const std::string& tag,const json& p){
    const auto& ps=obj(w,"provinces");
    std::string best;
    double d=std::numeric_limits<double>::max();
    auto consider=[&](const std::string& sid,const json& s){
        const double leg=distance(s,p);
        if(leg<d){best=sid;d=leg;}
    };
    for(const auto& edge:military_detail::array(p,"neighbors")){
        const auto& id=edge.get_ref<const std::string&>();
        const auto& s=obj(ps,id);
        if(controls(s,tag)&&adjacent(p,id,s))consider(id,s);
    }
    if(best.empty()&&p.value("coastal",false))homes(w,tag,[&](const auto& id,const auto& s){
        if(sea_route(w,p,id,s))consider(id,s);
    });
    return best;
}
inline int required(const json& p){
    const auto& colony=obj(p,"colonization");
    const double residents=num(colony,"native_population",num(p,"urban")+num(p,"rural"));
    const int target=120+int(std::ceil(5.*std::sqrt(std::max(0.,residents))));
    // Existing campaigns keep every arrival. Do not push an almost finished
    // old assignment backwards or let an absent rival win on another's turn.
    if(colony.empty()||colony.contains("settlement_target"))return int(num(colony,"settlement_target",target));
    int high=0;
    for(const auto& n:obj(colony,"settlers"))high=std::max(high,n.get<int>());
    return std::max(high+1,std::min(target,int(num(colony,"required",target))));
}
inline int progress(const json& p,const std::string& tag){return int(num(obj(obj(p,"colonization"),"settlers"),tag));}
inline int hardship(const json& p){
    const auto terrain=text(p,"terrain");
    return (terrain=="Mountains"||terrain=="Desert"?2:terrain=="Hills"||terrain=="Highlands"?1:0)
        +(text(p,"local_style")=="arctic"?1:0);
}
inline double power(const json& c){
    const auto& v=obj(c,"values");
    // Local frontiers still support migration. Commissioning accelerates the
    // policy-dependent portion without erasing travel and establishment time.
    const double speed=.25+.75*std::clamp(num(c,"expansion_speed",.1),.1,1.);
    return speed*(1.+.08*std::max(0.,-num(v,"commerce"))+.06*std::max(0.,num(v,"progress"))+.04*std::max(0.,-num(v,"authority")));
}
inline double rate(const json& c,const json& p,bool sea){
    const int count=required(p);
    return count*power(c)/(90.+.5*count+15*hardship(p)+(sea?45:0));
}
inline int eta(const json& c,const json& p,const std::string& tag,bool sea){
    const auto credit=num(obj(obj(p,"colonization"),"credits"),tag);
    return std::max(1,int(std::ceil((required(p)-progress(p,tag)-credit)/rate(c,p,sea)-1.e-9)));
}
inline std::string donor(const json& w,const std::string& tag,const std::string& sid,int count){
    // Commit at most half the available rural population and keep at least
    // 100 at home. Count other assignments before accepting a second one.
    std::map<std::string,int> reserved;
    for(const auto& t:obj(obj(w,"actors"),"tasks"))if(text(t,"type")=="colonize"&&text(t,"owner")==tag&&t.contains("donor")){
        const auto& site=obj(obj(w,"provinces"),text(t,"target"));
        reserved[text(t,"donor")]+=std::max(0,required(site)-progress(site,tag));
    }
    auto spare=[&](const std::string& id,const json& s){
        const int rural=int(num(s,"rural"));
        return std::min(rural/2,rural-100)-(reserved.contains(id)?reserved.at(id):0);
    };
    if(spare(sid,obj(obj(w,"provinces"),sid))>=count)return sid;
    std::string best;
    int largest=count-1;
    homes(w,tag,[&](const auto& id,const auto& s){
        const int available=spare(id,s);
        if(available>largest){largest=available;best=id;}
    });
    return best;
}
inline std::string obstruction(const json& w,const std::string& tag,const json& p,const json& order){
    if(text(p,"controller","Neutral")!="Neutral")return "Restore local control first.";
    const auto sid=text(order,"source");
    const auto& s=obj(obj(w,"provinces"),sid);
    if(!controls(s,tag))return "Restore control of the supply province.";
    if(order.value("sea",false)?!sea_route(w,p,sid,s):!adjacent(p,sid,s))return "Restore the supply route or recall the Adventurer.";
    const auto& origin=obj(obj(w,"provinces"),text(order,"donor"));
    if(!controls(origin,tag))return "Restore control of the settlers' home province.";
    if(num(origin,"rural")<=100)return "The home province must retain 100 rural residents.";
    return "";
}
inline json quote(const json& w,const std::string& tag,const std::string& id){
    const auto& p=obj(obj(w,"provinces"),id);
    const auto& c=obj(obj(w,"countries"),tag);
    json q={{"available",false},{"active",false},{"reason",""}};
    auto refuse=[&](const std::string& why){q["reason"]=why;return q;};
    if(text(w,"id")!="japan_1400")return refuse("Settlement requires the East Asia campaign.");
    if(!eligible(p))return refuse("Select habitable uncolonized land.");
    if(!intelligence_explored(w,id,tag))return refuse("Explore the province first.");
    const int count=required(p),sent=progress(p,tag);
    q["required"]=count;q["sent"]=sent;
    if(obj(w,"frontier_expeditions").contains(id))return refuse("A local compact is already underway here.");
    const json* task=nullptr;
    for(const auto& t:obj(obj(w,"actors"),"tasks"))if(text(t,"type")=="colonize"&&text(t,"owner")==tag&&text(t,"target")==id){task=&t;break;}
    q["active"]=task!=nullptr;
    const bool pinned=task&&task->contains("source");
    const auto sid=pinned?text(*task,"source"):source(w,tag,p);
    if(sid.empty())return refuse(p.value("coastal",false)?
        "Control adjoining land or a Harbor within "+std::to_string(int(num(rules(w),"sea_range",500)))+" map units or on a direct ferry route.":
        "Control land adjoining this inland province.");
    const auto& s=obj(obj(w,"provinces"),sid);
    const bool sea=pinned?task->value("sea",false):!adjacent(p,sid,s);
    q["source"]=sid;q["source_name"]=text(s,"name",sid);q["sea"]=sea;
    q["days"]=eta(c,p,tag,sea);
    const double cost=state_finance::price(w,tag,num(rules(w),"gold",30)+.1*(count-sent)+5*hardship(p)+(sea?15:0));
    if(!task)q["cost"]=cost;
    else if(task->contains("paid"))q["paid"]=task->at("paid");
    const auto home=pinned?text(*task,"donor"):donor(w,tag,sid,count-sent);
    if(home.empty())return refuse("One controlled province must retain half its rural residents and at least 100 after dispatch.");
    q["donor"]=home;q["donor_name"]=text(obj(obj(w,"provinces"),home),"name",home);
    const auto why=obstruction(w,tag,p,q);
    if(!why.empty())return refuse(why);
    if(task)return q;
    if(num(c,"treasury")<cost)return refuse("Insufficient gold for this expedition.");
    if(num(obj(obj(c,"agent_summary"),"adventurer"),"available")<=0)return refuse("A free Adventurer is required.");
    q["available"]=true;
    return q;
}
// Move each resident once, preserving the actual source and destination mix.
inline void transfer(json& home,json& destination,int moved){
    const double before=num(destination,"urban")+num(destination,"rural");
    home["rural"]=int(num(home,"rural"))-moved;
    destination["rural"]=int(num(destination,"rural"))+moved;
    refresh_social_status(home);
    for(const auto kind:{"cultures","religions"}){
        auto& shares=destination["demographics"][kind];
        if(!shares.is_object())shares=json::object();
        for(auto& part:shares)part=part.get<double>()*before/(before+moved);
        for(const auto& [name,share]:obj(obj(home,"demographics"),kind).items())
            shares[name]=num(shares,name)+share.get<double>()*moved/(before+moved);
    }
    refresh_social_status(destination);
}
inline void pin(json& task,const json& q){
    for(const auto field:{"source","donor","sea"})task[field]=q.at(field);
    if(q.contains("cost"))task["paid"]=q.at("cost");
}
inline bool tick(json& w,const std::string& tag,const std::string& id,json& task,const json& economy=json{}){
    auto& p=w["provinces"].at(id);
    if(!eligible(p))return true;
    if(!task.contains("source")){
        // v301 assignments were prepaid. Bind their supply route once.
        const auto q=quote(w,tag,id);
        if(!q.contains("donor")){
            state_finance::log(w,tag,"Settlers recalled from "+text(p,"name",id)+". "+text(q,"reason"));
            return true;
        }
        pin(task,q);
    }
    const auto why=obstruction(w,tag,p,task);
    if(!why.empty()){
        if(!task.contains("paused"))state_finance::log(w,tag,"Settlement paused in "+text(p,"name",id)+". "+why);
        task["paused"]=true;
        return tag!=text(w,"player_tag");
    }
    if(task.erase("paused"))state_finance::log(w,tag,"Settlement resumed in "+text(p,"name",id)+".");
    auto& c=w["countries"][tag];
    const int count=required(p);
    auto& colony=p["colonization"];
    if(!colony.is_object())colony={{"native_population",int(num(p,"urban")+num(p,"rural"))},{"settlers",json::object()},{"credits",json::object()}};
    colony["required"]=count;colony["settlement_target"]=count;
    const int sent=progress(p,tag);
    const double credit=num(obj(colony,"credits"),tag)+rate(c,p,task.value("sea",false));
    auto& home=w["provinces"].at(text(task,"donor"));
    const int moved=std::min({int(credit+1.e-9),count-sent,int(num(home,"rural"))-100});
    colony["credits"][tag]=std::max(0.,credit-std::floor(credit+1.e-9));
    if(moved>0){
        transfer(home,p,moved);
        // A departure can leave an existing farm or a queued job short by
        // even one worker. Record the real shortfall before accounts settle.
        if(!economy.empty()){
            japan_record_vacancies(home,economy,text(task,"donor"),w);
            japan_record_vacancies(p,economy,id,w);
        }
        colony["settlers"][tag]=sent+moved;
    }
    if(sent+moved<count)return false;
    frontier_goods::discover(w,id);
    p["owner"]=tag;p["controller"]=tag;p["cores"][tag]={{"since_day",w["day"]},{"expires_day",nullptr}};
    p["authority"]=0.;p["authority_recovering"]=true;p["authority_day"]=w["day"];
    colony["completed_day"]=w["day"];colony["winner"]=tag;c["religious_dirty"]=true;
    refresh_social_status(p);
    if(!economy.empty())japan_record_vacancies(p,economy,id,w);
    state_finance::log(w,tag,"Settlers established control and a core in "+text(p,"name",id)+".");
    return true;
}
inline bool tick(json& w,const std::string& tag,const std::string& id){
    auto task=json::object();
    return tick(w,tag,id,task);
}
inline void validate(const json& w){
    for(const auto& p:obj(w,"provinces"))if(p.contains("colonization")){
        const auto& c=p["colonization"];
        if(!c.is_object()||!c.contains("native_population")||!c["native_population"].is_number_integer()||num(c,"native_population")<0||
           !c.contains("settlers")||!c.at("settlers").is_object()||(c.contains("credits")&&!c.at("credits").is_object()))
            throw std::invalid_argument("Invalid settler population.");
        for(const auto& [tag,n]:obj(c,"settlers").items())if(!obj(w,"countries").contains(tag)||!n.is_number_integer()||n.get<int>()<0)
            throw std::invalid_argument("Invalid colonizing country/population.");
        for(const auto& [tag,n]:obj(c,"credits").items())if(!obj(w,"countries").contains(tag)||!n.is_number()||n.get<double>()<0||n.get<double>()>=1)
            throw std::invalid_argument("Invalid settlement progress.");
        if(c.contains("settlement_target")&&(!c.at("settlement_target").is_number_integer()||num(c,"settlement_target")<100||
            num(c,"settlement_target")!=num(c,"required")))throw std::invalid_argument("Invalid settlement target.");
    }
    for(const auto& task:obj(obj(w,"actors"),"tasks"))if(text(task,"type")=="colonize"&&task.contains("source")){
        const auto& ps=obj(w,"provinces");
        if(!ps.contains(text(task,"source"))||!ps.contains(text(task,"donor"))||!task.contains("sea")||!task.at("sea").is_boolean())
            throw std::invalid_argument("Invalid settlement supply route.");
    }
}
} // namespace wc::settlers
