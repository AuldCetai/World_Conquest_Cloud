#include "native_test_support.hpp"
#include <cmath>
bool near(double a,double b){return std::abs(a-b)<.00001;}
int main()try{
 json w={{"id","japan_1400"},{"day",1},{"date",{{"year",1400},{"month",1},{"day",1}}},{"countries",{{"JMNG",{{"treasury",1000.},{"prestige",40.},{"reform_award_year",1399},{"governed_territories",1},{"capital","P"}}},{"OTHER",{{"treasury",1000.},{"prestige",40.},{"reform_award_year",1399},{"governed_territories",1}}}}},{"provinces",{{"P",{{"owner","JMNG"},{"controller","JMNG"},{"water",false},{"impassable",false},{"habitable",true},{"region","North China"}}}}},{"mandate_state",{{"holder","JMNG"},{"value",0.}}},{"country_rules",read("data/content/country_governance.json")},{"military",{{"relations",json::object()}}}};
 check(near(wc::mandate_effects::unrest(w,"JMNG"),20),"Zero Mandate: unrest +20");
 check(near(wc::mandate_effects::hiring_multiplier(w,"JMNG"),1.5),"Zero Mandate: hiring/recruitment +50 percent");
 check(near(wc::mandate_effects::yearly_prestige(w,"JMNG"),0),"Zero Mandate: no prestige bonus");
 check(near(wc::mandate_effects::unrest(w,"OTHER"),0)&&near(wc::mandate_effects::hiring_multiplier(w,"OTHER"),1),"Non-Emperors unaffected");
 const auto& country=w["countries"]["JMNG"];auto rule=wc::military_detail::unit("infantry");
 const double low=wc::military_detail::recruitment_price(w,country,"JMNG","infantry",rule);
 json company={{"origin","OTHER"},{"kind","mercenary"},{"employer",""},{"regiments",json::array({{{"unit","infantry"},{"men",200}}})}};
 const double hire_low=wc::jp_service::quote(w,"JMNG",company)["gold"];
 w["mandate_state"]["value"]=100.;
 check(near(wc::mandate_effects::unrest(w,"JMNG"),-5),"Full Mandate: unrest -5");
 check(near(wc::mandate_effects::hiring_multiplier(w,"JMNG"),1),"Full Mandate: hiring penalty gone");
 check(near(wc::mandate_effects::yearly_prestige(w,"JMNG"),5),"Full Mandate: yearly prestige +5");
 const double high=wc::military_detail::recruitment_price(w,country,"JMNG","infantry",rule);
 check(near(low,high*1.5),"Authoritative recruitment quote includes Mandate scaling");
 const double hire_high=wc::jp_service::quote(w,"JMNG",company)["gold"];
 check(near(hire_low,hire_high*1.5),"Authoritative mercenary quote includes Mandate scaling");
 wc::country_annual_reforms(w);check(near(w["countries"]["JMNG"]["prestige"],45),"Annual settlement pays the Mandate prestige bonus");
 wc::country_annual_reforms(w);check(near(w["countries"]["JMNG"]["prestige"],45),"Annual prestige cannot pay twice");
 check(near(w["countries"]["OTHER"]["prestige"],40),"Other nations receive no Mandate prestige");
 w["mandate_state"]["value"]=50.;
 check(near(wc::mandate_effects::unrest(w,"JMNG"),7.5)&&near(wc::mandate_effects::hiring_multiplier(w,"JMNG"),1.25)&&near(wc::mandate_effects::yearly_prestige(w,"JMNG"),2.5),"Midpoint effects interpolate continuously");
 const auto saved=json::parse(w.dump());check(wc::mandate_effects::view(saved,"JMNG")==wc::mandate_effects::view(w,"JMNG"),"Derived effects survive save roundtrip without extra persisted fields");
 w["mandate_state"]["holder"]="OTHER";check(near(wc::mandate_effects::unrest(w,"JMNG"),0)&&near(wc::mandate_effects::unrest(w,"OTHER"),7.5),"Imperial title transfer immediately redirects effects");
 std::cout<<"v281 native: "<<checks<<" checks passed\n";
}catch(const std::exception& e){std::cerr<<"FAIL "<<e.what()<<"\n";return 1;}
