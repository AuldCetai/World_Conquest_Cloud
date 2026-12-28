#pragma once
#include "military.hpp"
#include "intelligence.hpp"
namespace wc {
inline json siege_report(const json& w,const std::string& viewer,const std::string& id){
    using namespace military_detail;
    const auto& siege=object(object(object(w,"military"),"sieges"),id);
    const auto& p=object(object(w,"provinces"),id);
    if(siege.empty()||p.empty())return result(false,"No active siege here.");
    const auto attacker=str(siege,"owner"),defender=controller(p);
    const auto& sight=intelligence_detail::state(w,viewer);
    const auto& visible=array(sight,"visible");
    if(attacker!=viewer&&defender!=viewer&&!intelligence_detail::developer_reveal(w,viewer)&&
       std::find(visible.begin(),visible.end(),id)==visible.end())return result(false,"This siege is hidden by fog of war.");
    json report=siege;report["province"]=id;report["defender"]=defender;report["own_armies"]=json::array();
    const bool reveal=object(w,"developer").value("reveal_information",false);
    if(attacker!=viewer&&!reveal){report["men"]=nullptr;report.erase("artillery");report.erase("leadership");}
    report["garrison"]=defender==viewer||reveal?json(men(object(object(object(w,"military"),"garrisons"),id))):json(nullptr);
    for(const auto& key:array(siege,"army_ids"))if(str(object(object(object(w,"military"),"armies"),key.get<std::string>()),"owner")==viewer)report["own_armies"].push_back(key);
    report.erase("army_ids");return {{"ok",true},{"siege",report}};
}
}
