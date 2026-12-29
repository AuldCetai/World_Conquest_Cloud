#include "native_test_support.hpp"
#include <cmath>
bool near(double a,double b){return std::abs(a-b)<.00001;}
int main()try{
 using namespace wc::military_detail;
 auto in=rules();in["command"]="start";wc::Simulation sim;check(sim.request(in).value("ok",false),"Start real initialized base fixture");
 const std::string a="JASH",b="JUES";auto w=sim.request({{"command","save"}}).at("state");const auto home=capital(w,a),seat=capital(w,b);
 std::string third;for(const auto& [tag,c]:w["countries"].items())if(tag!=a&&tag!=b&&!neutral(tag)&&!capital(w,tag).empty()){third=tag;break;}
 check(!third.empty(),"Third active diplomatic participant");
 w["military"]["relations"]=json::object();w["military"]["wars"]=json::object();w["nation"]["subjects"]=json::object();w["military"]["subjects"]=json::object();
 w["military"]["war_rules"]=read("data/content/casus_belli.json");w["battle_rules"]=read("data/content/battle_rules.json");
 w["mandate_state"]={{"holder",b},{"value",60.},{"reforms",4},{"last_month",0}};
 w["nation"]["subjects"][a]={{"kind","tributary"},{"overlord",b}};w["military"]["subjects"]=w["nation"]["subjects"];
 check(wc::mandate_effects::access(w,a),"Emperor's non-Ming tributary gets Mandate access");
 check(!wc::expansion::mandate_view(w,a).empty(),"Mandate view exposes current Emperor to tributary");
 check(wc::expansion::mandate_view(w,a)["holder"]==b,"Mandate view follows live holder, not hardcoded Ming");
 check(access(w,b,a)&&!access(w,a,b),"Tributary automatically grants passage to overlord, not reverse");
 check(allowed(w,home,b),"Overlord can actually enter subject-owned land");
 auto options=wc::military_war_options(w,a,b);check(options.contains("take_mandate")&&options.size()==1,"Tributary may only use Mandate challenge, no unrelated independent CB");
 auto plan=wc::military_war_preview(w,a,b,"take_mandate");check(plan["valid"],"Tributary can challenge its own Emperor");
 for(const auto& v:plan["defenders"])check(v!=a,"Challenger never joins both sides");
 auto ally_world=w;
 ally_world["military"]["relations"][pair(b,third)]={{"status","alliance"},{"opinion",200}};
 auto coalition=wc::military_war_preview(ally_world,a,b,"take_mandate");
 check(coalition["valid"]&&coalition["defensive_calls"].contains(third),"War estimates explicitly consider enemy allies");
 check(real(coalition,"defense_strength")>=real(plan,"defense_strength"),"Enemy coalition contributes to estimated strength");
 check(wc::military_declare_war(w,a,b,"take_mandate")["ok"],"Shared declaration executes Mandate challenge");
 check(!subjects(w).contains(a)&&war(w,a,b),"Challenge ends tributary status and starts real war");
 check(wc::mandate_effects::access(w,a),"Claimant retains screen access while Mandate war continues");
 auto offer=wc::peace_empty_offer(a,b);offer["concessions"][b]["take_mandate"]=true;
 auto before=w;check(!wc::peace_preview(w,offer,false,true)["ok"],"Mandate demand rejected without capital control");check(w==before,"Failed Mandate preview is read-only");
 w["provinces"][seat]["controller"]=a;
 auto& wi=w["military"]["wars"][pair(a,b)];wi["score"]=str(wi,"a")==a?90.:-90.;
 auto preview=wc::peace_preview(w,offer,false,true);check(preview["ok"]&&preview["accepted"],"Mandate term accepted with capital and sufficient score");
 check(near(preview["costs"][b]["take_mandate"],90),"Mandate transfer costs exactly 90 war score");
 w["nation"]["subjects"][third]={{"kind","tributary"},{"overlord",b}};w["military"]["subjects"]=w["nation"]["subjects"];
 check(wc::peace_build_ai_offer(w,a,b).at("concessions").at(b).value("take_mandate",false),"Victorious AI prioritizes a valid Mandate settlement");
 auto treaty=wc::peace_commit(w,offer,1,false,true);check(treaty["ok"],"Transactional Mandate peace executes");
 check(w["mandate_state"]["holder"]==a&&w["mandate_state"]["value"]==75.&&w["mandate_state"]["reforms"]==0,"New Emperor, Mandate 75 and reforms reset");
 check(w["nation"]["subjects"][third]["overlord"]==a,"Existing imperial tributaries follow the new Emperor");
 check(wc::expansion::mandate_view(w,third)["person"]==w["countries"][a]["household_people"]["ruler"],"Tributary sees new ruler as Emperor");
 // Paid/requested passage is directed, expires and charges only on acceptance.
 w=before;w["nation"]["subjects"]=json::object();w["military"]["subjects"]=json::object();w["military"]["relations"]=json::object();w["military"]["wars"]=json::object();
 w["countries"][a]["prestige"]=100.;w["countries"][a]["treasury"]=1000.;w["countries"][b]["treasury"]=1000.;
 w["developer"]["reveal_map"]=true;wc::diplomatic_encounter(w,a,b);
 const double cost=real(clan_treaty_preview(w,a,b,"purchase_access"),"gold");
 check(cost>0&&clan_treaty_preview(w,a,b,"purchase_access")["reason"]=="","Purchase access quote available");
 check(clan_treaty(w,a,b,"purchase_access",true)["accepted"],"Consenting purchased access accepted");
 check(access(w,a,b)&&!access(w,b,a),"Purchase grants passage in requested direction only");
 {
  auto probe=w;
  probe["player_tag"]=third;
  probe["countries"][a]["stability"]=50;
  probe["countries"][a]["war_exhaustion"]=0;
  probe["countries"][b]["prestige"]=0;
  auto& rel=probe["military"]["relations"][pair(a,b)];
  const int expiry=day(probe)+89;
  check(access_treaty_until(rel,a)==expiry,"Day of purchase counts as the first of 90 days");
  // Hold other factors constant. Even the +5 opinion bonus alone falls
  // below event 194's threshold. The responding partner needs a real pact.
  rel["opinion"]=number(rel,"opinion")+5-opinion(probe,a,b);
  auto accepts=[&](){return wc::jp_conditions::Context(probe,b).accepts(a,194,"jp_194");};
  probe["day"]=expiry;probe["military"]["current_day"]=expiry;
  check(access(probe,a,b)&&accepts(),"Final day still counts for movement and responding clan goodwill");
  rel["access_grants"]={{b,expiry+10}};
  check(!access(probe,a,b)&&!accepts(),"Reverse passage gives no goodwill to the non-beneficiary");
  rel["access_until"]=expiry;
  check(access(probe,a,b)&&access(probe,b,a)&&accepts(),"Legacy mutual passage applies in events and movement");
  probe["day"]=expiry+1;probe["military"]["current_day"]=expiry+1;
  check(!access(probe,a,b)&&access(probe,b,a)&&!accepts(),"Only the longer directional grant survives expiry");
 }
 check(near(w["countries"][a]["treasury"],1000.-cost)&&near(w["countries"][b]["treasury"],1000.+cost),"Purchase transfers gold once, without creation");
 w["day"]=int(w["day"])+90;w["military"]["current_day"]=w["day"];check(!access(w,a,b),"Purchased access expires after 90 days");
 auto rejected=w;rejected["countries"][a]["treasury"]=0.;auto unchanged=rejected;check(!clan_treaty(rejected,a,b,"purchase_access",true)["ok"]&&rejected==unchanged,"Unaffordable purchase has no side effects");
 // Native privilege cap including revoke and effect-provided slots.
 auto nr=read("data/content/nation_systems.json");w=before;w["countries"][a]["estates"]["nobility"]["privileges"]=json::array();
 for(int i=0;i<6;++i)nr["estate_privileges"]["nobility"]["test"+std::to_string(i)]={{"loyalty",1},{"power",1}};
 for(int i=0;i<4;++i)check(wc::nation_toggle_privilege_ready(w,nr,a,"nobility","test"+std::to_string(i))["ok"],"Four native privilege slots grant normally");
 auto capped=w;check(!wc::nation_toggle_privilege_ready(w,nr,a,"nobility","test4")["ok"]&&w==capped,"Fifth privilege rejected atomically");
 w["countries"][a]["estate_privilege_slots_bonus"]=1;check(wc::nation_toggle_privilege_ready(w,nr,a,"nobility","test4")["ok"],"Modifier can expand privilege limit");
 check(wc::nation_toggle_privilege_ready(w,nr,a,"nobility","test0")["ok"],"Privileges remain revocable at cap");
 // Annual title rewards and the actual financial quote consumer.
 w=before;w["ronin_court"]["court"]["title_holder"]=a;w["countries"][a]["prestige"]=0.;w["countries"][a]["infamy"]=30.;w["countries"][a]["reforms"]=json::object();w["countries"][a]["reform_award_year"]=1400;w["date"]["year"]=1401;w["last_reform_award_year"]=1400;
 const auto person=str(w["countries"][a]["household_people"],"ruler");w["people"]["records"][person]["legitimacy"]=50.;wc::country_annual_reforms(w);
 check(near(w["countries"][a]["prestige"],10)&&near(w["countries"][a]["infamy"],25)&&near(w["people"]["records"][person]["legitimacy"],55),"Shogun annual prestige, infamy and ruler legitimacy settle");
 auto rewarded=w;wc::country_annual_reforms(w);check(w==rewarded,"Annual rewards cannot be collected twice");
 auto quote=wc::economy_totals(w,in["economy_rules"],a,json::object(),100.,nullptr,true);check(near(quote["budget_lines"]["army_maintenance"]["shogun_multiplier"],.85),"Actual Finance/settlement formula includes Shogun upkeep discount");
 // Shared siege resolver: seven-day D10 phases, manpower halt and capture.
 w=before;w["day"]=1;w["date"]={{"year",1400},{"month",1},{"day",2}};w["military"]["sieges"]=json::object();w["military"]["armies"]=json::object();w["provinces"][seat]["buildings"]["Fort"]=1;
 w["military"]["relations"][pair(a,b)]["status"]="war";
 const auto army=create(w,a,seat,"infantry",6);auto low=w;for(auto& r:low["military"]["armies"][army]["regiments"])r["men"]=100;update(low["military"]["armies"][army]);
 occupations(low,seat,{army});check(low["military"]["sieges"][seat]["status"]=="insufficient_manpower"&&low["military"]["sieges"][seat]["progress"]==0.,"Fortified siege halts below 1000 men");
 for(int d=1;d<=6;++d){w["day"]=d;w["military"]["current_day"]=d;occupations(w,seat,{army});}check(w["military"]["sieges"][seat]["progress"]==0.,"Fort cannot fall before first siege phase");
 w["day"]=7;w["military"]["current_day"]=7;occupations(w,seat,{army});auto& siege=w["military"]["sieges"][seat];check(number(siege,"roll")>=1&&number(siege,"roll")<=10&&real(siege,"progress")>0,"First shared phase records D10 and progress");
 auto once=siege;occupations(w,seat,{army});check(siege==once,"Siege phase cannot repeat within a day");
 check(wc::siege_report(w,a,seat)["ok"],"Participant siege report available");check(!wc::siege_report(w,third,seat)["ok"],"Hidden siege report cannot leak through FoW");
 for(int d=8;d<120&&w["military"]["sieges"].contains(seat);++d){w["day"]=d;w["military"]["current_day"]=d;occupations(w,seat,{army});}
 check(controller(w["provinces"][seat])==a&&!w["military"]["sieges"].contains(seat),"Shared phases eventually occupy fort without changing ownership");check(str(w["provinces"][seat],"owner")==b,"Siege changes control only");
 // Daily provisions remain daily; only monthly boundary applies losses.
 w=before;w["military"]["armies"]=json::object();w["military"]["garrisons"]=json::object();const auto attr=create(w,a,seat,"infantry",6);w["military"]["relations"][pair(a,b)]["status"]="war";w["date"]={{"year",1400},{"month",1},{"day",2}};
 const int initial=men(w["military"]["armies"][attr]);for(int d=2;d<=30;++d){w["day"]=d;w["military"]["current_day"]=d;w["date"]["day"]=d;attrition(w);}check(men(w["military"]["armies"][attr])==initial,"Exposure and food accounting do not cause daily attrition casualties");
 const double prior=real(w["military"]["armies"][attr]["regiments"][0],"monthly_attrition_risk");check(prior>0,"Foreign exposure accumulated");w["day"]=31;w["military"]["current_day"]=31;w["date"]={{"year",1400},{"month",2},{"day",1}};attrition(w);
 check(men(w["military"]["armies"][attr])<initial,"Casualties settle on calendar month boundary");check(real(w["military"]["armies"][attr],"last_attrition_rate")>=prior*1.25,"Monthly settlement increases accumulated risk by 25%");
 const int after=men(w["military"]["armies"][attr]);attrition(w);check(men(w["military"]["armies"][attr])==after,"No duplicate same-month casualty settlement");
 std::cout<<"v287: "<<checks<<" focused native checks passed\n";return 0;
}catch(const std::exception& e){std::cerr<<"FAIL after "<<checks<<": "<<e.what()<<"\n";return 1;}
