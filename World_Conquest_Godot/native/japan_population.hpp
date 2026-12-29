#pragma once
#include "economy.hpp"
#include "military.hpp"
#include "social_status.hpp"
#include "sim_jobs.hpp"
#include <unordered_map>
#include <vector>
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
    int migration_months=1,deferred=0;
    json migrants;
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

inline Settlement inspect(const json& w,const json& p,const std::set<string>& at_war,
                          int month=0,const string& id={}) {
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
        jp_irrigation::agriculture_factor(real(tech,"agriculture_output_pct"))*jp_irrigation::history_food(p);
    s.capacity=std::max(5000,int(std::round(15800+terrain+food+infra*1200+commerce*1000+port*650+market*900)));
    if(dutch::founded(p))s.capacity+=dutch::settlers(p);
    const double density=double(s.total)/s.capacity;
    // Annual percent, converted to whole people with a saved fractional remainder.
    const double space=(1.-density)*1.48;
    const double strain=.014*unrest+.006*exhaustion+.003*(taxes-50.)+.004*(70.-stability);
    s.rate=std::clamp(space+(harvest-1.)*1.25-strain-(war?.14:0.)-(s.occupied?1.95:0.),-3.6,1.25);
    // Read the previous receipt once, including when stored as MessagePack.
    json unpacked;
    const auto saved=p.find("jp_population");
    const json* prior=saved==p.end()?&md::empty_object():&*saved;
    if(prior->is_binary()){unpacked=json::from_msgpack(prior->get_binary());prior=&unpacked;}
    const auto growth=s.rate>0&&str(p,"owner")==str(p,"history_owner")?real(p,"history_growth_multiplier",1.):1.;
    const auto exact=s.total*s.rate*growth/1200.+real(*prior,"carry");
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
    // Natural growth, fractional people and jobs stay current each month.
    // Only the quiet AI's domestic departure search is batched. Store elapsed
    // months, not migrants. Never apply old pressure as extra war refugees.
    if(month>1 && !id.empty() && s.owner!=str(w,"player_tag") && !war && !s.occupied &&
       unrest<35. && !object(object(w,"military"),"sieges").contains(id) &&
       !object(object(w,"nation"),"rebellions").contains(id)){
        const int wait=number(*prior,"month")==month-1 && str(*prior,"migration_owner")==s.owner ?
            std::clamp(number(*prior,"migration_wait"),0,2):0;
        if(wait<2 && (month+ai_review_day(id))%3!=0){
            s.deferred=1+wait;
            s.migration_months=0;
        }else s.migration_months=1+wait;
    }
    return s;
}

inline void advance(json& world,const json& config,int month){
    if(str(world,"id")!="japan_1400" || month<=1 || number(world,"jp_population_month")>=month)return;
    std::set<string> war;
    for(const auto& entry:object(object(world,"military"),"wars"))if(entry.value("active",false)){
        war.insert(str(entry,"a"));war.insert(str(entry,"b"));
    }
    auto& ps=world.at("provinces");
    // Keep source order for competition for housing, religion and event queues.
    // Both the province keys and the outer object stay fixed throughout.
    struct Row {
        const string& id;
        json& p;
        Settlement state;
        Row* target=nullptr;
        int immigrants=0;
    };
    std::vector<Row> census;
    census.reserve(ps.size());
    std::unordered_map<std::string_view,size_t> indices;
    indices.reserve(ps.size());
    const auto& countries=world.at("countries");
    for(auto& [id,p]:ps.items()){
        const auto owner=str(p,"owner");
        if(!p.value("habitable",false)||p.value("water",false)||md::neutral(owner)||
           !countries.contains(owner)||number(p,"urban")+number(p,"rural")<=0)continue;
        indices.emplace(id,census.size());
        census.push_back({id,p,{}});
    }
    sim_jobs::parallel_for(census.size(),48,[&](size_t begin,size_t end){
        for(size_t i=begin;i<end;++i){
            auto& row=census[i];
            row.state=inspect(world,row.p,war,month,row.id);
        }
    });
    const auto& lookup=indices;
    sim_jobs::parallel_for(census.size(),64,[&](size_t begin,size_t end){
        for(size_t i=begin;i<end;++i){
            auto& row=census[i];
            const auto& from=row.state;
            if(!from.migration_months)continue;
            double best=from.appeal+2.5;
            for(const auto& edge:md::array(row.p,"neighbors")){
                if(!edge.is_string())continue;
                auto it=lookup.find(edge.get_ref<const string&>());
                if(it==lookup.end())continue;
                const auto& to=census[it->second].state;
                if(to.owner!=from.owner || to.occupied || to.total>=to.capacity || to.appeal<=best)continue;
                row.target=&census[it->second];best=to.appeal;
            }
        }
    });
    for(auto& row:census){
        if(!row.target)continue;
        auto& from=row.state;
        auto& to=row.target->state;
        const double pull=std::min(from.access,to.access)*(to.appeal-from.appeal-2.5);
        const double fraction=from.occupied?std::min(.004,.001+pull*.00006):std::min(.0006,pull*.000023);
        const auto count=std::min({int(std::llround(from.total*fraction*from.migration_months)),from.total-100,
            to.capacity-to.total-to.incoming,int(std::ceil(to.total*(from.occupied?.009:.002)*from.migration_months))-to.incoming});
        if(count<=0)continue;
        from.outgoing=count;
        from.destination=str(row.target->p,"name",row.target->id);
        from.town_out=int(std::llround(double(count)*from.urban/from.total));
        to.town_in+=from.town_out;
        to.incoming+=count;
        accumulate(to.migrants,row.p,count);
    }
    // Only the few island contracts can touch national treasuries or the
    // event queue. Resolve in order, then apply arrivals after domestic moves.
    for(auto& row:census){
        auto& p=row.p;
        if(number(object(p,"buildings"),"Artificial Island")<=0 ||
           !dutch::arrive(world,row.id,p,number(world,"day"),row.state.occupied))continue;
        row.immigrants=dutch::settlers(p);
        if(row.state.owner==str(world,"player_tag")){
            world["events"]["pending"].push_back({{"type","notice"},{"island_art",true},{"settled",true},
                {"heading","Dutch settlement"},{"place",str(p,"name",row.id)},{"title","The sign worked!"},
                {"description","The first families have moved in. They took down the sign to build a dock and put up an entire town behind it.\n\n"+
                    std::to_string(row.immigrants)+" Dutch residents, including "+std::to_string(dutch::merchants(p))+" merchants, have joined the town.\n\n"
                    "You can now recruit Dutch Musketeers here while you control the province."}});
        }
    }
    sim_jobs::parallel_for(census.size(),32,[&](size_t begin,size_t end){
      for(size_t i=begin;i<end;++i){
        const auto& row=census[i];
        auto& p=row.p;
        const auto& s=row.state;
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
        const int immigrants=row.immigrants;
        if(immigrants){
            mix(p,{{"cultures",{{"Dutch",100.*immigrants}}}},total);
            p["urban"]=urban+shift+immigrants;
        }
        refresh_social_status(p);
        japan_record_vacancies(p,config,row.id,world);
        p["jp_population"]={{"month",month},{"natural",s.natural},{"carry",s.carry},{"incoming",s.incoming+immigrants},
            {"outgoing",s.outgoing},{"urbanized",shift},{"capacity",s.capacity+immigrants},{"annual_rate",s.rate},
            {"destination",s.destination},{"pressures",s.pressures},{"event_delta",0}};
        if(immigrants)p["jp_population"]["dutch_arrivals"]=immigrants;
        if(s.deferred){
            p["jp_population"]["migration_wait"]=s.deferred;
            p["jp_population"]["migration_owner"]=s.owner;
        }
        if(province_ram::packed(p))province_ram::pack_report(p["jp_population"]);
      }
    });
    world["jp_population_month"]=month;
}
} // namespace wc::jp_population
