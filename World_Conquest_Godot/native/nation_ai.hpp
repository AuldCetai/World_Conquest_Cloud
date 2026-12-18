#pragma once
#include "nation.hpp"
#include "military.hpp"

namespace wc {
// Missing domestic decisions from Python NationRuntime.ai_month. Keep planning
// separate from maintenance, using the same validated commands as the player.
// Receipts survive save/load; treasury is checked again after every purchase.
inline void nation_ai_month_ready(json& world,const json& rules,const std::string& tag,int month,int day,const ProvinceIds* holdings=nullptr) {
    using namespace nation_detail;
    if(tag==systems::text(world,"player_tag","")||!known(world,tag))return;
    auto& receipts=world["nation"]["receipts"];
    const auto receipt="ai_nation:"+std::to_string(month)+":"+tag;
    if(receipts.contains(receipt))return;
    receipts[receipt]=month;
    auto& country=world["countries"][tag];
    const auto& provinces=object(world,"provinces");
    auto owned = holdings ? *holdings : owned_province_ids(provinces,tag);
    std::erase_if(owned,[&](const auto& id){return !habitable(provinces.at(id));});
    if(owned.empty())return;
    std::sort(owned.begin(),owned.end(),[&](const auto& a,const auto& b){
        const auto av=num(provinces.at(a),"base_income"),bv=num(provinces.at(b),"base_income");return av==bv?a<b:av>bv;
    });
    if(num(country,"treasury")>=150.)for(const auto& id:owned) {
        const auto& p=provinces.at(id);
        if(controlled(p)&&!title(p,"cores",tag,day)&&nation_start_project_ready(world,rules,tag,id,"core",day).value("ok",false))break;
    }
    bool claiming=false;
    for(const auto& job:object(object(world,"nation"),"projects"))if(systems::text(job,"owner","")==tag&&systems::text(job,"kind","")=="claim")claiming=true;
    if(num(country,"treasury")>=150.&&!claiming) {
        std::set<std::string> candidates;
        // Long administrative frontiers share a single bilateral opinion.
        // Nothing mutates diplomatic state during this candidate search.
        std::map<std::string,bool> potential_rivals;
        for(const auto& id:owned)for(const auto& neighbour:military_detail::array(provinces.at(id),"neighbors")) {
            if(!neighbour.is_string())continue;const auto target=neighbour.get<std::string>();auto p=provinces.find(target);
            if(p==provinces.end()||!habitable(*p)||owner(*p)==tag||!known(world,owner(*p))||systems::text(*p,"resource","")=="none")continue;
            if(systems::text(world,"id")=="japan_1400"){
                const auto& rival=owner(*p);
                auto [entry,fresh]=potential_rivals.try_emplace(rival,false);
                if(fresh){
                    const auto& rel=military_detail::relation(world,tag,rival);
                    entry->second=systems::text(rel,"status")!="alliance" && num(rel,"non_aggression_until",-1)<day &&
                        military_detail::clan_war_candidate(world,tag,rival,military_detail::opinion(world,tag,rival));
                }
                if(!entry->second)continue;
            }
            candidates.insert(target);
        }
        for(const auto& id:candidates)if(nation_start_project_ready(world,rules,tag,id,"claim",day).value("ok",false))break;
    }
    std::set<std::string> assigned;
    for(const auto& assignment:object(object(world,"nation"),"assignments").items())if(nation_army_active(world,assignment.key()))assigned.insert(str(assignment.value()));
    std::string candidate;int largest=0;
    for(const auto& a:object(object(world,"military"),"armies").items())if(owner(a.value())==tag&&!object(object(world,"nation"),"assignments").contains(a.key())&&(systems::text(a.value(),"status")=="stationed"||systems::text(a.value(),"status")=="visiting")&&military_detail::men(a.value())>largest){candidate=a.key();largest=military_detail::men(a.value());}
    if(candidate.empty())return;
    std::string leader;
    for(const auto& item:object(object(world,"nation"),"leaders").items())if(owner(item.value())==tag&&!flag(item.value(),"retired")&&num(item.value(),"available_after_day",-1)<=day&&!assigned.count(item.key())){leader=item.key();break;}
    if(leader.empty()&&num(country,"treasury")>=250.){auto hired=nation_hire_general_ready(world,rules,tag,day);if(hired.value("ok",false))leader=systems::text(hired,"general","");}
    if(!leader.empty())nation_assign_general_ready(world,tag,candidate,leader);
}
} // namespace wc
