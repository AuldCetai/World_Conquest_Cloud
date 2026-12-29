#pragma once
#include <nlohmann/json.hpp>
#include <stdexcept>
namespace wc::campaign_options {
using json=nlohmann::json;
// Additive save field. Legacy campaigns retain their old random event pool and
// all previously implemented (historical/plausible) formation decisions.
inline json normalize(const json& source) {
 if(!source.is_object())throw std::invalid_argument("Invalid campaign options.");
 const auto events=source.value("world_events",std::string{"random"});
 const auto forms=source.value("formables",std::string{"plausible"});
 if(events!="historical"&&events!="random")throw std::invalid_argument("Unknown World Events option.");
 if(forms!="historical"&&forms!="plausible"&&forms!="all")throw std::invalid_argument("Unknown Formables option.");
 return {{"world_events",events},{"formables",forms}};
}
inline std::string choice(const json& world,const char* key,const char* fallback) {
 const auto found=world.find("campaign_options");
 return found!=world.end()&&found->is_object()?found->value(key,std::string{fallback}):fallback;
}
inline int rank(const std::string& category) {
 return category=="historical"?0:category=="plausible"?1:category=="fantasy"||category=="all"?2:99;
}
inline bool allows(const json& world,const json& decision) {
 if(!decision.contains("formed_tag"))return true;
 return rank(decision.value("formation_category",std::string{"plausible"}))<=rank(choice(world,"formables","plausible"));
}
} // namespace wc::campaign_options
