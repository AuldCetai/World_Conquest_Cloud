#pragma once
#include "economy.hpp"
#include "military.hpp"
#include "social_status.hpp"
#include <map>
#include <set>
#include <cmath>

// Monthly Japanese settlements. All departures are chosen from the same
// census, so a household cannot traverse multiple provinces in one month.
namespace wc::jp_population {
namespace md=military_detail;
using md::str;
using md::number;
using md::real;
using md::object;
using std::string;

struct Settlement {
    string owner,destination,pressures;
    int total=0,urban=0,capacity=0,natural=0,incoming=0,outgoing=0,town_in=0,town_out=0;
    double rate=0,carry=0,appeal=0,access=1,town_share=0;
    bool occupied=false;
    json migrants=json::object();
};

// Incoming shares are measured in persons times percentage. Keep the receiver's
// original population separate until every incoming group has been counted.
inline void accumulate(json& arrivals,const json& from,int count) {
    for(const auto* group:{"cultures","religions"}){
        for(const auto& [key,share]:object(object(from,"demographics"),group).items()){
            if(!share.is_number() || share.get<double>()<=0.)continue;
            auto& target=arrivals[group];
            target[key]=real(target,key)+count*share.get<double>();
        }
    }
}

inline void mix(json& to,const json& arrivals,int residents) {
    for(const auto& [group,masses]:arrivals.items()){
        auto& current=to["demographics"][group];
        if(!current.is_object())current=json::object();
        for(auto& share:current)share=share.get<double>()*residents;
        for(const auto& [key,mass]:masses.items())current[key]=real(current,key)+mass.get<double>();
        normalize_population_shares(current);
    }
}

inline void event_change(json& p,int month,int delta){
    auto& report=p["jp_population"];
    province_ram::decode(report);
    if(number(report,"month")!=month)report={{"month",month}};
    report["event_delta"]=number(report,"event_delta")+delta;
    if(province_ram::packed(p))province_ram::pack_report(report);
}

inline Settlement inspect(const json& w,const json& p,const std::set<string>& at_war) {
    Settlement s;
    s.owner=str(p,"owner");
    s.urban=number(p,"urban");
    s.total=s.urban+number(p,"rural");
    const auto& c=object(object(w,"countries"),s.owner);
    const auto& dev=object(p,"development");
    const auto& b=object(p,"buildings");
    const auto& tech=economy_detail::tech_effects(w,s.owner);
    const int agriculture=number(dev,"Agriculture"),commerce=number(dev,"Commerce"),infra=number(dev,"Infrastructure");
    const int farms=number(b,"Farm"),fisheries=number(b,"Fishery");
    const int market=std::min(5,number(b,"Market")),port=std::min(10,number(b,"Harbor"));
    const double harvest=std::clamp(province_ram::weather(p,"production"),.5,1.3);
    const double taxes=real(object(c,"budget"),"taxation",50.);
    const double stability=real(c,"stability",70.);
    const double unrest=real(p,"unrest");
    const double exhaustion=real(c,"war_exhaustion");
    const bool war=at_war.count(s.owner);
    s.occupied=md::controller(p)!=s.owner;
    s.access=japan_roads::delivery(p);
    const int terrain=str(p,"terrain")=="Plains" ? 3500 : str(p,"terrain")=="Mountains" ? -2200 : 0;
    const double rice=s.occupied ? 0. : jp_irrigation::food(p);
    const double food=((std::min(40,farms)+rice)*jp_irrigation::residents_per_food+std::min(8,fisheries)*1150+agriculture*2350)*
        jp_irrigation::agriculture_factor(real(tech,"agriculture_output_pct"));
    s.capacity=std::max(5000,int(std::round(15800+terrain+food+infra*1200+commerce*1000+port*650+market*900)));
    if(dutch::founded(p))s.capacity+=dutch::settlers(p);
    const double density=double(s.total)/s.capacity;
    // Annual percent, converted to whole people with a saved fractional remainder.
    const double space=(1.-density)*1.48;
    const double strain=.014*unrest+.006*exhaustion+.003*(taxes-50.)+.004*(70.-stability);
    s.rate=std::clamp(space+(harvest-1.)*1.25-strain-(war?.14:0.)-(s.occupied?1.95:0.),-3.6,1.25);
    const auto exact=s.total*s.rate/1200.+province_ram::population_carry(p);
    s.natural=std::max(std::min(100,s.total)-s.total,int(std::trunc(exact)));
    s.carry=exact-std::trunc(exact);
    s.total+=s.natural;
    s.urban+=int(std::llround(double(s.natural)*s.urban/std::max(1,s.total-s.natural)));
    s.town_share=std::clamp(.092+.014*commerce+.004*infra+.009*market+.007*port,.07,.45);
    s.appeal=24.*(1.-density)+1.4*commerce+.7*infra+1.25*market+port+3.*(s.access-1.)+
        6.*(harvest-1.)-.18*unrest+(s.occupied?-35.:0.);
    auto reason=[&](const char* text){if(!s.pressures.empty())s.pressures+=", ";s.pressures+=text;};
    if(s.occupied)reason("occupation");
    if(war)reason("war");
    if(unrest>15.)reason("unrest");
    if(stability<50.)reason("instability");
    if(exhaustion>20.)reason("war exhaustion");
    if(taxes>65.)reason("heavy taxation");
    if(harvest<.95)reason("poor harvest");
    reason(density>1.?"overcrowding":density>.9?"limited space":"room to grow");
    if(rice>0.)reason("irrigated rice");
    if(market||port)reason("trade jobs");
    if(s.access>1.)reason("improved roads");
    return s;
}

inline void advance(json& world,const json& config,int month){
    if(str(world,"id")!="japan_1400" || month<=1 || number(world,"jp_population_month")>=month)return;
    std::set<string> war;
    for(const auto& entry:object(object(world,"military"),"wars"))if(entry.value("active",false)){
        war.insert(str(entry,"a"));war.insert(str(entry,"b"));
    }
    auto& ps=world.at("provinces");
    std::map<string,Settlement> census;
    for(const auto& [id,p]:ps.items()){
        const auto owner=str(p,"owner");
        if(!p.value("habitable",false)||p.value("water",false)||md::neutral(owner)||
           !world.at("countries").contains(owner)||number(p,"urban")+number(p,"rural")<=0)continue;
        census.emplace(id,inspect(world,p,war));
    }
    for(auto& [id,from]:census){
        const auto& province=ps.at(id);
        double best=from.appeal+2.5;
        auto found=census.end();
        for(const auto& edge:md::array(province,"neighbors")){
            if(!edge.is_string())continue;
            auto it=census.find(edge.get_ref<const string&>());
            if(it==census.end() || it->second.owner!=from.owner)continue;
            const auto& to=it->second;
            if(to.occupied || to.total>=to.capacity || to.appeal<=best)continue;
            found=it;best=to.appeal;
        }
        if(found==census.end())continue;
        auto& to=found->second;
        const double pull=std::min(from.access,to.access)*(best-from.appeal-2.5);
        const double fraction=from.occupied?std::min(.004,.001+pull*.00006):std::min(.0006,pull*.000023);
        const auto count=std::min({int(std::llround(from.total*fraction)),from.total-100,
            to.capacity-to.total-to.incoming,int(std::ceil(to.total*(from.occupied?.009:.002)))-to.incoming});
        if(count<=0)continue;
        from.outgoing=count;
        from.destination=str(ps.at(found->first),"name",found->first);
        from.town_out=int(std::llround(double(count)*from.urban/from.total));
        to.town_in+=from.town_out;
        to.incoming+=count;
        accumulate(to.migrants,province,count);
    }
    for(const auto& [id,s]:census){
        auto& p=ps.at(id);
        const int residents=s.total-s.outgoing;
        const int total=residents+s.incoming;
        const int urban=s.urban+s.town_in-s.town_out;
        const int target=int(std::llround(total*s.town_share));
        const int step=std::max(1,total/4200);
        const int shift=s.occupied?0:std::clamp(target-urban,-step,step);
        p["urban"]=urban+shift;
        p["rural"]=total-urban-shift;
        mix(p,s.migrants,residents);
        // New arrivals from overseas enter after domestic moves, so they
        // cannot immediately emigrate or consume a neighboring town's quota.
        const bool landing=number(object(p,"buildings"),"Artificial Island")>0 &&
            dutch::arrive(world,id,p,number(world,"day"),s.occupied);
        const int immigrants=landing?dutch::settlers(p):0;
        if(landing){
            mix(p,{{"cultures",{{"Dutch",100.*immigrants}}}},total);
            p["urban"]=urban+shift+immigrants;
            if(s.owner==str(world,"player_tag")){
                world["events"]["pending"].push_back({{"type","notice"},{"island_art",true},{"settled",true},
                    {"heading","Dutch settlement"},{"place",str(p,"name",id)},{"title","The sign worked!"},
                    {"description","The first families have moved in. They took down the sign to build a dock and put up an entire town behind it.\n\n"+
                        std::to_string(immigrants)+" Dutch residents, including "+std::to_string(dutch::merchants(p))+" merchants, have joined the town.\n\n"
                        "You can now recruit Dutch Musketeers here while you control the province."}});
            }
        }
        refresh_social_status(p);
        japan_record_vacancies(world,config,id);
        p["jp_population"]={{"month",month},{"natural",s.natural},{"carry",s.carry},{"incoming",s.incoming+immigrants},
            {"outgoing",s.outgoing},{"urbanized",shift},{"capacity",s.capacity+immigrants},{"annual_rate",s.rate},
            {"destination",s.destination},{"pressures",s.pressures},{"event_delta",0}};
        if(landing)p["jp_population"]["dutch_arrivals"]=immigrants;
        if(province_ram::packed(p))province_ram::pack_report(p["jp_population"]);
    }
    world["jp_population_month"]=month;
}
} // namespace wc::jp_population
