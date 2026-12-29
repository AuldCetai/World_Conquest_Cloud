#include "native_test_support.hpp"
#include <algorithm>
#include <set>
#include "../native/sim_cpu.hpp"
using namespace wc;

static json call(Simulation& sim,const json& in) {
    auto result=sim.request(in);
    if(!result.value("ok",false))
        throw std::runtime_error(in.at("command").get<std::string>()+": "+result.value("message","Failed."));
    return result;
}

static json original_chart(json map){
    auto& cells=map.at("provinces");
    for(auto at=cells.begin();at!=cells.end();){
        if(bluewater::member(*at))at=cells.erase(at);else ++at;
    }
    for(auto& row:cells)if(row.value("water",false)){
        auto& edges=row.at("neighbors");
        for(auto i=edges.begin();i!=edges.end();){
            if(cells.contains(i->get<std::string>()))++i;else i=edges.erase(i);
        }
    }
    auto& modules=map.at("region_modules");
    for(auto i=modules.begin();i!=modules.end();){
        if(i->at("id")=="bluewater")i=modules.erase(i);else ++i;
    }
    map.erase(bluewater::version);
    map["world_rect"]={-7600,-5580,18500,11990};
    return map;
}

int main(int argc,char** argv)try {
    if(argc<3)throw std::runtime_error("Specify the previous 8213 and new southern campaign JSON paths.");
    const auto previous=read(argv[1]);
    const auto active=read(argv[2]);
    check(previous.at("provinces").size()==8213,"Expected the first ocean chart");
    check(active.at(southern::version)==1,"Expected the southern chart");
    json input=rules();
    input["japan_history"]=read("data/events/japan_timeline.json");
    input["japan_technologies_json"]=read("data/content/japan_technologies.json").dump();
    input["trade_roads_json"]=read("data/content/trade_road_routes.json").dump();
    input["coastal_ports"]=read("data/scenarios/japan_1400/coastal_ports.json").at("coastal_provinces");

    // Optional repeat count runs a headless, freshly seeded timing comparison.
    // Time only the native requests. Reading files and rendering are excluded.
    sim_jobs::start(sim_jobs::detect(),argc>4?std::stoul(argv[4]):0);
    if(argc>3){
        std::cout<<"Probe "<<Simulation{}.request({{"command","ping"}}).dump()<<std::endl;
        using clock=std::chrono::steady_clock;
        const auto ms=[](auto t){return std::chrono::duration<double,std::milli>(clock::now()-t).count();};
        const auto run=[&](const json& chart,const std::string& tag){
            Simulation sim;
            input["map"]=chart;
            input["country"]=tag;
            input["command"]="start";
            auto t=clock::now();
            auto initial=call(sim,input);
            auto startup=ms(t);
            const int d0=initial.at("day");
            t=clock::now();
            auto end=call(sim,{{"command","advance"},{"days",31},{"compact_snapshot",true}});
            auto month=ms(t);
            auto days=end.at("day").get<int>()-d0;
            std::cout<<"TIMING cells="<<chart.at("provinces").size()<<" country="<<tag
                     <<" start_ms="<<startup<<" elapsed_ms="<<month<<" days="<<days<<" final="<<end.at("date").dump()<<std::endl;
            if(days!=31)throw std::runtime_error("Time blocked before requested interval");
        };
        for(int i=0;i<std::stoi(argv[3]);++i){
            run(previous,"JASH");
            run(active,"JASH");
            run(active,"SBEN");
        }
        return 0;
    }
    for(bool old_ocean:{true,false}){
        Simulation sim;
        input["command"]="start";
        input["map"]=old_ocean?original_chart(previous):previous;
        std::cout<<"Starting "<<input.at("map").at("provinces").size()<<" cells"<<std::endl;
        call(sim,input);
        if(!old_ocean)call(sim,{{"command","advance"},{"days",33}});
        auto prior=call(sim,{{"command","save"}});
        auto& old=prior.at("state");
        old["countries"]["JASH"]["treasury"]=6543.21;
        input["command"]="load";
        input["map"]=active;
        input["save"]=prior;
        call(sim,input);
        auto result=call(sim,{{"command","save"}});
        const auto& now=result.at("state");
        check(now.at("provinces").size()==active.at("provinces").size(),"Province count");
        check(now.at(southern::version)==1,"Migration version");
        check(now.at("world_systems").at("rng")==old.at("world_systems").at("rng"),"Existing weather generator");
        for(const auto field:{"player_tag","date","day","campaign_options","japan_history"})
            if(now.at(field)!=old.at(field))throw std::runtime_error(std::string("Replaced ")+field);
        for(const auto& [tag,c]:old.at("countries").items())
            for(const auto field:{"treasury","index","capital","capital_province","household_people","budget"})
                if(c.contains(field)&&c.at(field)!=now.at("countries").at(tag).at(field))
                    throw std::runtime_error(tag+" changed "+field);
        for(const auto& [id,p]:old.at("provinces").items())
            for(const auto field:{"owner","controller","development","rural","urban","weather","buildings","claims","cores"})
                if(p.contains(field)&&p.at(field)!=now.at("provinces").at(id).at(field))
                    throw std::runtime_error(id+" changed "+field);
        std::string first;
        for(const auto& [id,p]:active.at("provinces").items())if(southern::member(p)){
            if(first.empty())first=id;
            const auto& actual=now.at("provinces").at(id);
            if(military_detail::level(actual,"Harbor")!=military_detail::level(p,"Harbor"))
                throw std::runtime_error("Mismatched harbor on restored chart "+id);
            if(!actual.contains("weather")||actual.at("owner")!=p.at("owner"))throw std::runtime_error("Bad added province "+id);
            for(const auto& other:p.at("neighbors")){
                const auto& edges=now.at("provinces").at(other.get<std::string>()).at("neighbors");
                if(std::find(edges.begin(),edges.end(),id)==edges.end())throw std::runtime_error("Bad edge at "+id);
            }
        }
        check(!first.empty(),"New provinces");
        for(const auto field:{"areas","market_centres"})
            for(const auto& [key,entry]:active.at(field).items())if(!now.at(field).contains(key))
                throw std::runtime_error("Missing active entry "+key);
        for(const auto& [id,army]:old.at("military").at("armies").items()){
            const auto& present=now.at("military").at("armies").at(id);
            if(army.at("owner")!=present.at("owner")||army.at("province")!=present.at("province"))
                throw std::runtime_error("Pre-existing army changed "+id);
        }
        std::set<std::string> commanders;
        for(const auto& army:now.at("military").at("armies"))if(!army.value("general_id",std::string{}).empty())
            commanders.insert(army.at("owner").get<std::string>());
        for(const auto& [tag,c]:active.at("countries").items())if(southern::member(c)&&c.value("playable",true))
            check(bool(commanders.count(tag)),"Starting officer for a new army");
        for(const auto& [tag,c]:active.at("countries").items())if(southern::member(c))
            check(now.at("countries").at(tag).contains("household_people"),"New country court");
        input["save"]=result;
        call(sim,input);
        auto repeated=call(sim,{{"command","save"}});
        check(repeated.at("state").at("log")==now.at("log"),"No repeated survey notice");
        check(repeated.at("state").at("military").at("armies").size()==now.at("military").at("armies").size(),"No duplicated armies");
        call(sim,{{"command","advance"},{"days",old_ocean?2:35}});
        input["save"]["state"]["provinces"].erase(first);
        check(!sim.request(input).value("ok",false),"Partial extension rejected");
        input["save"]=result;
        input["save"]["state"][southern::version]=9;
        check(!sim.request(input).value("ok",false),"Unsupported future survey rejected");
        input.erase("save");
        std::cout<<"Restored and advanced "<<now.at("provinces").size()<<" provinces"<<std::endl;
    }
    const auto& countries=active.at("countries");
    auto first_tag=std::find_if(countries.begin(),countries.end(),[](const auto& c){
        return southern::member(c)&&c.value("playable",true);
    });
    check(first_tag!=countries.end(),"Playable new country");
    const auto selected=first_tag.key();
    Simulation campaign;
    input["map"]=active;
    input["country"]=selected;
    input["command"]="start";
    auto ui=call(campaign,input);
    auto live=call(campaign,{{"command","save"}}).at("state");
    check(live.at("player_tag")==selected,"Selected country");
    check(!ui.contains("shogunate"),"No foreign shogunate UI");
    for(const auto& [id,p]:active.at("provinces").items())if(southern::member(p)){
        const auto& row=live.at("provinces").at(id);
        if(military_detail::level(row,"Harbor")!=military_detail::level(p,"Harbor"))
            throw std::runtime_error("Mismatched opening port "+id);
    }
    for(const auto& [id,p]:live.at("provinces").items()){
        if(p.at("water")==false && p.at("owner")=="Neutral" && military_detail::level(p,"Harbor")>0)
            throw std::runtime_error("Neutral harbor unexpectedly developed "+id);
    }
    const auto& armies=live.at("military").at("armies");
    std::set<std::string> represented;
    for(const auto& row:armies)represented.insert(row.at("owner").get<std::string>());
    for(const auto& [tag,c]:countries.items())if(southern::member(c)&&c.value("playable",true)){
        if(!represented.count(tag))throw std::runtime_error(tag+" has no starting troops");
        if(c.value("settlement_kind","")=="community")
            check(live.at("countries").at(tag).at("government_type")=="tribal","Community council");
        const auto cap=c.at("capital").get<std::string>();
        if(active.at("provinces").at(cap).at("owner")!=tag)throw std::runtime_error(tag+" starts outside own seat");
        check(live.at("countries").at(tag).at("capital")==cap,"National capital");
        if(selected==tag)check(ui.at("visibility").at(cap)==2,"Own capital visible");
    }
    const auto hidden=std::count(ui.at("visibility").begin(),ui.at("visibility").end(),json(0));
    check(hidden>0,"Starting fog retained");
    std::cout<<"Started "<<selected<<", hidden provinces "<<hidden<<std::endl;
    std::cout<<"Southern migration passed "<<checks<<" checks"<<std::endl;
    return 0;
}catch(const std::exception& e){std::cerr<<"Southern migration failed after "<<checks<<" checks: "<<e.what()<<std::endl;return 1;}
