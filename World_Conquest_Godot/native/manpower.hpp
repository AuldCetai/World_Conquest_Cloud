#pragma once

#include <nlohmann/json.hpp>
#include <algorithm>
#include <cmath>
#include <string>

namespace wc::manpower {

// Total residents, weighted by current Authority. Integer men leave the reserve
// individually; fractional daily recovery survives saves without stockpiling.
inline double conscription_rate(const nlohmann::json& c){
 return std::clamp(c.value("conscription_fraction",.015)*std::max(0.,c.value("law_manpower_multiplier",1.)),0.,.5);
}
inline int population_capacity_at_rate(const nlohmann::json& p,double rate){
 const double population=std::max(0.,p.value("urban",0.)+p.value("rural",0.));
 return static_cast<int>(std::floor(population*rate*std::clamp(p.value("authority",100.)/100.,0.,1.)));
}
inline int population_capacity(const nlohmann::json& p,const nlohmann::json& c){
 return population_capacity_at_rate(p,conscription_rate(c));
}
inline bool peasant(const nlohmann::json& r){const auto unit=r.value("unit",std::string{});return r.value("peasant",unit=="infantry"||unit=="militia");}
inline int regiment_capacity(const nlohmann::json& r){return std::clamp(r.value("levy_capacity",200),1,200);}
inline int recover(nlohmann::json& c,int capacity){
 const int pending=std::max(0,c.value("mobilization_pending",0));
 const double rate=pending>0?std::max(0.,c.value("mobilization_daily",pending/180.)):0.;
 const double credit=std::clamp(c.value("manpower_recovery_credit",0.),0.,.999999999)+rate;
 const int old=std::clamp(c.value("manpower",0),0,capacity),gain=std::min({capacity-old,pending,static_cast<int>(std::floor(credit+1e-9))});
 c["manpower"]=old+gain;if(pending>0)c["mobilization_pending"]=std::max(0,pending-gain);c["manpower_recovery_credit"]=old+gain>=capacity?0.:std::max(0.,credit-std::floor(credit+1e-9));c["manpower_daily_rate"]=rate;return gain;
}
inline int spent_today(const nlohmann::json& country, int day) {
    const auto usage = country.find("manpower_usage");
    if (usage == country.end() || !usage->is_object() || usage->value("day", -1) != day) return 0;
    return usage->value("spent", 0);
}

inline void record_spending(nlohmann::json& country, int day, int amount) {
    if (amount <= 0) return;
    const int total = spent_today(country, day) + amount;
    country["manpower_usage"] = {{"day", day}, {"spent", total}};
}

} // namespace wc::manpower
