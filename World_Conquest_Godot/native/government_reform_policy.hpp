#pragma once
#include "world_systems.hpp"
namespace wc {
// Infer the lock from authored rules, including campaigns saved before this flag.
inline std::string country_locked_reform(const json& w,const std::string& tag,const std::string& tier=""){
 const auto& c=systems::obj(systems::obj(w,"countries"),tag);
 const auto& catalog=systems::obj(systems::obj(systems::obj(w,"country_rules"),"government_reforms"),systems::text(c,"government_type"));
 for(const auto& chosen:systems::obj(c,"reforms").items()){
  if(!tier.empty()&&chosen.key()!=tier)continue;
  const auto& spec=systems::obj(systems::obj(catalog,chosen.key()),chosen.value().get<std::string>());
  if(spec.value("unchangeable",false))return systems::text(spec,"name",chosen.value().get<std::string>())+" is unchangeable.";
 }
 return "";
}
}
