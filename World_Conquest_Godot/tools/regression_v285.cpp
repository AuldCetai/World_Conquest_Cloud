#include "native_test_support.hpp"
int main()try{
 json site={{"owner","RIGHT"},{"controller","RIGHT"},{"habitable",true},{"terrain","Plains"},{"vegetation","Grassland"},{"neighbors",json::array()},{"development",{{"Agriculture",2.},{"Commerce",2.},{"Infrastructure",2.}}}};
 json input={{"map",{{"id","japan_1400"},{"provinces",{{"P",site}}}}},{"province","P"},{"battle_rules",read("data/content/battle_rules.json")},{"world_systems_rules",read("data/content/world_systems.json")},{"seed",285},{"days",180},{"sides",json::array({{{"units",{{"infantry",14}}}},{{"units",{{"militia",2}}},{"morale",20}}})}};
 auto report=wc::battle_simulator::run(input);check(report["ok"],"Shared simulator resolves report fixture");
 check(report["status"]=="resolved"&&!report["battle_history"].empty(),"Completed history available");
 const auto result=report["battle_history"].begin().value();
 check(result["attacker_tag"]=="LEFT"&&result["defender_tag"]=="RGHT","History retains tactical founding nations for flag columns");
 check(result["attacker_breakdown"].contains("LEFT")&&result["defender_breakdown"].contains("RGHT"),"Flag nations agree with casualty sides");
 check(result["end_day"].get<int>()>=result["start_day"].get<int>(),"Calendar duration has valid inclusive endpoints");
 std::cout<<"v285: "<<checks<<" focused native checks passed\n";return 0;
}catch(const std::exception& e){std::cerr<<"FAIL after "<<checks<<": "<<e.what()<<"\n";return 1;}
