#include "native_test_support.hpp"
#include <queue>
#include <set>

using namespace wc;
using std::string;

static json call(Simulation& sim, const json& in) {
    auto result=sim.request(in);
    if(!result.value("ok",false))
        throw std::runtime_error(in.at("command").get<string>()+": "+result.value("message","Failed."));
    return result;
}

// A checkout without old saves can reproduce the previous survey by removing
// just the added chart and its reciprocal sea links from a disposable copy.
static json previous_survey(json map) {
    auto& cells=map.at("provinces");
    for(auto at=cells.begin();at!=cells.end();) {
        if(bluewater::member(*at))at=cells.erase(at);else ++at;
    }
    for(auto& row:cells)if(row.value("water",false)) {
        auto& edges=row.at("neighbors");
        for(auto it=edges.begin();it!=edges.end();) {
            if(cells.contains(it->get<string>()))++it;else it=edges.erase(it);
        }
    }
    auto& modules=map.at("region_modules");
    for(auto it=modules.begin();it!=modules.end();){
        if(it->at("id")=="bluewater")it=modules.erase(it);else ++it;
    }
    map.erase(bluewater::version);
    map["world_rect"]={-7600,-5580,18500,11990};
    return map;
}

int main(int argc,char** argv)try {
    json input=rules();
    input["japan_history"]=read("data/events/japan_timeline.json");
    input["japan_technologies_json"]=read("data/content/japan_technologies.json").dump();
    input["trade_roads_json"]=read("data/content/trade_road_routes.json").dump();
    input["coastal_ports"]=read("data/scenarios/japan_1400/coastal_ports.json").at("coastal_provinces");
    auto& map=input["map"]=read(argc>1?argv[1]:"data/scenarios/japan_1400/campaign_frontier.json");
    check(map.at(bluewater::version)==1,"New chart revision");
    auto prior=argc>2?read(argv[2]):previous_survey(map);
    check(prior.at("provinces").size()==8059,"v291-v295 fixture");
    const auto& ps=map.at("provinces");
    std::set<string> new_seas,reached;
    std::queue<string> pending;
    for(const auto& [id,p]:ps.items()) {
        if(!p.value("water",false))continue;
        if(!bluewater::member(p)){reached.insert(id);pending.push(id);continue;}
        new_seas.insert(id);
        if(military_detail::national_land(p)||!p.at("travel_neighbors").empty()||
           p.at("habitable")!=false || p.at("impassable")!=true || p.at("owner")!="Neutral")
            throw std::runtime_error("Playable water cell "+id);
        for(const auto& n:p.at("neighbors")){
            const auto& other=ps.at(n.get<string>());
            const auto& back=other.at("neighbors");
            if(!other.at("water").get<bool>() || std::find(back.begin(),back.end(),id)==back.end())
                throw std::runtime_error("Broken sea link at "+id);
        }
    }
    check(!new_seas.empty() && reached.size()==154,"Entire old sea network retained");
    while(!pending.empty()){
        const auto id=pending.front();pending.pop();
        for(const auto& next:ps.at(id).at("neighbors")){
            const auto link=next.get<string>();
            if(ps.at(link).value("water",false) && reached.insert(link).second)pending.push(link);
        }
    }
    check(reached.size()==154+new_seas.size(),"Every new sea accessible from a coastal sea");
    std::cout<<"Reachable water "<<reached.size()<<", offshore "<<new_seas.size()<<std::endl;

    Simulation sim;
    auto old_args=input;
    old_args["map"]=std::move(prior);
    old_args["command"]="start";
    call(sim,old_args);
    auto previous=call(sim,{{"command","save"}});
    input["command"]="start";
    auto start=call(sim,input);
    check(start.at("visibility").size()==ps.size(),"Complete initial visibility");
    auto fresh=call(sim,{{"command","save"}}).at("state");
    auto& old=previous.at("state");
    check(old.at("intelligence")==fresh.at("intelligence"),"Initial fog unchanged");
    check(old.at("countries")==fresh.at("countries"),"Opening country accounts unchanged");
    check(old.at("japan_history")==fresh.at("japan_history"),"Opening timeline unchanged");
    for(const auto& id:new_seas){
        const auto& zone=fresh.at("provinces").at(id);
        if(start.at("visibility").at(id)!=0 || zone.at("base_income")!=0 ||
           zone.at("season")!=systems::season(zone.at("latitude"),1))
            throw std::runtime_error("Unexpected visibility, income or season in "+id);
    }
    check(fresh.at("world_systems").at("rng")==old.at("world_systems").at("rng"),"Initial RNG unchanged");
    {
        auto a=old;
        systems::weather_month(a,901,7);
        systems::weather_month(fresh,901,7);
        check(fresh.at("world_systems").at("rng")==a.at("world_systems").at("rng"),"Weather preserves campaign random sequence");
        for(const auto& [id,p]:a.at("provinces").items())
            if(fresh.at("provinces").at(id).at("weather_index")!=p.at("weather_index"))
                throw std::runtime_error("Weather diverged on existing province "+id);
    }
    fresh.clear();
    input["command"]="load";
    input["save"]=argc>3?read(argv[3]):std::move(previous);
    const auto& legacy=input.at("save").at("state");
    auto loaded=call(sim,input);
    check(loaded.at("visibility").size()==ps.size(),"Expanded visibility on load");
    auto restored=call(sim,{{"command","save"}});
    auto& w=restored.at("state");
    check(w.at("provinces").size()==ps.size(),"Old geography expanded on load");
    check(w.at(bluewater::version)==1 && w.at("world_rect")==map.at("world_rect"),"Updated chart bounds");
    check(w.at("region_modules")==map.at("region_modules"),"New module bound");
    check(w.at("day")==legacy.at("day") && w.at("japan_history")==legacy.at("japan_history"),"Time and timeline receipts retained");
    check(w.at("world_systems").at("rng")==legacy.at("world_systems").at("rng"),"Loading consumes no weather RNG");
    check(w.at("intelligence")==legacy.at("intelligence"),"No unintended discoveries on migration");
    for(const auto& [id,loc]:w.at("provinces").items()){
        if(loc.at("neighbors")!=ps.at(id).at("neighbors"))throw std::runtime_error("Wrong coastal links "+id);
        if(new_seas.contains(id)){
            if(!loc.contains("weather") || loc.at("season")!=systems::season(loc.at("latitude"),w.at("month_of_year")))
                throw std::runtime_error("Offshore seasonal weather missing "+id);
            continue;
        }
        const auto& before=legacy.at("provinces").at(id);
        for(const auto field:{"owner","controller","development","rural","urban","weather","buildings","claims","cores"})
            if(loc.at(field)!=before.at(field))throw std::runtime_error(string("Changed ")+field+" on "+id);
    }
    // A duplicated new save with a missing offshore cell is corrupt, not legacy.
    const string first=*new_seas.begin();
    input["save"]=restored;
    input["save"]["state"]["provinces"].erase(first);
    check(!sim.request(input).value("ok",false),"Partial extension rejected");
    input["save"]["state"]["provinces"][first]=w.at("provinces").at(first);
    input["save"]["state"][bluewater::version]=9;
    check(!sim.request(input).value("ok",false),"Future version rejected");
    input["save"]=restored;
    call(sim,input);
    check(call(sim,{{"command","save"}}).at("state").at("log")==w.at("log"),"Migration notice emitted only once");

    // Exercise the real Adventurer rules. Advance just the actor subsystem in
    // this disposable world so the test need not simulate several centuries.
    const auto player=w.at("player_tag").get<string>();
    string local,far;
    for(const auto& id:new_seas){
        if(actors::block(w,player,"explore",id).empty())local=id;
        else far=id;
    }
    check(!local.empty() && !far.empty(),"Chart frontier plus distant hidden waters");
    check(!actors::start(w,player,"explore",far).value("ok",false),"Cannot leapfrog a distant sea");
    check(!actors::block(w,player,"colonize",local).empty(),"Water cannot be colonized");
    check(actors::start(w,player,"explore",local).value("ok",false),"Adventurer can survey adjacent sea");
    const auto& task=w.at("actors").at("tasks");
    int end=0;
    for(const auto& item:task)if(item.at("target")==local)end=item.at("end_day");
    check(end>w.at("day").get<int>(),"Survey has a completion time");
    w["day"]=end;
    actors::daily(w);
    const auto& observer=w.at("intelligence").at("observers").at(player);
    check(observer.at("seen_owners").at(local)=="Neutral","Exploration stored in observer memory");
    auto view=intelligence_view(w);
    check(view.at("visibility").at(local)==1 && view.at("visibility").at(far)==0,"Discovery is charted, not live vision");
    check(!actors::block(w,player,"explore",local).empty(),"Already surveyed");
    validate_intelligence_state(w);

    // Check chained exploration through the actual mission lifecycle. Only the
    // test treasury and clock are accelerated. No ownership or fog is edited.
    const auto revision=observer.at("revision").get<int>();
    const auto live=observer.at("visible");
    auto uncharted=new_seas;
    uncharted.erase(local);
    w["countries"][player]["treasury"]=1000000.;
    while(!uncharted.empty()){
        const auto count=uncharted.size();
        for(auto it=uncharted.begin();it!=uncharted.end();){
            if(!actors::block(w,player,"explore",*it).empty()){++it;continue;}
            if(!actors::start(w,player,"explore",*it).value("ok",false))
                throw std::runtime_error("Survey dispatch failed at "+*it);
            int until=0;
            for(const auto& item:task)if(item.at("target")==*it)until=item.at("end_day");
            if(until<=w.at("day").get<int>())throw std::runtime_error("Invalid survey timer at "+*it);
            w["day"]=until;
            actors::daily(w);
            if(!intelligence_explored(w,*it,player))throw std::runtime_error("Survey failed at "+*it);
            it=uncharted.erase(it);
        }
        if(uncharted.size()==count)throw std::runtime_error("Survey blocked before "+*uncharted.begin());
    }
    check(observer.at("revision").get<int>()==revision+int(new_seas.size())-1,"One chart update per successful survey");
    intelligence_update(w,player);
    auto charted=intelligence_view(w).at("visibility");
    for(const auto& id:new_seas)if(charted.at(id)!=1)throw std::runtime_error("Lost survey or live vision at "+id);
    check(observer.at("visible")==live,"Surveys do not increase live sight");
    validate_intelligence_state(w);
    std::cout<<"Successfully surveyed all "<<new_seas.size()<<" offshore sectors.\n";
    std::cout<<checks<<" native ocean checks passed. First discovery "<<local<<"."<<std::endl;
    return 0;
}catch(const std::exception& e){std::cerr<<"FAIL after "<<checks<<" checks: "<<e.what()<<'\n';return 1;}
