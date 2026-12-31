#pragma once
#include <nlohmann/json.hpp>
#include <algorithm>
#include <string>
#include "ming_commissions.hpp"
namespace wc::mandate_effects {
inline std::string holder(const nlohmann::json& w){auto m=w.find("mandate_state");return m!=w.end()&&m->is_object()?m->value("holder",std::string{}):std::string{};}
inline bool access(const nlohmann::json& w,const std::string& tag){
    const auto throne=holder(w);if(throne.empty()||!w.contains("countries")||!w.at("countries").contains(tag))return false;
    if(tag==throne||w.at("countries").at(tag).value("region_pack",std::string{})=="ming")return true;
    if(w.contains("nation")&&w.at("nation").contains("subjects")){const auto& ss=w.at("nation").at("subjects");if(ss.contains(tag)&&ss.at(tag).value("kind",std::string{})=="tributary"&&ss.at(tag).value("overlord",std::string{})==throne)return true;}
    if(w.contains("military")&&w.at("military").contains("wars"))for(const auto& war:w.at("military").at("wars"))if(war.value("active",false)&&war.value("casus_belli",std::string{})=="take_mandate"&&war.value("attacker",std::string{})==tag)return true;
    return false;
}
inline bool challenge(const nlohmann::json& w,const std::string& tag,const std::string& target){return tag!=target&&target==holder(w)&&access(w,tag);}
inline double fraction(const nlohmann::json& w,const std::string& tag){
    auto m=w.find("mandate_state");
    if(m==w.end()||!m->is_object()||m->value("holder",std::string{})!=tag)return -1.;
    return std::clamp(m->value("value",0.),0.,100.)*.01;
}
inline double unrest(const nlohmann::json& w,const std::string& tag){const auto t=fraction(w,tag);return t<0?(commissions::internal(w,tag)?commissions::district(w,tag).unrest():0.):20.-25.*t;}
inline double hiring_multiplier(const nlohmann::json& w,const std::string& tag){const auto t=fraction(w,tag);return t<0?(commissions::internal(w,tag)?1.+.01*commissions::district(w,tag).hiring():1.):1.+.5*(1.-t);}
inline double yearly_prestige(const nlohmann::json& w,const std::string& tag){const auto t=fraction(w,tag);return t<0?0:5.*t;}
inline nlohmann::json view(const nlohmann::json& w,const std::string& tag){return {{"unrest",unrest(w,tag)},{"mercenary_cost_pct",(hiring_multiplier(w,tag)-1)*100.},{"recruitment_cost_pct",(hiring_multiplier(w,tag)-1)*100.},{"yearly_prestige",yearly_prestige(w,tag)}};}
}
