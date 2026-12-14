// Compile against either checkout's native/ include directory with identical flags.
#include <simulation.hpp>
#include <fstream>
#include <iostream>
#include <algorithm>
#include <numeric>
using wc::json;
json read(const std::string& p){std::ifstream f(p);return json::parse(f);}
int main(){try{
 for(const std::string map:{"world_1400","north_america"}){
  json in={{"command","start"},{"country",map=="world_1400"?"AUST":"AZTE"},{"seed",251},
   {"map",read("data/scenarios/"+map+"/map.json")},
   {"japan_technologies_json",read("data/content/japan_technologies.json").dump()},
   {"regional_technologies",read("data/content/regional_technologies.json")},{"regional_coasts",read("data/content/regional_coasts.json")}};
  for(const auto& [key,file]:std::vector<std::pair<std::string,std::string>>{{"battle_rules","battle_rules"},{"country_rules","country_governance"},
    {"world_systems_rules","world_systems"},{"economy_rules","trade_type_1"},{"construction_rules","construction"},
    {"content_rules","wc_content"},{"nation_rules","nation_systems"},{"goods_rules","trade_goods"}})in[key]=read("data/content/"+file+".json");
  in["event_rules"]={{"secret_objectives",json::array()},{"global_events",json::array()},{"player_events",json::array()}};
  in["war_rules_json"]=read("data/content/casus_belli.json").dump();
  wc::Simulation sim;auto view=sim.request(in);std::vector<double> times;
  int attempts=0;
  while(view.at("day").get<int>()<35&&attempts++<100){
   while(!view.at("events").empty())view=sim.request({{"command","event"},{"option",0}});
   const auto before=std::chrono::steady_clock::now();
   view=sim.request({{"command","advance"},{"days",1},{"compact_snapshot",true}});
   times.push_back(std::chrono::duration<double,std::milli>(std::chrono::steady_clock::now()-before).count());
  }
  std::sort(times.begin(),times.end());
  std::cout<<json{{"map",map},{"samples",times.size()},{"total_ms",std::accumulate(times.begin(),times.end(),0.)},
   {"median_ms",times.at(times.size()/2)},{"p95_ms",times.at(size_t((times.size()-1)*.95))},{"max_ms",times.back()}}.dump()<<std::endl;
 }
}catch(const std::exception& e){std::cerr<<e.what()<<std::endl;return 1;}}
