#include "native_test_support.hpp"
#include <set>
namespace md=wc::military_detail;
static void run(const std::string& map){
 auto in=rules();in["command"]="start";in["map"]=read("data/scenarios/"+map+"/map.json");in["seed"]=256;
 std::map<std::string,int> owned;for(const auto& p:in["map"]["provinces"])if(md::national_land(p))++owned[wc::systems::text(p,"owner")];
 std::string tag=map=="japan_1400"?"JASH":"";int maximum=0;for(const auto& [id,n]:owned)if(id!="Neutral"&&n>maximum&&tag!="JASH"){tag=id;maximum=n;}
 in["country"]=tag;
 if(map!="japan_1400"){
  in["japan_technologies_json"]=read("data/content/japan_technologies.json").dump();
  in["regional_technologies"]=read("data/content/regional_technologies.json");in["regional_coasts"]=read("data/content/regional_coasts.json");
 }
 wc::Simulation sim;auto view=sim.request(in);if(!view.value("ok",false))throw std::runtime_error(view.dump());check(true,"Actual maintained setting starts");
 auto save=sim.request({{"command","save"}});auto w=save["state"];const auto& records=w["people"]["records"];
 std::set<std::string> active;for(const auto& p:w["provinces"])if(md::national_land(p)&&p["owner"]!="Neutral")active.insert(p["owner"]);
 bool rulers=true;int generated=0;for(const auto& id:active){const auto ruler=wc::systems::text(w["countries"][id]["household_people"],"ruler");rulers&=records.contains(ruler)&&wc::people::alive(records[ruler]);if(!records.contains(ruler))continue;const auto& p=records[ruler];const auto name=wc::systems::text(p,"name");rulers&=!name.empty()&&!wc::people::collective(name)&&name.find(" (")==std::string::npos;if(p.value("provenance",std::string{})=="generated")++generated;}
 check(rulers,"Every active realm has a named ruler without commentary");check(generated>0,"Unrecorded rulers are simulated persons");
 if(map=="japan_1400")check(records["yoshimochi"]["name"]=="Ashikaga Yoshimochi","Known historical ruler preserved");
 auto custom=w;auto ruler=wc::systems::text(w["countries"][tag]["household_people"],"ruler");custom["people"]["records"][ruler]["name"]="Test Ruler (rule contested by another)";custom["people"]["records"][ruler]["legitimacy"]=47.;const auto before_id=ruler;wc::people::initialize(custom);
 check(custom["people"]["records"][ruler]["name"]=="Test Ruler"&&custom["people"]["records"][ruler]["name_notes"]=="Test Ruler (rule contested by another)","Old-save commentary separated into notes");
 check(custom["people"]["records"][ruler]["legitimacy"]==47.&&custom["countries"][tag]["household_people"]["ruler"]==before_id,"Name cleanup preserves person identity and stats");
 auto once=custom;wc::people::initialize(custom);check(custom==once,"Name normalization is idempotent and consumes no RNG on repeat");
 auto generated_world=w;generated_world["people"]["records"][ruler]["name"]="Acting steward of Somewhere";wc::people::initialize(generated_world);check(!wc::people::collective(wc::systems::text(generated_world["people"]["records"][ruler],"name")),"Legacy anonymous steward receives a personal name");
 check(!wc::people::collective("Gerard")&&!wc::people::collective("Gerald")&&wc::people::collective("Regional community leaders"),"Whole-word placeholder detection preserves personal names");
 check(wc::people::plain_name("Charles VI")=="Charles VI"&&wc::people::plain_name("Richard II (nominal claim)")=="Richard II","Regnal numbers retained,annotations removed");
 auto snapshot=w;auto card=sim.request({{"command","character"},{"person",ruler}});auto mods=sim.request({{"command","modifiers"},{"scope","country"},{"id",tag}});check(card.value("ok",false)&&mods.value("ok",false),"Shared character/modifier views available");check(sim.request({{"command","save"}})["state"]==snapshot,"Views are read-only");
 auto trait_world=w;trait_world["people"]["records"][ruler]["traits"]=json::array({"brave"});trait_world["people"]["records"][ruler]["modifiers"]={{"tested_modifier",{{"value",5}}}};const auto rows=wc::modifier_view::rows(trait_world,"character",ruler);check(rows.size()==1&&rows[0]["id"]=="tested_modifier","Traits and modifiers remain separate projections");
 auto general=w;const auto cash=general["countries"][tag]["treasury"];general["people"]["records"][ruler]["legitimacy"]=100.;auto hired=wc::nation_hire_general(general,in["nation_rules"],tag,1);check(hired.value("ok",false),"General hire available on every maintained map");check(general["people"]["records"][ruler]["legitimacy"]==90.&&general["countries"][tag]["treasury"]==cash,"General costs legitimacy without gold on every map");
 auto in_debt=w;in_debt["countries"][tag]["treasury"]=-10.;check(wc::nation_hire_general(in_debt,in["nation_rules"],tag,1).value("ok",false)&&in_debt["countries"][tag]["treasury"]==-10.,"Legitimacy appointment has no obsolete treasury gate");
 auto poor=w;poor["people"]["records"][ruler]["legitimacy"]=9.;auto unchanged=poor;check(!wc::nation_hire_general(poor,in["nation_rules"],tag,1).value("ok",false)&&poor==unchanged,"Insufficient legitimacy rejected atomically");
 auto restored=in;restored["command"]="load";restored["save"]=save;check(sim.request(restored).value("ok",false),"Existing save envelope round-trips");check(sim.request({{"command","save"}})["state"]["people"]["records"]==records,"Names,notes and person records persist");
 if(map!="japan_1400"){
  check(!w.contains("ronin_court")&&!w.contains("jp_house"),"No Japan-only clan/court/ronin model injected");
  check(w.value("regional_model_version",0)==1&&sim.request({{"command","japan_research"}}).value("ok",false),"Existing regional research/population model retained");
  auto council=w;council["countries"][tag]["advisor_income_multiplier"]=1.09;bool council_row=false;for(const auto& row:wc::modifier_view::rows(council,"country",tag))council_row|=row["id"]=="Council / Income multiplier";check(council_row,"Non-Japanese Council modifiers use actual aggregate store");
  std::string loser;for(const auto& candidate:active)if(candidate!=tag){loser=candidate;break;}auto peace=w;const auto pair=md::pair(tag,loser);peace["military"]["relations"][pair]["status"]="war";peace["military"]["wars"][pair]={{"a",tag},{"b",loser},{"active",true},{"score_a",100.}};peace["developer"]["accept_player_peace"]=true;auto offer=wc::peace_empty_offer(tag,loser);for(const auto& [id,p]:peace["provinces"].items())if(md::national_land(p)&&p["owner"]==loser){offer["concessions"][loser]["provinces"].push_back(id);peace["provinces"][id]["controller"]=tag;}auto settled=wc::peace_commit(peace,offer,1,true,true);check(settled.value("ok",false)&&peace["military"]["relations"][pair]["opinion"]==-100,"Actual peace settlement records the shared defeat opinion");

  auto newer=in;newer["seed"]=257;wc::Simulation other;check(other.request(newer).value("ok",false),"Second seed starts");auto different=other.request({{"command","save"}})["state"];bool changed=false;
  for(const auto& id:active){const auto a=wc::systems::text(w["countries"][id]["household_people"],"ruler"),b=wc::systems::text(different["countries"][id]["household_people"],"ruler");changed|=wc::systems::text(records[a],"name")!=wc::systems::text(different["people"]["records"][b],"name");}check(changed,"Unrecorded personal names vary with campaign seed");
 }
 std::cout<<map<<": "<<active.size()<<" active realms, "<<generated<<" simulated rulers\n";
}
int main(int argc,char**)try{run("japan_1400");if(argc==1){run("world_1400");run("north_america");}std::cout<<"PASS "<<checks<<" focused v256 character/native checks\n";return 0;}catch(const std::exception& e){std::cerr<<"FAIL "<<e.what()<<" after "<<checks<<" checks\n";return 1;}
