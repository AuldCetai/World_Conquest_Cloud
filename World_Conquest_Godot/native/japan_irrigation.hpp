#pragma once
#include <nlohmann/json.hpp>
#include <algorithm>

// One food unit equals the provisions from one ordinary Farm. Use the same
// harvest for the census, national food allowance and local supply.
namespace wc::jp_irrigation {
inline constexpr int yield=4;
inline constexpr int residents_per_food=620;

inline double history_food(const nlohmann::json& p) {
 return p.value("owner",std::string{})==p.value("history_owner",std::string{})?p.value("history_food_multiplier",1.):1.;
}
inline double food(const nlohmann::json& p) {
    auto site=p.find("jp_irrigation_limit");
    if(site==p.end() || !site->is_number() || site->get<int>()<=0)return 0.;
    const auto built=p.find("buildings");
    if(built==p.end() || !built->is_object() || built->value("River Dam",0)!=1)return 0.;
    const auto fields=std::clamp(built->value("Irrigated Rice",0),0,site->get<int>());
    const auto vacancies=p.find("jp_vacancies");
    if(!fields || vacancies==p.end() || !vacancies->is_object())return fields*yield;
    const auto missing=std::max(0,vacancies->value("rural",0));
    const auto rural=std::max(0,p.value("rural",0));
    return missing ? fields*yield*(double(rural)/(double(rural)+missing)) : fields*yield;
}

inline double agriculture_factor(double pct) {
    return 1.+std::clamp(pct,0.,80.)*.01;
}
} // namespace wc::jp_irrigation
