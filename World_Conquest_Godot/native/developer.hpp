#pragma once
#include "military.hpp"
#include "economy.hpp"

namespace wc {
// Testing commands remain separate from normal AI decisions and war validation.
inline json developer_neighbour_wars(json& world) {
    using namespace military_detail;
    std::set<std::pair<std::string,std::string>> pairs;
    const auto& provinces=object(world,"provinces");
    for(const auto& item:provinces.items()) {
        if(economy_detail::flag(item.value(),"water")||!economy_detail::flag(item.value(),"habitable",true))continue;
        auto a=economy_detail::owner(item.value());if(neutral(a))continue;
        for(const auto& next:item.value().value("neighbors",json::array())) {
            if(!next.is_string()||!provinces.contains(next.get<std::string>()))continue;
            const auto& p=provinces.at(next.get<std::string>());auto b=economy_detail::owner(p);
            if(economy_detail::flag(p,"water")||!economy_detail::flag(p,"habitable",true)||neutral(b)||a==b)continue;
            pairs.emplace(std::min(a,b),std::max(a,b));
        }
    }
    int declared=0,blocked=0;
    for(const auto& [a,b]:pairs) {
        if(war(world,a,b))continue;
        auto plan=military_war_preview(world,a,b,"no_cb");
        if(!plan.value("valid",false)){++blocked;continue;}
        if(military_declare_war(world,a,b,"no_cb",plan.at("goal"),json::array()).value("ok",false))++declared;
        else ++blocked;
    }
    return {{"ok",true},{"declared",declared},{"blocked",blocked},
        {"message","Neighbour wars: "+std::to_string(declared)+" declared, "+std::to_string(blocked)+" blocked by treaties/subject rules."}};
}
}
