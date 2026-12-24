#pragma once
#include <nlohmann/json.hpp>
#include <algorithm>
#include <string>
namespace wc::mandate_effects {
inline double fraction(const nlohmann::json& w,const std::string& tag){
    auto m=w.find("mandate_state");
    if(m==w.end()||!m->is_object()||m->value("holder",std::string{})!=tag)return -1.;
    return std::clamp(m->value("value",0.),0.,100.)*.01;
}
inline double unrest(const nlohmann::json& w,const std::string& tag){const auto t=fraction(w,tag);return t<0?0:20.-25.*t;}
inline double hiring_multiplier(const nlohmann::json& w,const std::string& tag){const auto t=fraction(w,tag);return t<0?1.:1.+.5*(1.-t);}
inline double yearly_prestige(const nlohmann::json& w,const std::string& tag){const auto t=fraction(w,tag);return t<0?0:5.*t;}
inline nlohmann::json view(const nlohmann::json& w,const std::string& tag){return {{"unrest",unrest(w,tag)},{"mercenary_cost_pct",(hiring_multiplier(w,tag)-1)*100.},{"recruitment_cost_pct",(hiring_multiplier(w,tag)-1)*100.},{"yearly_prestige",yearly_prestige(w,tag)}};}
}
