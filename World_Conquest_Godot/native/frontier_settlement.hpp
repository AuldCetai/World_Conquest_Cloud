#pragma once
#include "frontier.hpp"
#include "intelligence.hpp"
#include "social_status.hpp"
#include "state_finance.hpp"
#include "actors.hpp"

// A compact with a district's inhabitants. Survey and launch are player actions.
// Only the two commissioned supply lines are inspected on a month boundary.
namespace wc::frontier_settlement {
using state_finance::json;
using state_finance::num;
using state_finance::text;
using state_finance::obj;
using state_finance::result;
constexpr char key[]="frontier_expeditions";
constexpr int limit=2;
constexpr double reach=500.;

inline bool district(const json& p) {
    return frontier::member(p) && state_finance::land(p) &&
           num(p,"rural")+num(p,"urban")>0;
}
inline bool adjacent(const json& p,const std::string& id) {
    const auto& neighbors=p.at("neighbors");
    return !obj(p,"ferry_neighbors").contains(id) &&
           std::find(neighbors.begin(),neighbors.end(),id)!=neighbors.end();
}
inline double distance(const json& a,const json& b) {
    return std::hypot(num(a,"x")-num(b,"x"),num(a,"y")-num(b,"y"));
}
inline bool controls(const json& s,const std::string& tag) {
    return s.contains("owner") && s.at("owner")==tag && text(s,"controller")==tag && state_finance::land(s);
}
inline bool harbor(const json& s) { return num(obj(s,"buildings"),"Harbor")>=1; }
inline int hardship(const json& p) {
    return (text(p,"local_style")=="arctic"?3:text(p,"local_style")=="taiga"?1:0) +
           (text(p,"terrain")=="Mountains"?2:text(p,"terrain")=="Hills"?1:0);
}
inline json terms(const json& p,bool sea) {
    const int h=hardship(p);
    return {{"months",5+h+(sea?2:0)},{"growth",16-2*h},
            {"cost",32+4*h+(sea?16:0)},{"monthly",3+h+(sea?2:0)}};
}
inline std::string obstruction(const json& w,const std::string& tag,const std::string& id,
                               const json& job) {
    const auto& ps=w.at("provinces");
    const auto& p=obj(ps,id);
    if(!district(p) || text(p,"owner")!="Neutral")return "Only inhabited neutral frontier districts may sign a compact.";
    if(text(p,"controller")!="Neutral")return "Local control must be restored first.";
    const auto& s=obj(ps,text(job,"source"));
    if(!controls(s,tag))return "Restore control of the supply district or cancel the expedition.";
    if(text(job,"via")=="sea" && !harbor(s))return "Rebuild the supply harbor or cancel the expedition.";
    const auto& c=w.at("countries").at(tag);
    if(num(c,"treasury")<num(job,"monthly"))return "Insufficient gold for this month's supplies.";
    return "";
}
inline json describe(const json& w,const std::string& tag,const std::string& id,const json& job) {
    auto row=job;
    const auto& ps=w.at("provinces");
    const auto& p=obj(ps,id);
    row["province"]=id;
    row["name"]=text(p,"name",id);
    row["source_name"]=text(obj(ps,text(job,"source")),"name");
    row["population"]=static_cast<int>(num(p,"rural")+num(p,"urban"));
    row["remaining"]=job.at("months").get<int>()-job.at("progress").get<int>();
    row["active"]=true;
    row["available"]=false;
    auto why=obstruction(w,tag,id,job);
    row["paused"]=!why.empty();
    row["reason"]=why;
    return row;
}
inline json survey(const json& w,const json& rules,const std::string& tag,const std::string& id) {
    const auto& jobs=obj(w,key);
    if(jobs.contains(id))return describe(w,tag,id,jobs.at(id));
    const auto& ps=w.at("provinces");
    const auto& p=obj(ps,id);
    json row={{"province",id},{"name",""},{"available",false},{"active",false},{"paused",false},
              {"source",""},{"source_name",""},{"via",""},{"cost",0},{"monthly",0},{"months",0},
              {"remaining",0},{"progress",0},{"growth",0},{"population",0},{"reason",""}};
    const auto refuse=[&](const std::string& why){row["reason"]=why;return row;};
    if(w.at("id")!="japan_1400" || !frontier::member(p))return refuse("Choose an inhabited district on the frontier.");
    if(!intelligence_explored(w,id,tag))return refuse("Explore the district first.");
    row["name"]=text(p,"name",id);
    if(!district(p) || text(p,"owner")!="Neutral")return refuse("Only inhabited neutral frontier districts may sign a compact.");
    if(text(p,"controller")!="Neutral")return refuse("Local control must be restored first.");
    row["population"]=static_cast<int>(num(p,"rural")+num(p,"urban"));
    for(const auto& task:obj(obj(w,"actors"),"tasks"))
        if(text(task,"type")=="colonize" && text(task,"target")==id)
            return refuse("An adventurer has already been dispatched here.");
    std::string source;
    double best=std::numeric_limits<double>::max();
    for(const auto& neighbor:p.at("neighbors")){
        const auto& sid=neighbor.get_ref<const std::string&>();
        const auto& s=obj(ps,sid);
        if(!controls(s,tag) || !adjacent(p,sid))continue;
        const double d=distance(p,s);
        if(d<best){source=sid;best=d;}
    }
    const bool sea=source.empty();
    if(sea && obj(rules,"_harbor_sites").contains(id)){
        // Search the chart's port index only on demand. A lost harbor cannot
        // silently move paid supplies to a different coast.
        for(const auto& [sid,slot]:obj(rules,"_harbor_sites").items()){
            const auto& s=obj(ps,sid);
            if(!controls(s,tag) || !harbor(s))continue;
            const double d=distance(p,s);
            if(d<=reach && d<best){source=sid;best=d;}
        }
    }
    if(source.empty())return refuse("Control adjoining land or a working harbor within 500 map units of this coast.");
    row["source"]=source;
    row["source_name"]=text(ps.at(source),"name");
    row["via"]=sea?"sea":"land";
    row.update(terms(p,sea));
    row["commission_speed"]=std::clamp(num(w.at("countries").at(tag),"expansion_speed",.1),.1,1.);
    row["months"]=int(std::ceil(num(row,"months")/num(row,"commission_speed")));
    row["remaining"]=row["months"];
    if(num(obj(obj(w.at("countries").at(tag),"agent_summary"),"adventurer"),"available")<1)return refuse("An available Adventurer is required for this expedition.");
    for(const auto* field:{"cost","monthly"})row[field]=state_finance::price(w,tag,num(row,field));
    if(jobs.size()>=limit)return refuse("Both expedition slots are in use.");
    if(num(w.at("countries").at(tag),"treasury")<num(row,"cost"))return refuse("Insufficient gold to launch this expedition.");
    row["available"]=true;
    return row;
}
// Offer a short list on explicit menu refresh. A single province pass builds
// the land frontier and our harbors, never a scan per neutral district.
inline json suggestions(const json& w,const json& rules,const std::string& tag) {
    auto rows=json::array();
    if(w.at("id")!="japan_1400")return rows;
    const auto& ps=w.at("provinces");
    const auto& coast=obj(rules,"_harbor_sites");
    std::set<std::string> candidates;
    std::vector<const json*> ports;
    for(const auto& [id,p]:ps.items()){
        if(!controls(p,tag))continue;
        if(harbor(p)&&coast.contains(id))ports.push_back(&p);
        for(const auto& n:p.at("neighbors")){
            const auto& sid=n.get_ref<const std::string&>();
            const auto& s=obj(ps,sid);
            if(district(s) && text(s,"owner")=="Neutral" && adjacent(s,id))candidates.insert(sid);
        }
    }
    std::set<std::string> islands;
    if(!ports.empty()){
        for(const auto& [id,slot]:coast.items()){
            const auto& p=obj(ps,id);
            if(!district(p) || text(p,"owner")!="Neutral")continue;
            for(const auto* s:ports)if(!candidates.count(id) && distance(*s,p)<=reach){islands.insert(id);break;}
        }
    }
    // Reserve room for sea routes in a densely settled hinterland.
    // The full set of possible targets is still available on the map.
    auto sea=islands.begin();
    const auto coastal=[&](size_t until) {
        while(sea!=islands.end() && rows.size()<until){
            const auto& id=*sea++;
            if(obj(w,key).contains(id))continue;
            auto row=survey(w,rules,tag,id);
            if(!text(row,"source").empty())rows.push_back(std::move(row));
        }
    };
    coastal(4);
    for(const auto& id:candidates){
        if(obj(w,key).contains(id))continue;
        auto row=survey(w,rules,tag,id);
        if(!text(row,"source").empty())rows.push_back(std::move(row));
        if(rows.size()>=12)break;
    }
    coastal(12);
    std::stable_sort(rows.begin(),rows.end(),[](const auto& a,const auto& b){return num(a,"cost")<num(b,"cost");});
    return rows;
}
inline json view(const json& w,const json& rules,const std::string& tag,const std::string& id,bool list=true) {
    auto active=json::array();
    for(const auto& [pid,job]:obj(w,key).items())active.push_back(describe(w,tag,pid,job));
    return {{"ok",true},{"limit",limit},{"treasury",num(w.at("countries").at(tag),"treasury")},
            {"active",std::move(active)},{"quote",id.empty()?json::object():survey(w,rules,tag,id)},
            {"sites",list && id.empty()?suggestions(w,rules,tag):json::array()}};
}
inline json launch(json& w,const json& rules,const std::string& tag,const std::string& id,int month) {
    if(obj(w,key).contains(id))return result(false,"An expedition is already active here.");
    const auto row=survey(w,rules,tag,id);
    if(!row.at("available").get<bool>())return result(false,text(row,"reason"));
    const auto assignment=actors::start(w,tag,"frontier_expedition",id,true);
    if(!assignment.value("ok",false))return assignment;
    auto& c=w.at("countries").at(tag);
    c["treasury"]=state_finance::money(num(c,"treasury")-num(row,"cost"));
    auto& job=w[key][id];
    job={{"owner",tag},{"last_month",month}};
    for(const auto* field:{"source","via","cost","monthly","progress","months","growth","commission_speed"})job[field]=row.at(field);
    return result(true,"Expedition to "+text(row,"name")+" supplied from "+text(row,"source_name")+".");
}
inline json cancel(json& w,const std::string& tag,const std::string& id) {
    if(text(obj(obj(w,key),id),"owner")!=tag)return result(false,"No expedition here.");
    w.at(key).erase(id);
    auto& tasks=w["actors"]["tasks"];for(auto it=tasks.begin();it!=tasks.end();)if(text(it.value(),"type")=="frontier_expedition"&&text(it.value(),"target")==id)it=tasks.erase(it);else ++it;
    actors::refresh(w,tag);
    if(w.at(key).empty())w.erase(key);
    return result(true,"Expedition recalled. Completed local improvements remain. Costs are not refunded.");
}

// Terms are fixed at launch, including inflation. Reject invalid or redirected
// save records before using them to charge the treasury or grant territory.
inline bool valid(const json& w,const json& rules) {
    if(!w.contains(key))return true;
    const auto& jobs=w.at(key);
    if(!jobs.is_object() || jobs.size()>limit || w.at("id")!="japan_1400")return false;
    const auto& ps=w.at("provinces");
    const auto& sites=obj(rules,"_harbor_sites");
    for(const auto& [id,job]:jobs.items()){
        const auto sid=text(job,"source");
        const auto& s=obj(ps,sid);
        const auto& p=obj(ps,id);
        if(!district(p) || sid==id || !state_finance::land(s) || text(job,"owner")!=text(w,"player_tag"))return false;
        const bool sea=text(job,"via")=="sea";
        if(sea ? (!sites.contains(id)||!sites.contains(sid)||distance(s,p)>reach) :
                 (text(job,"via")!="land"||!adjacent(p,sid)))return false;
        const auto base=terms(p,sea);
        for(const auto* field:{"progress","months","growth","last_month"})
            if(!job.contains(field)||!job.at(field).is_number_integer())return false;
        if(num(job,"progress")<0 || num(job,"progress")>=num(base,"months") || num(job,"last_month")<1 ||
           num(job,"months")!=std::ceil(num(base,"months")/std::clamp(num(job,"commission_speed",1.),.1,1.)) || num(job,"growth")!=num(base,"growth"))return false;
        for(const auto* field:{"cost","monthly"})
            if(num(job,field)<num(base,field) || num(job,field)>11*num(base,field))return false;
    }
    return true;
}
inline bool advance(json& w,int month) {
    if(!w.contains(key))return false;
    bool changed=false;
    auto& jobs=w.at(key);
    for(auto it=jobs.begin();it!=jobs.end();){
        auto& job=it.value();
        const auto tag=text(job,"owner");
        const auto id=it.key();
        if(num(job,"last_month")>=month){++it;continue;}
        job["last_month"]=month;
        auto& p=w.at("provinces").at(id);
        const auto name=text(p,"name",id);
        bool assigned=false;for(const auto& task:obj(obj(w,"actors"),"tasks"))if(text(task,"type")=="frontier_expedition"&&text(task,"target")==id&&actors::living(w,text(task,"person")))assigned=true;
        if(!assigned || !district(p) || text(p,"owner")!="Neutral" || tag!=text(w,"player_tag")){
            state_finance::log(w,tag,"Expedition to "+name+" recalled. The district is no longer available.");
            it=jobs.erase(it);continue;
        }
        const auto why=obstruction(w,tag,id,job);
        if(!why.empty()){
            if(!job.contains("stalled"))state_finance::log(w,tag,name+" expedition paused. "+why);
            job["stalled"]=true;
            ++it;continue;
        }
        if(job.erase("stalled"))state_finance::log(w,tag,name+" expedition resumed.");
        auto& c=w.at("countries").at(tag);
        c["treasury"]=state_finance::money(num(c,"treasury")-num(job,"monthly"));
        const bool packed=province_ram::packed(p);
        if(packed)province_ram::unpack(p);
        p["rural"]=p.value("rural",0)+job.at("growth").get<int>();
        const int progress=job.at("progress").get<int>()+1;
        job["progress"]=progress;
        const bool done=progress>=job.at("months").get<int>();
        if(done){
            p["owner"]=tag;
            p["controller"]=tag;
            p["authority"]=0.;
            p["authority_recovering"]=true;
            c["religious_dirty"]=true;
            changed=true;
            state_finance::log(w,tag,name+" signed a local compact. Authority will recover gradually. A core must be established separately.");
        }
        refresh_social_status(p);
        if(packed)province_ram::pack(p);
        if(done)it=jobs.erase(it);else ++it;
    }
    auto& tasks=w["actors"]["tasks"];
    for(auto it=tasks.begin();it!=tasks.end();)if(text(it.value(),"type")=="frontier_expedition"&&!jobs.contains(text(it.value(),"target")))it=tasks.erase(it);else ++it;
    if(jobs.empty())w.erase(key);
    actors::refresh(w);
    return changed;
}
} // namespace wc::frontier_settlement
