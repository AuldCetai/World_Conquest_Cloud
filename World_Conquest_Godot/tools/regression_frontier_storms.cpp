#include "frontier_storms.hpp"
#include "province_ram.hpp"
#include <iostream>
#include <fstream>
#include <set>
using namespace wc::frontier_storms;
void check(bool pass,const char* why){if(!pass)throw std::runtime_error(why);}
int main(){
    auto source=json::parse(std::ifstream("data/scenarios/japan_1400/campaign_frontier.json"));
    json w={{"date",{{"month",1},{"day",1},{"year",1400}}},{"player_tag","TSIR"},{"day",0},{"log",json::array()},
            {"region_modules",source.at("region_modules")}};
    for(auto& [id,p]:source.at("provinces").items()){
        auto& dst=w["provinces"][id];
        for(auto k:{"x","y","owner","name","habitable","water"})dst[k]=p.at(k);
        dst["weather_effects"]={{"production",1.},{"movement",1.},{"supply",1.},{"attrition",0.},{"battle",1.}};
    }
    source.clear();
    int checks=0;
    for(int lane=0;lane<10;++lane){
        w["day"]=0;
        spawn(w,lane,14,180.,0.,0.);
        for(int i=0;i<15;++i){
            w["day"]=i;
            daily(w);
            if(i==6){
                auto copy=json::parse(w.dump());
                daily(copy);
                daily(w);
                check(copy==w,"Reload diverged");
            }
        }
        check(!w.contains("cyclone") && w.contains("storm_recovery"),"Missing storm or expiry");
        for(const auto& [id,due]:w.at("storm_recovery").items()){
            auto& p=w.at("provinces").at(id);
            auto view=wc::province_ram::weather_view(p);
            check(view.at("production")<1. && view.at("movement")>1. && view.at("supply")<1.,"No penalties");
            check(view.at("production")>=.64 && p.at("habitable") && !p.at("water").get<bool>(),"Invalid loss");
            wc::province_ram::pack_numbers(p["weather_effects"],wc::province_ram::weather_keys);
            check(view==wc::province_ram::weather_view(p),"Weather differs in packed mode");
            wc::province_ram::unpack_numbers(p["weather_effects"],wc::province_ram::weather_keys);
            ++checks;
        }
        w["day"]=82;
        daily(w);
        check(!w.contains("storm_recovery"),"Permanent damage");
        for(const auto& p:w.at("provinces"))check(!p.contains("storm_damage"),"Orphan penalty");
    }
    w["provinces"]=json::object();
    int storms=0;
    std::set<int> lanes;
    for(int day=1;day<=33600;++day){
        const int month=(day/28)%12+1;
        w["day"]=day;
        w["date"]={{"year",1400+day/336},{"month",month},{"day",day%28+1}};
        daily(w);
        if(w.contains("cyclone") && w.at("cyclone").at("start")==day){
            check(month>=5 && month<=11,"Off-season storm");
            ++storms;
            lanes.insert(w.at("cyclone").at("lane").get<int>());
        }
    }
    check(storms>80 && storms<250 && lanes.size()==10,"Unbalanced frequency");
    std::cout << "PASS 10 tracks, " << checks << " affected districts, complete recovery. "
              << storms << " starts in 100 seasonal cycles.\n";
}
