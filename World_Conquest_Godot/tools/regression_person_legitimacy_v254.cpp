#include "native_test_support.hpp"
int main(){try{
 for(const std::string map:{"japan_1400","world_1400","north_america"}){
  auto input=rules();input["map"]=read("data/scenarios/"+map+"/map.json");
  std::string tag;
  for(const auto& item:input["map"]["provinces"].items()){
   const auto& p=item.value();const auto owner=p.value("owner",std::string{});
   if(p.value("habitable",false)&&!p.value("water",false)&&owner!="Neutral"&&!owner.empty()){tag=owner;break;}
  }
  input["country"]=tag;input["command"]="start";wc::Simulation sim;
  check(sim.request(input).at("ok"),"Maintained map starts");
  auto saved=sim.request({{"command","save"}});auto world=saved.at("state");
  auto& people=world["people"]["records"];bool valid=!people.empty();
  for(const auto& p:people)valid=valid&&p.contains("legitimacy")&&p.at("legitimacy")==100.;
  check(valid,"Every initial person has legitimacy100");
  auto id=people.begin().key();people[id]["legitimacy"]=72.5;
  wc::people::initialize(world);check(world["people"]["records"][id]["legitimacy"]==72.5,"Initialization preserves explicit legitimacy");
  auto explicit_load=input;explicit_load["command"]="load";explicit_load["save"]={{"format","world-conquest-godot-1"},{"state",world}};
  check(sim.request(explicit_load).at("ok"),"Nondefault legitimacy save loads");
  check(sim.request({{"command","save"}})["state"]["people"]["records"][id]["legitimacy"]==72.5,"Nondefault legitimacy survives save/load");
  for(auto& p:people)p.erase("legitimacy");
  auto load=input;load["command"]="load";load["save"]={{"format","world-conquest-godot-1"},{"state",world}};
  auto result=sim.request(load);if(!result.at("ok"))std::cerr<<map<<" load: "<<result.dump()<<"\n";
  check(result.at("ok"),"Old save without legitimacy remains loadable");
  auto restored=sim.request({{"command","save"}}).at("state");
  check(restored["people"]["records"][id]["legitimacy"]==100.,"Old people receive additive default");
  auto child=wc::people::create(restored,tag,"Courtier","advisor",1360,"House");
  check(restored["people"]["records"][child]["legitimacy"]==100.,"New people have legitimacy");
  restored["people"]["records"][child]["legitimacy"]=-1.;bool rejected=false;
  try{wc::people::validate(restored);}catch(const std::invalid_argument&){rejected=true;}
  check(rejected,"Negative legitimacy is rejected");
  restored["people"]["records"][child]["legitimacy"]=101.;rejected=false;
  try{wc::people::validate(restored);}catch(const std::invalid_argument&){rejected=true;}
  check(rejected,"Legitimacy above100 is rejected");
  std::cout<<map<<": legitimacy and old-save checks PASS\n";
 }
 std::cout<<"PASS "<<checks<<" focused legitimacy checks\n";
}catch(const std::exception& e){std::cerr<<"FAIL "<<e.what()<<"\n";return 1;}}
