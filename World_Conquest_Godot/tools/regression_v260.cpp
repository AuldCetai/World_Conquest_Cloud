#include "native_test_support.hpp"
#include <chrono>
namespace md=wc::military_detail;
namespace service=wc::jp_service;
int main()try{
 auto in=rules();in["command"]="start";in["map"]=read("data/scenarios/japan_1400/campaign_frontier.json");in["japan_technologies_json"]=read("data/content/japan_technologies.json").dump();in["seed"]=20261219;
 wc::Simulation sim;const auto started=sim.request(in);if(!started.value("ok",false))throw std::runtime_error(started.dump());check(true,"Full 8067-location East Asia starts");
 auto envelope=sim.request({{"command","save"}});auto w=envelope["state"];const auto initial=w;
 const std::string own="JASH",foreign="JKAM";const auto ruler=service::ruler_id(w,own);const auto home=wc::systems::text(w["countries"][own],"capital");
 long long population=0;
 const std::set<std::string> regions={"Hokkaido","Tohoku","Kanto","Chubu","Kansai","Chugoku","Shikoku","Kyushu and islands"};
 for(const auto& p:w["provinces"])if(p.value("habitable",false)&&regions.count(wc::systems::text(p,"region")))population+=int(wc::systems::num(p,"urban"))+int(wc::systems::num(p,"rural"));
 check(population==11197000,"Authored Japanese total preserved exactly");
 for(const auto& [tag,c]:w["countries"].items())if(tag!="Neutral"&&wc::systems::num(c,"governed_territories")>0)check(c["employed_advisors"].empty(),"Opening advisors unemployed");
 check(service::court_member(w,own)&&!service::court_member(w,"JJOS")&&!service::court_member(w,"JMNG"),"Court membership uses capital geography");
 auto relocated=w;relocated["countries"]["JMNG"]["capital"]=home;relocated["provinces"][home]["owner"]="JMNG";relocated["ronin_court"]["court"]["title_holder"]="JMNG";
 check(service::court_member(relocated,"JMNG")&&wc::jp_shogunate::holder(relocated)=="JMNG","A foreign monarchy relocated to Japan can hold the shogunate without tag-ID exemptions");
 json receipts=json::object();for(const auto& [tag,c]:relocated["countries"].items())if(wc::systems::num(c,"governed_territories")>0)receipts[tag]={{"income",50.}};wc::jp_shogunate::assess(relocated,receipts);wc::jp_shogunate::validate(receipts,relocated);check(wc::systems::num(receipts["JMNG"],"shogun_tariff")>0,"Foreign-born shogun has valid balanced tariff receipts");
 w["countries"][foreign]["government_type"]="republic";check(!service::court_member(w,foreign),"Republic not an imperial court member");w=initial;
 auto& court=w["ronin_court"]["court"];court["sponsor"]=foreign;w["provinces"][home]["owner"]=foreign;w["people"]["records"][ruler]["legitimacy"]=0.;check(std::abs(service::support_delta(w,own)+.2)<1e-8,"Zero legitimacy gives -0.20 support/month");
 w["people"]["records"][ruler]["legitimacy"]=100.;check(std::abs(service::support_delta(w,own)-.1)<1e-8,"Full legitimacy gives +0.10 support/month");
 w["provinces"][home]["owner"]=own;court["sponsor"]=own;check(std::abs(service::support_delta(w,own)-.25)<1e-8,"Kyoto and sponsor add +0.15 monthly support");
 w["people"]["records"][ruler]["modifiers"]["favor_of_the_emperor"]={{"expires_month",service::month(w)+2}};check(std::abs(service::support_delta(w,own)-.5)<1e-8,"Emperor favor adds +0.25");
 w["date"]["month"]=3;check(std::abs(service::support_delta(w,own)-.25)<1e-8,"Expired favor has no effect");w=initial;
 const auto successor=wc::people::create(w,foreign,"Successor","ruler",1370,"Ashikaga");w["ronin_court"]["court"]["support"][foreign]=90.;w["countries"][foreign]["household_people"]["ruler"]=successor;service::court_review(w);check(service::support(w,foreign)==0.,"Clan support resets on ruler replacement");
 w["ronin_court"]["court"]["support"][foreign]=95.;wc::people::kill(w,ruler);service::court_review(w);check(wc::jp_shogunate::holder(w)==foreign&&w["ronin_court"]["court"]["shogun_person"]==successor,"Highest-supported living ruler succeeds dead shogun");
 w=initial;w["countries"][own]["prestige"]=100.;w["people"]["records"][ruler]["legitimacy"]=100.;w["ronin_court"]["court"]["sponsor"]=foreign;
 w["provinces"][home]["cores"].erase(own);auto before=w;check(!service::court_order(w,own,"depose").value("ok",false)&&w==before,"Deposition without core rejected atomically");
 w["provinces"][home]["cores"][own]={{"since_day",1}};const auto emperor=wc::systems::text(w["ronin_court"]["court"],"emperor");check(service::court_order(w,own,"depose").value("ok",false),"Kyoto owner with core may depose");
 check(!wc::people::alive(w["people"]["records"][emperor])&&w["ronin_court"]["court"]["sponsor"]==own&&w["countries"][own]["prestige"]==20.&&w["people"]["records"][ruler]["legitimacy"]==60.,"Deposition replaces emperor and charges both costs");
 check(w["military"]["relations"][md::pair(own,foreign)]["emperor_deposition"].contains(foreign),"Former sponsor receives directional decaying deposition memory");
 w=initial;auto effects=json::array({{{"kind","imperial_favor"},{"value",1},{"duration_months",24},{"text_en","Imperial favor"}}});
 check(wc::jp_effects::can_apply(w,own,effects,json::object(),0),"Court event can grant ruler favor");wc::jp_effects::apply(w,own,effects,json::object(),0,"fixture",1);
 check(w["people"]["records"][ruler]["modifiers"].contains("favor_of_the_emperor"),"Event favor is a tracked character modifier");
 w=initial;w["military"]["relations"][md::pair(own,foreign)]["status"]="peace";auto opinion=md::clan_opinion_view(w,foreign,own);bool rivalry=false;for(const auto& reason:opinion["reasons"])rivalry|=reason["label"]=="Shogunal rivalry"&&reason["value"]==-50;check(rivalry,"Nonallied shogun receives persistent -50 circumstance");
 w["military"]["relations"][md::pair(own,foreign)]["status"]="alliance";opinion=md::clan_opinion_view(w,foreign,own);rivalry=false;for(const auto& reason:opinion["reasons"])rivalry|=reason["label"]=="Shogunal rivalry";check(!rivalry,"Allies exempt from shogunal rivalry");
 int mercs=0,promises=0;std::string merc;
 for(const auto& [id,c]:w["ronin_court"]["companies"].items())if(wc::systems::text(c,"kind")=="mercenary"){++mercs;promises+=c.value("allows_promise",false);merc=id;}
 check(mercs==15&&promises==2,"Exactly fifteen opening mercenaries, two accept promises");
 for(const auto& c:w["ronin_court"]["companies"])if(wc::systems::text(c,"kind")=="mercenary"&&c.value("allows_promise",false))check(!service::owns(w,wc::systems::text(c,"origin")),"Promised companies have landless origins to restore");
 std::set<std::string> company_leaders;for(const auto& c:w["ronin_court"]["companies"])check(company_leaders.insert(wc::systems::text(c,"leader")).second,"Each company has a distinct commander");
 check(!service::pool_available(w,own,"mercenary")&&service::pool_available(w,own,"ronin")&&service::pool_available(w,"JMNG","mercenary")&&!service::pool_available(w,"JMNG","ronin"),"Pools obey regional holding gates");
 auto frontier=w;frontier["countries"]["PSUG"]["treasury"]=100000.;const auto frontier_pool=service::view(frontier,"PSUG");check(frontier_pool.value("mercenary_available",false)&&!frontier_pool.value("ronin_available",true),"Frontier realms expose the regional company gates");check(service::hire(frontier,"PSUG",merc,"gold").value("ok",false),"Frontier realm may hire eligible mercenaries through the shared command");
 w["countries"]["JMNG"]["treasury"]=100000.;auto hire=service::hire(w,"JMNG",merc,"gold");check(hire.value("ok",false),"Foreign realm hires from shared mercenary pool");
 check(w["military"]["armies"][hire["army_id"].get<std::string>()]["province"]==w["countries"]["JMNG"]["capital"],"Mercenaries muster at employer capital");auto once=w;check(!service::hire(w,"JM01",merc,"gold").value("ok",false)&&w==once,"One shared company cannot be hired twice");
 w=initial;w["countries"][own]["treasury"]=10000.;w["developer"]["reveal_map"]=true;wc::intelligence_update(w);check(!wc::actors::block(w,own,"assassinate_ruler",foreign).empty(),"Assassination requires substantial network");
 check(wc::actors::start(w,own,"build_spy_network",foreign).value("ok",false),"Network assignment uses shared actor API");check(w["countries"][own]["agent_summary"]["adventurer"]["available"]==0,"Network builder reserved");
 std::string task;for(const auto& [id,t]:w["actors"]["tasks"].items())if(wc::systems::text(t,"owner")==own&&wc::systems::text(t,"type")=="build_spy_network")task=id;
 for(int i=0;i<35;++i){w["day"]=int(wc::systems::num(w,"day"))+1;wc::actors::daily(w);}check(wc::systems::num(w["countries"][own]["spy_networks"],foreign)>1&&w["actors"]["tasks"].contains(task),"Network grows and remains assigned beyond nominal task days");
 const auto recalled=wc::actors::cancel(w,own,task);
 check(recalled.value("ok",false)&&w["countries"][own]["agent_summary"]["adventurer"]["available"]==1,"Recalling network releases actor and preserves progress");
 w["countries"][own]["spy_networks"][foreign]=65.;check(wc::actors::start(w,own,"assassinate_ruler",foreign).value("ok",false)&&w["countries"][own]["spy_networks"][foreign]==15.,"Assassination consumes fifty network points");
 w["date"]=wc::hud_monthly::date_at(w,w["day"].get<int>());wc::hud_monthly::initialize(w,"load");auto spy_envelope=envelope;spy_envelope["state"]=w;auto spy_input=in;spy_input["command"]="load";spy_input["save"]=spy_envelope;const auto spy_loaded=sim.request(spy_input);if(!spy_loaded.value("ok",false))std::cerr<<spy_loaded.dump()<<"\n";check(spy_loaded.value("ok",false),"Pending covert operation and network survive actual save/load");
 w=initial;w["countries"][own]["treasury"]=0.;std::string advisor;for(const auto& id:w["countries"][own]["court_people"])if(wc::actors::has(w["people"]["records"][id.get<std::string>()]["roles"],"advisor")){advisor=id;break;}
 before=w;check(!wc::actors::advisor(w,own,"employ",advisor).value("ok",false)&&w==before,"Advisor employment charges treasury and rejects poverty atomically");
 w["countries"][own]["treasury"]=1000.;check(wc::actors::advisor(w,own,"employ",advisor).value("ok",false)&&w["countries"][own]["treasury"]==975.,"Existing advisor employment costs money");
 auto first=wc::advisor_types::bonus(w["people"]["records"][advisor]);auto half=wc::advisor_types::bonus(w["people"]["records"][advisor],.5);check(first["income"].get<double>()==2*half["income"].get<double>(),"Duplicate specialty weight halves mechanical effect");
 check(wc::actors::advisor(w,own,"hire","","factor").value("ok",false),"New specialist advisor type recruitable");
 auto duplicate=w;duplicate["countries"][own]["employed_advisors"]=json::array();const auto family_income=wc::people::house::council(duplicate,own).income;
 for(int i=0;i<3;++i){const auto id=wc::people::create(duplicate,own,"Advisor fixture "+std::to_string(i),"advisor",1370,"Fixture");duplicate["people"]["records"][id]["advisor_trait"]="steward";duplicate["people"]["records"][id]["skills"]["administrative"]=6;duplicate["countries"][own]["employed_advisors"].push_back(id);}
 check(std::abs(wc::people::house::council(duplicate,own).income-family_income-7.*(1.+.5+1./3.))<1e-8,"Actual council uses diminishing returns for all three identical advisors");
 auto saved=sim.request({{"command","save"}});saved["state"]=w;auto input=in;input["command"]="load";input["save"]=saved;auto loaded=sim.request(input);if(!loaded.value("ok",false))std::cerr<<loaded.dump()<<"\n";check(loaded.value("ok",false),"New fields survive actual save/load");
 w=initial;auto legacy=w;legacy["ronin_court"].erase("mercenaries_initialized");for(auto it=legacy["ronin_court"]["companies"].begin();it!=legacy["ronin_court"]["companies"].end();)if(wc::systems::text(it.value(),"kind")=="mercenary")it=legacy["ronin_court"]["companies"].erase(it);else ++it;service::initialize(legacy);auto count=legacy["ronin_court"]["companies"].size();service::initialize(legacy);check(legacy["ronin_court"]["companies"].size()==count,"Optional pool initialization is once-only");
 std::cout<<"PASS "<<checks<<" focused v260 checks\n";return 0;
}catch(const std::exception& e){std::cerr<<"FAIL "<<e.what()<<" after "<<checks<<" checks\n";return 1;}
