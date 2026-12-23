#include "native_test_support.hpp"
int main()try{
 auto in=rules();in["command"]="start";wc::Simulation sim;check(sim.request(in).value("ok",false),"Start");
 const auto initial=sim.request({{"command","save"}})["state"];
 for(const auto& [id,spec]:in["country_rules"]["decisions"].items())if(spec.contains("government")){
  auto w=initial;auto& c=w["countries"]["JASH"];
  c["values_base"]=spec["requires_values"];c["ignore_values_requirements"]=false;c["completed_decisions"]=json::array();c["governance"]="military_dictatorship";c["government_type"]="monarchy";c["reforms"]=json::object();c["treasury"]=1000.;c["prestige"]=100.;c["corruption"]=0.;c["inflation"]=0.;wc::country_law_effects(w,"JASH");
  for(const auto& [axis,tier]:spec["requires_values"].items()){
   auto lower=c;lower["values"][axis]=tier.get<int>()>0?3:-3;check(!wc::meets_values(lower,spec),"Tier 3 refused");
   lower["values"][axis]=-tier.get<int>();check(!wc::meets_values(lower,spec),"Opposite refused");
  }
  auto low=w;low["countries"]["JASH"]["values"]=json::object();const auto before=low;
  check(!wc::actors::decision(low,in["content_rules"],"JASH",id).value("ok",true),"Missing Values blocked");check(low==before,"Failed command atomic");
  check(wc::actors::decision(w,in["content_rules"],"JASH",id).value("ok",false),"Exact tier 4 accepted");
  check(c["governance"]==spec["government"]&&c["treasury"]==900.&&c["prestige"]==80.,"Change and original costs");
  auto poor=initial;poor["countries"]["JASH"]=before["countries"]["JASH"];poor["countries"]["JASH"]["values"]=spec["requires_values"];poor["countries"]["JASH"]["treasury"]=0.;check(!wc::actors::decision_block(poor,"JASH",id).empty(),"Values do not bypass price");
 }
 std::cout<<"v274 native: "<<checks<<" checks passed\n";
}catch(const std::exception& e){std::cerr<<"FAIL "<<e.what()<<"\n";return 1;}
