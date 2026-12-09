#pragma once
#include "nation.hpp"
#include "military.hpp"

namespace wc {
// Missing domestic decisions from Python NationRuntime.ai_month. Keep planning
// separate from maintenance, using the same validated commands as the player.
// Receipts survive save/load; treasury is checked again after every purchase.
inline void nation_ai_month_ready(json& world,const json& rules,const std::string& tag,int month,int day) {
    using namespace nation_detail;
    if(tag==str(world,"player_tag","")||!known(world,tag))return;
    auto& receipts=world["nation"]["receipts"];
    const auto receipt="ai_nation:"+std::to_string(month)+":"+tag;
    if(receipts.contains(receipt))return;
    receipts[receipt]=month;
    auto& country=world["countries"][tag];
    const auto& provinces=object(world,"provinces");
    std::vector<std::string> owned;
    for(const auto& item:provinces.items())if(owner(item.value())==tag&&habitable(item.value()))owned.push_back(item.key());
    if(owned.empty())return;
    std::sort(owned.begin(),owned.end(),[&](const auto& a,const auto& b){
        const auto av=num(provinces.at(a),"base_income"),bv=num(provinces.at(b),"base_income");return av==bv?a<b:av>bv;
    });
    if(num(country,"treasury")>=150.)for(const auto& id:owned) {
        const auto& p=provinces.at(id);
        if(controlled(p)&&!title(p,"cores",tag,day)&&nation_start_project(world,rules,tag,id,"core",day).value("ok",false))break;
    }
    bool claiming=false;
    for(const auto& job:object(object(world,"nation"),"projects"))if(str(job,"owner","")==tag&&str(job,"kind","")=="claim")claiming=true;
    if(num(country,"treasury")>=150.&&!claiming) {
        std::set<std::string> candidates;
        for(const auto& id:owned)for(const auto& neighbour:provinces.at(id).value("neighbors",json::array())) {
            if(!neighbour.is_string())continue;const auto target=neighbour.get<std::string>();auto p=provinces.find(target);
            if(p!=provinces.end()&&habitable(*p)&&owner(*p)!=tag&&known(world,owner(*p))&&str(*p,"resource","")!="none")candidates.insert(target);
        }
        for(const auto& id:candidates)if(nation_start_project(world,rules,tag,id,"claim",day).value("ok",false))break;
    }
    std::string leader;
    for(const auto& item:object(object(world,"nation"),"leaders").items())if(owner(item.value())==tag&&!flag(item.value(),"retired")){leader=item.key();break;}
    if(leader.empty()&&num(country,"treasury")>=250.) {
        auto hired=nation_hire_general(world,rules,tag,day);if(hired.value("ok",false))leader=str(hired,"general","");
    }
    if(leader.empty())return;
    for(const auto& assigned:object(object(world,"nation"),"assignments"))if(str(assigned)==leader)return;
    for(const auto& army:object(object(world,"military"),"armies").items())if(owner(army.value())==tag&&military_detail::live(army.value())&&
        !object(object(world,"nation"),"assignments").contains(army.key())&&nation_assign_general(world,rules,tag,army.key(),leader).value("ok",false))break;
}
} // namespace wc
