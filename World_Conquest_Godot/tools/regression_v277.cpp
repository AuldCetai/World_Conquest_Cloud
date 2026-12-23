#include "native_test_support.hpp"
namespace s=wc::systems;
int main()try{
 auto in=rules();in["command"]="start";wc::Simulation sim;check(sim.request(in).value("ok",false),"Start");auto w=sim.request({{"command","save"}})["state"];
 const std::string tag="JASH",id=s::text(w["countries"][tag],"capital");auto p=w["provinces"][id];p["urban"]=500;p["rural"]=26991;p["authority"]=100.;p["controller"]=tag;p["owner"]=tag;p["buildings"]={{"Farm",27}};p["jp_vacancies"]={{"rural",9}};p["jp_population"]={{"month",100},{"natural",100}};
 w["provinces"]={{id,p}};w["building_projects"]=json::object();auto& c=w["countries"][tag];c["manpower"]=0;c["conscription_fraction"]=.015;c["growth_manpower_credit"]=0.;
 auto config=in["economy_rules"];config["buildings"]["Farm"]["workers"]=1000;config["buildings"]["Farm"]["workforce"]="rural";
 auto original=w;wc::expansion::growth_reserves(w,100,config);const auto& after=w["provinces"][id];
 check(after["rural"]==26990&&c["manpower"]==1,"One rural resident diverted into manpower");
 check(after["jp_vacancies"]["rural"]==10,"Census gap nine updated to ten after diversion");
 check(wc::valid_labor(after,wc::labor_used(after,config),"rural",true),"Current economic labor validation accepts legitimate shortage");
 check(after["buildings"]==p["buildings"],"Buildings are preserved");check(after["rural"].get<int>()+c["manpower"].get<int>()==26991,"Population and reserve conserved");
 const auto once=w;wc::expansion::growth_reserves(w,100,config);check(w==once,"Monthly reserve receipt remains idempotent");
 auto reserved=original;reserved["building_projects"][id]["Farm"]={{"owner",tag},{"start_day",1},{"last_day",1},{"progress",0},{"days",60}};wc::expansion::growth_reserves(reserved,100,config);check(reserved["provinces"][id]["jp_vacancies"]["rural"]==1010,"Reserved construction labor stays accounted");
 check(!wc::economy_workforce_message(reserved,config,id,"Farm").empty(),"Shortage never grants permission to build more");
 auto healthy=original;healthy["provinces"][id]["rural"]=30000;healthy["provinces"][id].erase("jp_vacancies");wc::expansion::growth_reserves(healthy,100,config);check(!healthy["provinces"][id].contains("jp_vacancies"),"Spare labor creates no false vacancy");
 auto malformed=after;malformed.erase("jp_vacancies");check(!wc::valid_labor(malformed,wc::labor_used(malformed,config),"rural",true),"Unexplained workforce shortages still fail strict validation");
 std::cout<<"v277 native: "<<checks<<" checks passed\n";
}catch(const std::exception& e){std::cerr<<"FAIL "<<e.what()<<"\n";return 1;}
