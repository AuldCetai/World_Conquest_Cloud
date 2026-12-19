// Build with -I native -I native/vendor, then pass a native save file.
#include "sim_jobs.hpp"
#include "state_finance.hpp"
#include <chrono>
#include <fstream>
#include <iostream>

int main(int argc,char** argv) try {
    using namespace wc;
    using json=nlohmann::json;
    if(argc!=2)throw std::runtime_error("Expected a native campaign save");
    auto fixture=json::parse(std::ifstream(argv[1])).at("state");
    std::vector<std::string> locations;
    for(auto& row:fixture.at("provinces").items()){
        if(!state_finance::land(row.value()))continue;
        const auto owner=state_finance::text(row.value(),"owner");
        if(owner=="Neutral")continue;
        if(locations.empty()||fixture["provinces"].at(locations.front()).at("owner")!=owner)
            locations.push_back(row.key());
        if(locations.size()==2)break;
    }
    if(locations.size()!=2)throw std::runtime_error("Need two owners");
    province_ram::enable(fixture);
    std::string reference;
    for(unsigned width:{1u,2u,4u,6u,8u}){
        sim_jobs::start({8,8},width);
        auto state=fixture;
        auto& p=state["provinces"].at(locations[0]);
        const auto other=state["provinces"].at(locations[1]).at("owner");
        const auto start=state_finance::day(state);
        const auto before=std::chrono::steady_clock::now();
        std::set<std::string> alive;
        for(int i=1;i<=32;++i){
            state["day"]=start+i;
            if(i==2)p["controller"]=other;
            if(i==4)p["owner"]=other;
            if(i==6)p["authority_modifiers"]={{{"amount",-4.},{"expires_day",start+11}}};
            if(i==8)p["buildings"]["Courthouse"]=3;
            if(i==12)p["urban"]=p.at("urban").get<int>()+800;
            alive.clear();
            state_finance::daily_and_refresh(state,&alive);
            if(i==17)state_finance::month(state,99999);
        }
        const auto elapsed=std::chrono::steady_clock::now()-before;
        const auto result=state.dump()+json(alive).dump();
        if(width==1)reference=result;
        if(result!=reference)throw std::runtime_error("Finance diverged across worker counts");
        std::cout<<sim_jobs::lanes()<<" lanes "<<std::chrono::duration<double,std::milli>(elapsed).count()/32
                 <<" ms/day hash "<<std::hash<std::string>{}(result)<<std::endl;
    }
    sim_jobs::shutdown();
}catch(const std::exception& e){std::cerr<<e.what()<<std::endl;return 1;}
