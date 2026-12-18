// From project root: build as a native C++20 optimized test and run with
// [country] [days] [optional directory for deterministic comparison files].
// No UI, file IO, player event decision or save time in the advance timings.
#include "native_test_support.hpp"
#include <chrono>
#include <numeric>
using Clock = std::chrono::steady_clock;
template<class F> double timed(F f) {
    auto t=Clock::now(); f();
    return std::chrono::duration<double,std::milli>(Clock::now()-t).count();
}
static json stats(std::vector<double> v) {
    if(v.empty()) return nullptr;
    std::sort(v.begin(),v.end());
    double sum=std::accumulate(v.begin(),v.end(),0.);
    return {{"n",v.size()},{"total",sum},{"mean",sum/v.size()},{"median",v[v.size()/2]},
            {"p95",v[size_t(.95*(v.size()-1))]},{"max",v.back()}};
}
int main(int argc,char** argv) try {
    const std::string tag=argc>1?argv[1]:"JJOS";
    const int days=argc>2?std::stoi(argv[2]):120;
    auto input=rules();
    input["map"]=read("data/scenarios/japan_1400/campaign.json");
    input["trade_roads"]=read("data/content/trade_road_routes.json");
    input["japan_technologies_json"]=read("data/content/japan_technologies.json").dump();
    input["japan_events_json"]=read("data/events/japan_events_1400_1600.json").dump();
    input["event_rules"]=read("data/events/events.json");
    input["country"]=tag; input["command"]="start";
    wc::Simulation sim; json result,report={{"country",tag},{"locations",input["map"]["provinces"].size()}};
    report["start_ms"]=timed([&]{result=sim.request(input);});
    check(result.value("ok",false),"campaign did not start");
    auto save=[&](std::string name,const json& data){
        if(argc>3)std::ofstream(std::string(argv[3])+"/"+name+".json",std::ios::binary)<<data.dump();
    };
    json finance, log=json::array();
    auto refresh=[&]{finance=sim.request({{"command","finance"},{"compact",true}});};
    refresh(); check(finance.value("ok",false),"No financial report");
    report["opening"]=finance.at("finance").at("net");
    save("finance",finance);
    std::vector<double> finances,ordinary,rollovers,advance,serialize;
    for(int i=0;i<32;++i) finances.push_back(timed(refresh));
    for(int i=0;i<days;++i){
        for(int n=0;n<40&&!result.at("events").empty();++n)
            result=sim.request({{"command","event"},{"option",0}});
        const int from=result.at("day");
        double dt=timed([&]{result=sim.request({{"command","advance"},{"days",1},{"compact_snapshot",true}});});
        check(result.at("day")==from+1,"Advance did not run");
        advance.push_back(dt);
        if(result.at("date").at("day")==1){
            rollovers.push_back(dt);
            refresh(); log.push_back({{"day",from+1},{"finance",finance.at("finance")}});
        } else ordinary.push_back(dt);
        std::string raw;
        serialize.push_back(timed([&]{raw=result.dump();}));
        if(!i)report["compact_bytes"]=raw.size();
    }
    save("months",log);
    auto snapshot=sim.request({{"command","save"}});
    save("state",snapshot);
    report["save_bytes"]=snapshot.dump().size();
    report["finance_ms"]=stats(finances);
    report["ordinary_ms"]=stats(ordinary);
    report["month_start_ms"]=stats(rollovers);
    report["all_days_ms"]=stats(advance);
    report["compact_encode_ms"]=stats(serialize);
    std::cout<<report.dump(2)<<"\n";
    return 0;
} catch(const std::exception& e){std::cerr<<e.what()<<"\n";return 1;}
