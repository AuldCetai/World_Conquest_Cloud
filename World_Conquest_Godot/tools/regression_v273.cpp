#include "native_test_support.hpp"
using namespace wc::military_detail;
namespace f=wc::state_finance;
namespace s=wc::systems;
int main()try{
 auto in=rules();in["command"]="start";in["map"]=read("data/scenarios/japan_1400/campaign_frontier.json");
 wc::Simulation sim;auto started=sim.request(in);check(started.value("ok",false),"Current campaign starts");
 auto original=sim.request({{"command","save"}})["state"];
 const std::string tag="JASH",enemy="JKAM",subject="JHOS";const auto home=capital(original,tag),away=capital(original,enemy);
 auto authority=original;authority["governance_finance"]["last_month"]=-1;auto& p=authority["provinces"][home];
 p["authority"]=10.;p["authority_target"]=100.;p["authority_recovering"]=true;p["authority_day"]=1;
 authority["day"]=16;f::daily_and_refresh(authority);check(p["authority"]==10.,"No daily Authority recovery");
 authority["day"]=31;f::month(authority,1);check(std::abs(s::num(p,"authority")-19.38)<.011,"Monthly recovery pays 30 days at old rate plus 25 percent");
 auto once=p["authority"];f::month(authority,1);check(p["authority"]==once,"Monthly Authority receipt prevents duplicates");
 p["cores"].erase(tag);authority["day"]=60;f::daily_and_refresh(authority);f::month(authority,2);check(p["authority"]==once,"Uncored provinces do not recover");
 p["cores"][tag]={{"since_day",60},{"expires_day",nullptr}};authority["day"]=61;f::month(authority,3);check(s::num(p,"authority")<=s::num(json{{"v",once}},"v")+.32,"No banked recovery from uncored days");
 auto distance=original;auto sample=distance["provinces"][home];distance["provinces"]={{"CAP",sample},{"COURT",sample},{"FAR",sample}};
 distance["countries"][tag]["capital"]="CAP";distance["width"]=1000;distance["height"]=1000;
 for(auto& q:distance["provinces"]){q["y"]=0.;q["buildings"]=json::object();}
 distance["provinces"]["CAP"]["x"]=0.;distance["provinces"]["COURT"]["x"]=100.;distance["provinces"]["COURT"]["buildings"]["Courthouse"]=1;distance["provinces"]["FAR"]["x"]=110.;distance["provinces"]["FAR"]["authority_local_modifier"]=100.;
 f::refresh_authority(distance);check(s::num(distance["provinces"]["FAR"],"authority_target")<85.,"Nearest Authority source limits even positive modifiers");
 auto resumed=original;auto& resumed_p=resumed["provinces"][home];resumed_p["authority"]=10.;resumed_p["authority_target"]=10.;resumed_p["authority_recovering"]=false;resumed_p["authority_day"]=1;resumed["day"]=80;f::refresh_authority(resumed);check(resumed_p["authority_recovering"]==true&&resumed_p["authority_day"]==80,"A newly raised limit cannot bank recovery from days at the old cap");
 auto bankruptcy=original;auto& c=bankruptcy["countries"][tag];c["loans"]["test"]={{"principal",100}};c["inflation"]=20.;c["stability"]=100.;
 const auto ruler=s::text(c["household_people"],"ruler");bankruptcy["people"]["records"][ruler]["legitimacy"]=90.;bankruptcy["provinces"][home]["authority"]=80.;
 const auto army=create(bankruptcy,tag,home,"infantry",2);auto& reg=bankruptcy["military"]["armies"][army]["regiments"];reg[1]["ronin_company"]="bankrupt-company";
 bankruptcy["ronin_court"]["companies"]["bankrupt-company"]={{"employer",tag},{"kind","mercenary"},{"leader",""}};
 check(f::bankrupt(bankruptcy,tag).value("ok",false),"Bankruptcy shared command succeeds");
 check(c["loans"].empty()&&c["inflation"]==0.&&c["stability"]==0.,"Bankruptcy clears debt/inflation and removes 100 stability");
 check(bankruptcy["people"]["records"][ruler]["legitimacy"]==50.&&bankruptcy["provinces"][home]["authority"]==70.,"Bankruptcy legitimacy and Authority penalties");
 check(reg.size()==1&&bankruptcy["military"]["armies"][army]["men"]==200,"Mixed army keeps regular forces only");
 check(bankruptcy["ronin_court"]["companies"]["bankrupt-company"]["employer"]==""&&bankruptcy["ronin_court"]["companies"]["bankrupt-company"]["regiments"].size()==1,"Dismissed company returns to pool");
 auto subjects=original;subjects["nation"]["subjects"].erase(tag);subjects["nation"]["subjects"].erase(enemy);subjects["nation"]["subjects"][subject]={{"overlord",tag},{"kind","tributary"},{"since_day",1}};
 check(!participants(subjects,tag).count(subject)&&participants(subjects,tag,true).count(subject),"Tributaries join defensive participation only");
 check(!ally_reason(subjects,subject,tag,{enemy},false).empty(),"Cannot call a tributary offensively");
 subjects["countries"][subject]["treasury"]=100.;auto paid=wc::nation_tribute_ready(subjects,in["nation_rules"],subject,1,100.);
 check(paid==12.5&&wc::nation_tribute_ready(subjects,in["nation_rules"],subject,1,100.)==0.,"Tributary pays 12.5 percent once monthly");
 const auto desire=wc::nation_liberty_desire(subjects,subject);check(desire["breakdown"]["Tributary autonomy"]==20.&&s::num(desire,"value")>=0&&s::num(desire,"value")<=100,"Liberty desire is bounded with tributary surcharge");
 subjects["countries"][subject]["governed_development"]=100000.;check(wc::nation_liberty_desire(subjects,subject)["value"]==100.,"Oversized subject reaches maximum Liberty desire");
 auto wall=original;wall["country_rules"]["mandate"]["great_wall_key_provinces"]=json::array({home,home,away});wall["mandate_state"]["holder"]=tag;wall["mandate_state"]["last_month"]=-1;
 wall["provinces"][away]["owner"]=tag;wall["provinces"][away]["controller"]=enemy;
 wc::expansion::month(wall,1);check(wall["mandate_state"]["unheld_wall_keys"]==1&&wall["mandate_state"]["breakdown"]["Great Wall key provinces"]==-.05,"Occupation counts against unique Great Wall keys");
 wall["nation"]["subjects"][enemy]={{"overlord",tag},{"kind","tributary"}};wc::expansion::month(wall,2);check(wall["mandate_state"]["unheld_wall_keys"]==0,"Subject-controlled Great Wall counts as held");
 auto war=original;war["nation"]["subjects"].erase(tag);war["nation"]["subjects"].erase(enemy);war["military"]["subjects"].erase(tag);war["military"]["subjects"].erase(enemy);
 auto declared=wc::military_declare_war(war,tag,enemy,"no_cb",json::array({"battles",nullptr}),json::array());
 if(!declared.value("ok",false))throw std::runtime_error("War fixture: "+declared.dump());
 war["military"]["wars"][pair(tag,enemy)]["score"]=100.;
 auto offer=wc::peace_empty_offer(tag,enemy);offer["concessions"][enemy]["tributary"]=true;
 auto preview=wc::peace_preview(war,offer,false,true);check(preview.value("ok",false)&&preview["costs"][enemy]["tributary"]==90.,"Tributary peace has exactly 90 warscore cost");
 auto treaty=war;auto settled=wc::peace_commit(treaty,offer,1,false,true);if(!settled.value("ok",false))throw std::runtime_error(settled.dump());
 check(treaty["nation"]["subjects"][enemy]["kind"]=="tributary"&&treaty["nation"]["subjects"][enemy]["overlord"]==tag&&!wc::military_detail::war(treaty,tag,enemy),"Peace establishes tributary and ends war atomically");
 auto invalid=offer;invalid["concessions"][tag]["tributary"]=true;const auto unchanged=war;check(!wc::peace_commit(war,invalid,1,false,true).value("ok",false)&&war==unchanged,"Mutual tributary cycle rejected without mutation");
 war["nation"]["subjects"][subject]={{"overlord",enemy},{"kind","vassal"},{"since_day",1}};war["countries"][subject]["overlord"]=enemy;
 offer=wc::peace_empty_offer(tag,enemy);offer["concessions"][enemy]["release_subjects"].push_back(subject);
 preview=wc::peace_preview(war,offer,false,true);check(preview.value("ok",false)&&s::num(preview["costs"][enemy]["release_subjects"],subject)>=10.,"Release-subject cost derives from development");
 settled=wc::peace_commit(war,offer,1,false,true);check(settled.value("ok",false)&&!war["nation"]["subjects"].contains(subject)&&!war["countries"][subject].contains("overlord"),"Peace releases selected subject and clears aliases");
 auto values=original;auto& vc=values["countries"][tag];vc["enacted_laws"]=json::object();vc["reforms"]=json::object();
 for(const auto& axis:values["country_rules"]["axes"]){
  const auto id=s::text(axis,"id");const auto& effects=axis["per_tier_effects"];
  check(effects.size()==2,"Every Values axis has two signed tradeoffs");
  for(const int sign:{-1,1}){
   vc["values_base"]=json::object();vc["values_base"][id]=3*sign;wc::country_law_effects(values,tag);
   for(const auto& [key,delta]:effects.items()){
    const double expected=3*sign*delta.get<double>();
    if(key=="authority_bonus")check(std::abs(s::num(vc["laws"],key)-expected)<1e-8,"Authority value effect reverses exactly");
    else{const std::string field=key=="income_multiplier"?"law_income_multiplier":key=="manpower_multiplier"?"law_manpower_multiplier":"law_army_upkeep_multiplier";check(std::abs(s::num(vc,field)-1.-expected)<1e-8,"Positive/negative Value effects reach existing gameplay multipliers");}
   }
  }
 }
 std::cout<<"v273 focused checks: "<<checks<<" passed\n";
}catch(const std::exception& e){std::cerr<<"FAIL "<<e.what()<<"\n";return 1;}
