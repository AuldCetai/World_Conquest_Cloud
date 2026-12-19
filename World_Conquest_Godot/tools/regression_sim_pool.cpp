// Run from the game root. This test never writes to the user save directory.
#include "native_test_support.hpp"
#include "../native/sim_cpu.hpp"
#include <atomic>
#include <chrono>
#include <set>
#include <thread>

static void check_workers(){
    namespace jobs=wc::sim_jobs;
    for(unsigned cores=1;cores<=16;++cores){
        unsigned want=cores>=8?8:cores>=6?6:cores>=4?4:cores>=2?2:1;
        check(jobs::tier(cores)==want,"physical core tier");
    }
    for(unsigned lane:{2u,4u,6u,8u}){
        jobs::start({lane,lane*2});
        check(jobs::lanes()==lane,"SMT counted as physical cores");
        std::array<std::atomic<int>,1013> visits{};
        for(int i=0;i<32;++i)jobs::parallel_for(visits.size(),17,[&](size_t a,size_t b){
            if(!a && !i)std::this_thread::sleep_for(std::chrono::milliseconds(8));
            jobs::parallel_for(b-a,3,[&](size_t x,size_t y){for(;x<y;++x)++visits[a+x];});
        });
        for(auto& n:visits)check(n==32,"gap, duplicate or nested job");
        const auto [tasks,stolen]=jobs::pool->totals();
        check(tasks==32*60,"job counter");
        std::cout<<lane<<" threads "<<tasks<<" tiles "<<stolen<<" stolen\n";
        bool caught=false;
        try {
            jobs::parallel_for(900,1,[](size_t i,size_t){if(i==350)throw std::runtime_error("test");});
        } catch(const std::runtime_error&){caught=true;}
        check(caught,"lost worker exception");
        std::atomic<int> done=0;
        jobs::parallel_for(123,1,[&](size_t,size_t){++done;});
        check(done==123,"pool reuse after exception");
        jobs::shutdown();
    }
}

static void payroll(){
    auto input=rules();
    input["map"]=read("data/scenarios/japan_1400/campaign_ming.json");
    input["country"]="JMNG";
    input["trade_roads"]=read("data/content/trade_road_routes.json");
    input["japan_technologies_json"]=read("data/content/japan_technologies.json").dump();
    input["japan_events_json"]=read("data/events/japan_events_1400_1600.json").dump();
    input["command"]="start";
    wc::Simulation sim;
    auto reply=sim.request(input);
    check(reply.value("ok",false),"campaign start");
    auto step=[&](int target){
        for(int attempt=0;attempt<100 && reply.at("day").get<int>()<target;++attempt){
            if(!reply.at("events").empty())reply=sim.request({{"command","event"},{"option",0}});
            else reply=sim.request({{"command","advance"},{"days",target-reply.at("day").get<int>()},{"compact_snapshot",true}});
            check(reply.value("ok",false),"advance or acknowledge");
        }
        check(reply.at("day")==target,"unexpected day");
    };
    auto reload=[&](const json& saved){
        input["command"]="load";
        input["save_json"]=saved.dump();
        reply=sim.request(input);
        check(reply.value("ok",false),"load");
    };
    step(7);
    auto midway=json::parse(sim.save_text());
    const auto& first=midway.at("state").at("economy");
    std::set<int> dates;
    for(const auto& [tag,value]:first.at("paydays").items()){
        check(tag!="JMNG" && value>=2 && value<=28,"invalid date");
        if(first.at("frozen").contains(tag))dates.insert(value.get<int>());
    }
    check(dates.size()>=20,"paydays clustered");
    const auto early=first.at("paid").get<std::set<std::string>>();
    check(early.count("JMNG") && early.size()>1,"early payments");
    auto verify=[&](){
        step(28);
        auto state=json::parse(sim.save_text()).at("state");
        auto& ledger=state.at("economy");
        auto paid=ledger.at("paid").get<std::set<std::string>>();
        check(paid.size()==ledger.at("paid").size(),"duplicate payday");
        for(const auto& [tag,row]:ledger.at("frozen").items()){
            check(paid.count(tag)>0,"missed payday");
            const auto& history=state.at("countries").at(tag).at("finance_history");
            check(history.size()==1,"double credit after reload");
        }
        return paid;
    };
    auto expected=verify();
    reload(midway);
    check(expected==verify(),"changed payment coverage after reload");
    step(32);
    auto second=json::parse(sim.save_text()).at("state").at("economy");
    check(second.at("payday_month")==2 && second.at("paid")==json::array({"JMNG"}),"month change");
    // Emulate an older day-one campaign with no rota. Finish the current
    // cycle on the historical J payday then adopt the new one on day 32.
    input["command"]="start";
    input.erase("save_json");
    reply=sim.request(input);
    auto old=json::parse(sim.save_text());
    auto& economy=old["state"]["economy"];
    economy.erase("paydays");economy.erase("payday_month");
    reload(old);
    step(9);
    check(json::parse(sim.save_text())["state"]["economy"]["paid"].size()==1,"legacy payments early");
    step(10);
    check(json::parse(sim.save_text())["state"]["economy"]["paid"].size()==expected.size(),"legacy payday");
    step(32);
    check(json::parse(sim.save_text())["state"]["economy"]["payday_month"]==2,"legacy handover");
}

int main() try {
    check_workers();
    wc::sim_jobs::start(wc::sim_jobs::detect());
    payroll();
    wc::sim_jobs::shutdown();
    std::cout<<"PASS "<<checks<<" worker and payroll checks\n";
} catch(const std::exception& e) {
    std::cerr<<"FAIL "<<checks<<" "<<e.what()<<"\n";
    return 1;
}
