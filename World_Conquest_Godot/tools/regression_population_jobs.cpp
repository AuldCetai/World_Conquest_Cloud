// Standalone, no data files needed. Build like the native population fixture.
#include "../native/japan_population.hpp"
#include <iostream>

namespace {
using wc::json;
using std::string;
namespace jobs=wc::sim_jobs;
void require(bool ok,const char* why){if(!ok)throw std::runtime_error(why);}
json fixture(){
    json w={{"id","japan_1400"},{"player_tag","P"},{"day",1}};
    for(auto tag:{"P","AI","WAR"})w["countries"][tag]={{"stability",72}};
    w["military"]["wars"]["WAR|P"]={{"a","WAR"},{"b","P"},{"active",true}};
    for(int n=0;n<192;++n){
        const auto key=std::to_string(n);
        const string tag=n<144?"AI":n<168?"P":"WAR";
        for(bool hill:{false,true}){
            const auto id=key+(hill?"H":"V");
            auto& p=w["provinces"][id];
            p={{"owner",tag},{"controller",tag},{"id",id},{"habitable",true},
               {"terrain",hill?"Mountains":"Plains"},{"unrest",0},{"urban",1000},
               {"rural",hill?29000:9000},{"buildings",{{"Farm",2}}},
               {"demographics",{{"cultures",{{hill?"A":"B",100.}}},{"religions",{{"Zen",100.}}}}},
               {"neighbors",json::array({key+(hill?"V":"H")})}};
        }
    }
    return w;
}

json run(unsigned lanes,bool reload){
    jobs::start({8,16},lanes);
    require(jobs::lanes()==lanes,"worker setup");
    const json config={{"buildings",{{"Farm",{{"workforce","rural"},{"workers",5000}}}}}};
    auto w=fixture();
    int total=192*40000;
    for(int month=2;month<=7;++month){
        if(month==5)w["military"]["wars"]["AI|P"]={{"a","AI"},{"b","P"},{"active",true}};
        w["day"]=month*30;
        if(reload)for(auto& p:w.at("provinces"))wc::province_ram::pack(p);
        wc::jp_population::advance(w,config,month);
        int next=0,deferred=0,moved=0,net=0;
        for(auto& [key,p]:w.at("provinces").items()){
            wc::province_ram::unpack(p);
            const auto& r=p.at("jp_population");
            const int wait=r.value("migration_wait",0);
            const int out=r.at("outgoing");
            require(wait>=0 && wait<=2,"bounded deferral");
            const bool quiet=p.at("owner")=="AI" && month<5;
            if(!quiet)require(!wait,"player and wartime review");
            if(key.back()=='H'){
                if(wait){++deferred;require(!out,"no early migrants");}
                else {++moved;require(out>0,"reviewed pressure causes migration");}
                if(!quiet)require(out<=18,"wartime never replays old months");
            }else require(p.contains("jp_vacancies"),"missing workforce warning");
            total+=r.at("natural").get<int>();
            next+=p.at("urban").get<int>()+p.at("rural").get<int>();
            net+=r.at("incoming").get<int>()-out;
        }
        require(next==total && !net,"population conservation");
        if(month<5)require(deferred>0 && moved>48,"quiet reviews spread over months");
        if(reload){
            w=json::parse(w.dump());
            const auto after=w;
            wc::jp_population::advance(w,config,month);
            require(w==after,"duplicate settlement after reload");
        }
    }
    jobs::shutdown();
    return w;
}
}

int main() try {
    const auto expected=run(1,false);
    for(unsigned n:{2,4,6,8})require(run(n,true)==expected,"worker count or reload changed settlement");
    std::cout<<"PASS population jobs, packed reload, workforce, war, migration and 1/2/4/6/8 lanes\n";
} catch(const std::exception& e){jobs::shutdown();std::cerr<<"FAIL "<<e.what()<<'\n';return 1;}
