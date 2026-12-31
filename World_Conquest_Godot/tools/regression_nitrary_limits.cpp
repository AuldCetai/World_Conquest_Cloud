#include "../native/economy.hpp"
#include <fstream>
#include <iostream>
int main() try {
 using wc::json;
 auto read=[](const char* path){std::ifstream f(path);return json::parse(f);};
 auto rules=read("data/content/trade_type_1.json");wc::economy_japan_buildings(rules);
 auto terms=read("data/content/construction.json");
 json p={{"owner","TEST"},{"controller","TEST"},{"habitable",true},{"terrain","Plains"},{"urban",10000},{"rural",20000},{"buildings",{{"Nitrary",1}}}};
 int checks=0;
 auto check=[&](bool ok,const char* name){if(!ok)throw std::runtime_error(name);++checks;};
 check(std::abs(wc::province_economy(p,rules)["operating"].get<double>()-.5)<1.e-8,"One Nitrary costs 0.50 monthly");
 p["buildings"]["Nitrary"]=3;
 check(std::abs(wc::province_economy(p,rules)["operating"].get<double>()-1.5)<1.e-8,"Three Nitraries cost 1.50 monthly");
 json world={{"id","japan_1400"},{"provinces",{{"P",p}}},{"countries",{{"TEST",{{"treasury",10000},{"technologies",json::array({"JP_IND_02"})}}}}}};
 auto fourth=wc::construction_check(world,rules,"P","Nitrary","TEST",terms);
 check(!fourth.value("ok",false)&&fourth.value("message",std::string{}).find("maximum level")!=std::string::npos,"Fourth level rejected at cap");
 auto preview=wc::construction_previews(world,rules,p,"P","TEST",terms)["Nitrary"];
 check(!preview["can_build"].get<bool>()&&preview["max_level"]==3,"Sidebar preview shows level-three cap");
 world["provinces"]["P"]["buildings"]["Nitrary"]=2;
 check(wc::construction_check(world,rules,"P","Nitrary","TEST",terms).value("ok",false),"Third level remains constructible");
 std::cout<<checks<<" focused Nitrary checks passed\n";return 0;
} catch(const std::exception& e){std::cerr<<e.what()<<"\n";return 1;}
