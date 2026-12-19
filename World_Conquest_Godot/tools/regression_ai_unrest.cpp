#include "native_test_support.hpp"

// No content files are required. Exercise multiple tiles with identical inputs.
static json sample(){
    json w={{"id","japan_1400"},{"player_tag","JP"}};
    for(auto tag:{"JP","J1","J2"})w["countries"][tag]=json::object();
    for(int i=0;i<768;++i){
        const char* owner=i?"J1":"JP";
        w["provinces"][std::to_string(i)]={{"owner",owner},{"controller",owner},
            {"habitable",true},{"resource","grain"},{"unrest",0.}};
    }
    wc::nation_initialize(w,json::object());
    return w;
}

int main() try {
    const auto rules=json::object();
    auto w=sample();
    auto tick=[&](json& state,int day){return wc::nation_daily_ready(state,rules,day);};
    tick(w,1);
    auto& p=w["provinces"];
    check(!p["0"].contains("ai_unrest"),"player remains daily");
    std::set<int> dates;
    for(int i=1;i<768;++i)dates.insert(p[std::to_string(i)].at("ai_unrest").at(1).get<int>());
    check(dates.size()==7 && *dates.begin()==2 && *dates.rbegin()==8,"all weekly slots used");
    for(int i=0;i<768;++i)p[std::to_string(i)]["religious_unrest"]=10.;
    auto saved=json::parse(w.dump());
    tick(w,2);
    check(p["0"]["unrest"]==wc::nation_detail::round3(.583+(45.-.583)/60.),"player responds immediately");
    for(int d=3;d<=8;++d)tick(w,d);
    wc::sim_jobs::start({8,16});
    for(int d=2;d<=8;++d)tick(saved,d);
    check(w==saved,"loaded parallel run equals serial run");
    for(int i=1;i<768;++i)check(p[std::to_string(i)]["ai_unrest"][2]==45.,"bounded review");
    p["1"]["controller"]="JP";
    p["2"]["owner"]="J2";p["2"]["controller"]="J2";
    p["3"]["unrest"]=46.;
    p["4"]["unrest"]=100.;p["400"]["unrest"]=100.;
    w["nation"]["rebel_progress"]={{"4",99.},{"400",99.},{"5",2.}};
    w["military"]["sieges"]["6"]=json::object();
    const auto events=tick(w,9);
    check(events.size()==2 && events[0]["province"]=="4" && events[1]["province"]=="400","revolt order");
    check(!p["1"].contains("ai_unrest") && p["2"]["ai_unrest"][0]=="J2","occupation and new owner");
    check(!p["3"].contains("ai_unrest") && !p["5"].contains("ai_unrest") && !p["6"].contains("ai_unrest"),"risk and siege");
    check(w["nation"]["rebel_progress"]["5"]==1.,"daily progress");
    w["military"]["wars"]["J1|J2"]={{"active",true},{"a","J1"},{"b","J2"}};
    tick(w,10);
    check(!p["2"].contains("ai_unrest") && !p["7"].contains("ai_unrest"),"war interrupts both sides");
    auto old=sample();old["id"]="elsewhere";
    tick(old,1);
    check(!old["provinces"]["1"].contains("ai_unrest"),"regional gate");
    wc::sim_jobs::shutdown();
    std::cout<<"PASS "<<checks<<" unrest checks\n";
    return 0;
} catch(const std::exception& e){std::cerr<<e.what()<<'\n';return 1;}
