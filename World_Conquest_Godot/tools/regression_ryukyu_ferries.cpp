// Standalone C++20. Run from the project directory after the campaign is regenerated.
#include "native_test_support.hpp"
#include <cmath>

namespace md=wc::military_detail;
namespace roads=wc::japan_roads;
using std::string;

int main(){
    json world={{"id","japan_1400"},{"day",1},{"player_tag","A"}};
    world["countries"]["A"]={{"capital","home"},{"treasury",10000.}};
    auto& p=world["provinces"];
    for(const string id:{"home","port","land"}){
        p[id]={{"owner","A"},{"controller","A"},{"habitable",true},{"terrain","Plains"},
               {"vegetation","Grassland"},{"buildings",{{"Barracks",1}}}};
    }
    p["home"]["neighbors"]={"port"};
    p["port"]["neighbors"]={"home","land"};
    p["land"]["neighbors"]={"port"};
    json army={{"regiments",json::array({json{{"unit","infantry"},{"men",200}}})}};
    auto days=[&](){return md::travel_days(world,army,"home","port");};
    auto supply=[&](){return md::SupplyAtlas{}.line(world,"A","port");};
    auto length=[&](double distance){
        p["home"]["ferry_neighbors"]["port"]=distance;
        p["port"]["ferry_neighbors"]["home"]=distance;
    };
    check(days()==8 && supply().ratio==1.,"Unmarked Japan route unchanged");
    length(60.);
    const int short_days=days();
    check(short_days>8 && md::route(world,"home","port","A").size()==2,"Passable without a Harbor");
    check(days()==md::travel_days(world,army,"port","home"),"Symmetric ferry");
    length(300.);
    check(days()>short_days && days()==12,"Longer voyage costs more time");
    length(10000.);
    check(days()==12,"Bounded crossing time");
    const double baseline=supply().ratio;
    check(baseline>0. && baseline<1.,"Supplies reach the far shore");
    p["home"]["road_upgrade"]=2;
    p["port"]["road_upgrade"]=2;
    check(days()==12 && supply().ratio==baseline && !supply().improved,"Highways never accelerate boats");
    check(md::travel_days(world,army,"port","land")==6,"Adjacent mixed road grades unchanged");
    auto mixed=md::SupplyAtlas{}.line(world,"A","land");
    check(mixed.links==2 && mixed.improved==1,"Road grading resumes after disembarking");
    std::vector<string> chosen;
    auto recruitment=md::japan_training_sites(world,"A","port",{{"port",{"home","land"}}},{"port"},{"infantry"},chosen);
    check(recruitment.value("ok",false) && chosen.size()==1 && chosen.front()=="land","Recruitment prefers faster inland approach");
    p["home"]["buildings"]["Harbor"]=10;
    p["port"]["buildings"]["Harbor"]=10;
    check(days()==11 && supply().ratio>baseline && supply().ratio<1.,"Port handling improves crossing time and supply");
    md::dispatch(world,army,"home","port");
    check(army.at("movement").at("travel_days")==days(),"Actual dispatch matches ETA");
    p["port"]["impassable"]=true;
    check(!supply().ratio && md::route(world,"home","port","A").empty(),"Ferries respect blocked destinations");
    const auto campaign=read("data/scenarios/japan_1400/campaign.json");
    const auto& provinces=campaign.at("provinces");
    const auto geometry=read("data/regions/ryukyu/geometry.json");
    for(const auto& edge:geometry.at("ferries")){
        const auto a=edge.at(0).get<string>(),b=edge.at(1).get<string>();
        const auto& from=provinces.at(a);
        const auto& to=provinces.at(b);
        const double cost=roads::ferry_cost(from,b,to);
        check(cost>1. && cost<=1.5 && cost==roads::ferry_cost(to,a,from),"Real reciprocal crossing bounded");
        check(md::travel_days(campaign,army,a,b)==md::travel_days(campaign,army,b,a),"Both directions use same travel time");
    }
    std::cout<<checks<<" ferry checks passed\n";
}
