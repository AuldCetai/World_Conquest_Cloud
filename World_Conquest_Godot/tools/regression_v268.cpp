#include "native_test_support.hpp"
namespace s=wc::systems;
int main()try{
 auto in=rules();in["command"]="start";in["map"]=read("data/scenarios/japan_1400/campaign_frontier.json");
 in["coastal_ports"]=read("data/scenarios/japan_1400/coastal_ports.json")["coastal_provinces"];
 wc::Simulation sim;auto response=sim.request(in);if(!response.value("ok",false))throw std::runtime_error(response.dump());
 auto save=sim.request({{"command","save"}});auto w=save["state"];check(w["expansion_model_version"]==1,"New model explicitly recorded");
 const std::string tag="JASH",other="JKAM";const auto home=s::text(w["countries"][tag],"capital");
 const auto ruler=s::text(w["countries"][tag]["household_people"],"ruler");
 check(w["countries"]["XITL"]["government_type"]=="tribal"&&w["countries"]["JJOS"]["government_type"]=="monarchy","Historical families applied");
 check(w["countries"][tag]["enacted_laws"]["conscription"]=="voluntary"&&std::abs(s::num(w["countries"][tag],"conscription_fraction")-.015)<1e-8,"Lowest law starts at 1.5 percent");
 check(w["countries"][tag]["manpower"]==w["countries"][tag]["manpower_capacity"],"Opening free reserve full");
 int advisors=0;std::set<std::string> specialties;
 for(const auto& id:w["countries"][tag]["court_people"]){const auto& p=w["people"]["records"][id.get<std::string>()];if(wc::actors::has(p["roles"],"advisor")){++advisors;specialties.insert(s::text(p,"advisor_trait"));}}
 check(advisors==3&&w["countries"][tag]["employed_advisors"].empty()&&!specialties.count(""),"Three randomized unemployed advisors");
 int coasts=0;bool all_ports=true;for(const auto& id:in["coastal_ports"]){const auto& p=w["provinces"][id.get<std::string>()];++coasts;all_ports=all_ports&&s::num(s::obj(p,"buildings"),"Harbor")>=1;}check(all_ports&&coasts>500,"Every expanded coastal province has a Harbor");
 auto land=w["provinces"][home];const auto foreign=s::text(w["countries"][other],"capital");
 auto claims=w;claims["provinces"][foreign]["claims"].erase(tag);claims["provinces"][foreign]["cores"].erase(tag);
 check(wc::nation_start_project(claims,in["nation_rules"],tag,foreign,"claim",1,"").value("ok",false),"Claim starts with free Adventurer");
 const auto key="claim:"+tag+":"+foreign;check(claims["nation"]["projects"][key]["required_days"]==90&&!s::text(claims["nation"]["projects"][key],"agent").empty(),"Claim fixed at 90 days and actor reserved");
 wc::actors::refresh(claims,tag);check(s::num(claims["countries"][tag]["agent_summary"]["adventurer"],"available")==0,"Reservation reflected in free agent count");
 claims["nation"]["projects"][key]["progress"]=89;claims["day"]=2;wc::nation_daily_ready(claims,in["nation_rules"],2);wc::actors::refresh(claims,tag);
 check(!claims["nation"]["projects"].contains(key)&&claims["provinces"][foreign]["claims"].contains(tag),"Claim completes after 90 increments");
 check(s::num(claims["countries"][tag]["agent_summary"]["adventurer"],"available")==1,"Adventurer released after claim");
 auto neutral=land;neutral["owner"]="Neutral";neutral["controller"]="Neutral";claims["provinces"]["TEST"]=neutral;
 check(!wc::nation_project_availability(claims,in["nation_rules"],tag,"TEST","claim",1).value("ok",false),"Neutral claim rejected");
 for(int tier=0;tier<=3;++tier){auto core=w;auto& p=core["provinces"][home];p["cores"].erase(tag);p["claims"].erase(tag);if(tier)p["claims"][tag]={{"since_day",1},{"expires_day",nullptr},{"quality",tier}};
  core["people"]["records"][ruler]["legitimacy"]=100.;check(wc::nation_start_project(core,in["nation_rules"],tag,home,"core",1).value("ok",false),"Core starts using legitimacy");
  const int expected=tier==3?365:tier==2?548:tier==1?657:730;check(core["nation"]["projects"]["core:"+tag+":"+home]["required_days"]==expected,"Claim discounts coring time");
  const double spent=100.-s::num(core["people"]["records"][ruler],"legitimacy");check(std::abs(spent-std::max(1.,wc::nation_detail::development(p)*.5)*(tier==3?.67:1.))<1e-8,"Permanent claim legitimacy discount");
  p["authority"]=0.;p["authority_recovering"]=true;p["authority_target"]=100.;p["authority_day"]=1;wc::state_finance::recover_authority(p,100,.25);check(p["authority"]==0.,"Uncored Authority frozen");
  core["nation"]["projects"]["core:"+tag+":"+home]["progress"]=expected-1;core["day"]=101;wc::nation_daily_ready(core,in["nation_rules"],101);
  check(p["cores"].contains(tag),"Core completion grants title");wc::state_finance::recover_authority(p,102,.25);check(s::num(p,"authority")>0.,"Authority resumes only after core completion");
 }
 auto colony=w;colony["provinces"]=json::object();auto& target=colony["provinces"]["TEST"];target=neutral;target["rural"]=100;target["urban"]=0;target["demographics"]={{"cultures",{{"Ainu",100}}},{"religions",{{"Animist",100}}}};
 colony["provinces"][home]=land;colony["provinces"][home]["rural"]=10000;colony["provinces"][home]["urban"]=0;colony["countries"][tag]["expansion_speed"]=1.;
 const auto start_pop=10100.;for(int i=0;i<5;++i){colony["day"]=i+2;check(!wc::settlers::tick(colony,tag,"TEST"),"Control not granted prematurely");}
 check(target["owner"]=="Neutral"&&s::num(target["colonization"]["settlers"],tag)>0,"Settlers accumulate without instant ownership");
 double total=0;for(const auto& p:colony["provinces"])total+=s::num(p,"urban")+s::num(p,"rural");check(total==start_pop,"Migration conserves people");
 for(int i=0;i<30&&target["owner"]=="Neutral";++i){colony["day"]=20+i;wc::settlers::tick(colony,tag,"TEST");}
 check(target["owner"]==tag&&target["cores"].contains(tag),"Settlement threshold grants owner/control/core");
 auto contest=colony;auto& disputed=contest["provinces"]["TEST"];disputed["owner"]="Neutral";disputed["controller"]="Neutral";disputed["rural"]=100;disputed["urban"]=0;disputed.erase("colonization");
 contest["countries"][tag]["expansion_speed"]=.1;contest["countries"][other]["expansion_speed"]=1.;contest["provinces"]["OTHERHOME"]=land;contest["provinces"]["OTHERHOME"]["owner"]=other;contest["provinces"]["OTHERHOME"]["controller"]=other;contest["provinces"]["OTHERHOME"]["rural"]=10000;
 for(int i=0;i<20&&disputed["owner"]=="Neutral";++i){wc::settlers::tick(contest,tag,"TEST");wc::settlers::tick(contest,other,"TEST");}
 check(disputed["owner"]==other&&disputed["colonization"]["settlers"].contains(tag),"Higher colonizing power can overtake a competing settlement");
 auto overseas=colony;auto& island=overseas["provinces"]["TEST"];island["coastal"]=true;island["neighbors"]=json::array();auto& port=overseas["provinces"][home];port["coastal"]=true;port["buildings"]["Harbor"]=1;island["x"]=s::num(port,"x")+100;island["y"]=port["y"];
 check(!wc::settlers::source(overseas,tag,island).empty(),"Overseas colonization retains Harbor-supported access");
 auto growth=w;growth["provinces"]={{home,land}};growth["countries"][tag]["manpower"]=0;growth["countries"][tag]["manpower_capacity"]=1000;growth["countries"][tag]["conscription_fraction"]=.015;
 growth["provinces"][home]["authority"]=100.;growth["provinces"][home]["jp_population"]={{"month",100},{"natural",1000}};
 const int before=int(s::num(growth["provinces"][home],"rural"));wc::expansion::growth_reserves(growth,100,in["economy_rules"]);
 check(growth["countries"][tag]["manpower"]==15&&growth["provinces"][home]["rural"]==before-15,"Growth diverted to reserve exactly once");wc::expansion::growth_reserves(growth,100,in["economy_rules"]);check(growth["countries"][tag]["manpower"]==15,"Growth receipt idempotent");
 auto full=growth;full["provinces"][home]["urban"]=0;full["provinces"][home]["rural"]=2000;full["provinces"][home]["jp_population"]={{"month",101},{"natural",1000}};full["countries"][tag]["manpower"]=15;full["countries"][tag]["manpower_capacity"]=15;
 wc::expansion::growth_reserves(full,101,in["economy_rules"]);const int raised=int(s::num(full["countries"][tag],"manpower"))-15;
 check(raised>0&&s::num(full["countries"][tag],"manpower")<=s::num(full["countries"][tag],"manpower_capacity"),"New census grows an initially full reserve without exceeding its new cap");
 check(2000-int(s::num(full["provinces"][home],"rural"))==raised,"Full reserve conserves population when rounding at cap");
 json reserve={{"manpower",0},{"mobilization_pending",180},{"mobilization_daily",1.}};wc::manpower::recover(reserve,1000);check(reserve["manpower"]==1&&reserve["mobilization_pending"]==179,"Mobilization gradual");reserve["mobilization_pending"]=0;wc::manpower::recover(reserve,1000);check(reserve["manpower"]==1,"No obsolete capacity-based reserve refill");
 auto refill=w;const auto refill_id=wc::military_detail::create(refill,tag,home,"militia",1);auto& replenishing=refill["military"]["armies"][refill_id];replenishing["regiments"][0]["men"]=100;replenishing["request_replacements"]=true;refill["countries"][tag]["manpower"]=1000;refill["countries"][tag]["treasury"]=1000.;wc::military_detail::SupplyAtlas supply;
 refill["date"]["day"]=2;wc::military_detail::japan_rest(refill,replenishing,supply);check(replenishing["regiments"][0]["men"]==100,"No daily regiment refill between month ticks");
 refill["date"]["day"]=1;wc::military_detail::japan_rest(refill,replenishing,supply);check(replenishing["regiments"][0]["men"].get<int>()>100&&refill["countries"][tag]["manpower"].get<int>()<1000,"Monthly Peasant replacements consume free manpower");
 auto fish=w;fish["countries"]["XITL"]["reforms"]["1"]="fishing_mechanism";fish["countries"]["XITL"]["treasury"]=100.;
 auto fisher_ai=w;fisher_ai["countries"]["XITL"]["reforms"]=json::object();fisher_ai["countries"]["XITL"]["treasury"]=100.;wc::country_ai_reforms(fisher_ai,"XITL");check(fisher_ai["countries"]["XITL"]["reforms"]["1"]=="fishing_mechanism","Kamchatkan AI chooses fishing reform");
 std::string sea;for(const auto& [id,p]:fish["provinces"].items())if(p.value("water",false)){for(const auto& n:wc::military_detail::array(p,"neighbors"))if(s::text(s::obj(fish["provinces"],n.get<std::string>()),"owner")=="XITL"){sea=id;break;}if(!sea.empty())break;}
 check(!sea.empty(),"Kamchatka has a neighbouring sea");fish["intelligence"]["observers"]["XITL"]["known"].push_back(sea);
 check(wc::expansion::fish(fish,"XITL",sea).value("ok",false),"Fishing commissions");const auto paid=fish["countries"]["XITL"]["treasury"];fish["day"]=90;wc::expansion::daily(fish);check(fish["fishing_expeditions"].contains("XITL"),"Fishing not completed early");fish["day"]=91;wc::expansion::daily(fish);check(!fish["fishing_expeditions"].contains("XITL"),"Fishing resolves after 90 days");
 wc::expansion::ai(fish,"XITL");check(fish["fishing_expeditions"].contains("XITL"),"AI commissions eligible fishing expedition");
 auto mandate=w;mandate["mandate_state"]["value"]=100.;check(!wc::expansion::reform(mandate,"JMNG",2).value("ok",false),"Cannot skip imperial reforms");check(!wc::expansion::reform(mandate,tag,1).value("ok",false),"Only Emperor may reform");check(wc::expansion::reform(mandate,"JMNG",1).value("ok",false)&&mandate["mandate_state"]["value"]==25.,"Mandate reform costs 75");
 auto imperial_ai=w;imperial_ai["mandate_state"]["value"]=90.;wc::expansion::ai(imperial_ai,"JMNG");check(imperial_ai["mandate_state"]["reforms"]==1&&imperial_ai["mandate_state"]["value"]==15.,"AI Emperor purchases next reform through shared resolver");
 for(int tier=2;tier<=7;++tier){mandate["mandate_state"]["value"]=100.;check(wc::expansion::reform(mandate,"JMNG",tier).value("ok",false),"Seven sequential imperial reforms");}
 check(!mandate["nation"]["subjects"].contains("JM01"),"Final reform unifies Chinese commands");
 auto load=in;load["command"]="load";load["save"]=save;auto loaded=sim.request(load);check(loaded.value("ok",false),"New model save/load round trip");save["state"].erase("expansion_model_version");load["save"]=save;check(!sim.request(load).value("ok",false),"Old model rejected explicitly");
 std::cout<<"v268 focused native checks: "<<checks<<" passed\n";
}catch(const std::exception& e){std::cerr<<"FAIL "<<e.what()<<"\n";return 1;}
