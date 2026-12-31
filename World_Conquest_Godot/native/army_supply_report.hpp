#pragma once
#include "army_supplies.hpp"

namespace wc::army_supplies {
// Read-only on-demand projection. Source rows never enter the saved stock ledger.
inline json report(const json& world,const json& economy,const std::string& tag) {
 auto view=o(o(world,"countries"),tag.c_str()).value("army_supplies",json::object());
 json sources={{"iron",json::array()},{"saltpeter",json::array()},{"horses",json::array()}};
 json facilities={{"smithies",json::array()},{"armories",json::array()},{"gun_workshops",json::array()}};
 resource_supply::Output total;double smithies=0,armories=0,guns=0;
 for(const auto& [id,p]:o(world,"provinces").items()) {
  if(p.value("owner",std::string{})!=tag||!economy_detail::habitable(p)||!economy_detail::controlled(p))continue;
  const auto flow=resource_supply::monthly(p,economy);total.iron+=flow.iron;total.saltpeter+=flow.saltpeter;total.horses+=flow.horses;
  const auto labor=labor_used(p,economy);const auto good=p.value("resource",std::string{});
  auto row=[&](const char* resource,const char* building,double amount,double base){
   if(amount<=0)return;const double levels=resource_supply::staffed_levels(p,economy,labor,building);
   sources[resource].push_back({{"province",id},{"name",p.value("name",id)},{"amount",amount},{"base",base},
     {"building",building},{"staffed_levels",levels},{"deposit_bonus",base*.1*levels},{"building_output",.01*levels}});
  };
  row("iron","Mine",flow.iron,good=="iron"?2.:0.);
  row("saltpeter","Nitrary",flow.saltpeter,good=="saltpeter"?n(p,"saltpeter_value",1.5):0.);
  row("horses","Pasture",flow.horses,good=="livestock"?2.:0.);
  const auto& b=o(p,"buildings");const double smith=n(b,"Smithy"),armory=n(b,"Armory")+2*n(b,"Master Armory"),gun=n(b,"Gunsmith")+n(b,"Cannon Foundry");
  smithies+=smith;armories+=armory;guns+=gun;
  for(const auto& [key,amount]:std::map<std::string,double>{{"smithies",smith},{"armories",armory},{"gun_workshops",gun}})
   if(amount>0)facilities[key].push_back({{"province",id},{"name",p.value("name",id)},{"amount",amount}});
 }
 view["iron_income"]=total.iron;view["saltpeter_income"]=total.saltpeter;view["horse_income"]=total.horses;
 view["sources"]=std::move(sources);view["facility_sources"]=std::move(facilities);
 view["smithies"]=smithies;view["armories"]=armories;view["gun_workshops"]=guns;
 return view;
}
} // namespace wc::army_supplies
