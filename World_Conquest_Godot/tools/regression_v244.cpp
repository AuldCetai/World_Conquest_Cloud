#include "native_test_support.hpp"
bool near(double a,double b){return std::abs(a-b)<.00001;}
int main() try {
    auto config=rules();config["command"]="start";wc::Simulation sim;check(sim.request(config).at("ok"),"campaign starts with new rules");
    auto world=sim.request({{"command","save"}}).at("state");const auto sr=read("data/content/world_systems.json");
    check(sim.request({{"command","ping"}}).at("port_revision")>=244,"native revision");
    check(world["world_systems"]["weather_month"]==1,"initial weather recorded for January");
    bool valid=true;for(const auto& p:world["provinces"]){const auto& allowed=sr["climates"][p.at("climate").get<std::string>()];valid&=std::find(allowed.begin(),allowed.end(),p["weather_index"])!=allowed.end();}
    check(valid,"all locations receive climate-constrained initial weather");
    check(wc::systems::season(30,1)=="Winter"&&wc::systems::season(-30,1)=="Summer","hemisphere seasons reversed");
    auto weather=json{{"id","world_1400"},{"day",1},{"world_systems_rules",sr},{"world_systems",{{"version",1},{"rng",244}}},{"provinces",{{"desert",{{"terrain","Desert"},{"vegetation","None"},{"latitude",25},{"y",500}}},{"cold",{{"terrain","Plains"},{"climate","Continental"},{"latitude",55},{"y",300}}}}}};
    wc::systems::weather_month(weather,1,1,true);check(weather["provinces"]["desert"]["climate"]=="Hot desert","desert climate inferred");
    auto before=weather;wc::systems::weather_month(weather,1,1);check(weather==before,"same-month weather is idempotent and consumes no RNG");
    int adjacent=0,distant=0,extreme=0;bool desert_valid=true;
    for(int sample=2;sample<=5001;++sample){weather["provinces"]["cold"]["weather_index"]=0;wc::systems::weather_month(weather,sample,1);int next=weather["provinces"]["cold"]["weather_index"];if(next<=1)++adjacent;else ++distant;if(next==7)++extreme;desert_valid&=weather["provinces"]["desert"]["weather_index"].get<int>()>=4;}
    check(desert_valid,"hot desert never receives frost or snow across5000 updates");
    check(adjacent>distant*4&&extreme>0&&extreme<25,"gradual transitions dominate; extreme jumps are rare, possible and seeded");
    auto resume=weather;wc::systems::weather_month(weather,5002,2);wc::systems::weather_month(resume,5002,2);check(weather==resume,"saved weather RNG reproduces the next update");
    auto faith=json{{"id","world_1400"},{"day",1},{"countries",{{"A",{{"primary_religion","Catholic Christianity"},{"estates",config["nation_rules"]["estates"]},{"foreign_estates",json::object()}}}}},{"provinces",{
        {"mixed",{{"owner","A"},{"habitable",true},{"urban",0},{"rural",1000},{"demographics",{{"religions",{{"Catholic Christianity",50},{"Eastern Orthodox Christianity",30},{"Sunni Islam",20}}}}}}},
        {"majority",{{"owner","A"},{"habitable",true},{"urban",0},{"rural",3000},{"demographics",{{"religions",{{"Catholic Christianity",100}}}}}}},
        {"neutral",{{"owner","Neutral"},{"habitable",true},{"rural",10000},{"demographics",{{"religions",{{"Sunni Islam",100}}}}}}}}}};
    wc::systems::initialize(faith,sr);wc::systems::refresh_religion(faith);
    check(near(faith["countries"]["A"]["religious_unity"],87.5),"unity weighted by people, not province count/development");
    check(faith["countries"]["A"]["heretic_tolerance"]==-5,"starting intolerance -5");
    check(faith["provinces"]["mixed"]["religious_unrest"].get<double>()>faith["provinces"]["majority"]["religious_unrest"].get<double>(),"wrong-faith shares add local unrest");
    check(faith["provinces"]["mixed"]["religious_supply"].get<double>()<1&&faith["countries"]["A"]["effective_authority"].get<double>()<100,"disunity reduces supply and base Authority");
    check(faith["provinces"]["neutral"]["religious_unrest"]==0.,"neutral provinces exempt from religious unrest");
    faith["countries"]["A"]["heretic_tolerance"]=5;faith["countries"]["A"]["heathen_tolerance"]=5;wc::systems::refresh_religion(faith);
    check(near(faith["provinces"]["mixed"]["religious_unrest"],0),"+5 tolerance removes religious unrest");
    auto& country=faith["countries"]["A"];country["prestige"]=90.;country["infamy"]=90.;wc::systems::reputation(faith,"A",50,50);
    check(country["prestige"]==100.&&country["infamy"]==140.,"prestige capped and flat infamy uncapped since v249");wc::systems::reputation(faith,"A",-500,-500);check(country["prestige"]==-100.&&country["infamy"]==0.,"reputation lower clamps");
    country["prestige"]=10.;const auto standing=wc::systems::diplomatic_modifier(faith,"A");country["infamy"]=80.;check(wc::systems::diplomatic_modifier(faith,"A")<standing,"infamy worsens diplomatic standing");
    country["treasury"]=500.;country["prestige"]=100.;
    check(wc::systems::estate_action(faith,"A","","diet").at("ok"),"diet spends gold and prestige");
    auto stable=faith;check(!wc::systems::estate_action(faith,"A","","diet").at("ok")&&faith==stable,"diet cooldown is transactional");
    check(country["estates"]["nobility"]["embellishment"]==13.,"diet changes embellishment");
    check(wc::systems::estate_action(faith,"A","estates:nobility","audit").at("ok"),"estate audit available");
    check(country["estates"]["nobility"]["embellishment"]==0.,"audit floors embellishment");
    wc::systems::settle_estates(faith,"A",{{"estate_diversion",20}});double wealth=0;for(const auto& e:country["estates"])wealth+=wc::systems::num(e,"wealth");check(near(wealth,20),"diverted income conserved in estate wealth");
    country["estates"]["nobility"]["wealth"]=350.;country["estates"]["nobility"]["loyalty"]=10.;const int rebels=wc::systems::rebel_regiments(country,3);check(rebels==6&&near(country["estates"]["nobility"]["wealth"],50),"disloyal wealth finances and pays for extra rebels");
    country["heretic_tolerance"]=-5;country["heathen_tolerance"]=-5;
    check(wc::systems::religious_policy(faith,"A","toleration_edict").at("ok"),"religious law uses shared validated action");
    check(country["religious_modifiers"]["toleration_edict"]["source"]=="law","policy source persisted");stable=faith;
    check(!wc::systems::religious_policy(faith,"A","toleration_edict").at("ok")&&faith==stable,"duplicate permanent policy cannot farm modifiers");
    wc::campaign_events::apply(country,{{"heretic_tolerance",3},{"tolerance_days",2}},json::object(),1);wc::systems::refresh_if_needed(faith);
    check(country["effective_heretic_tolerance"]==0.,"temporary event tolerance combines with law");faith["day"]=3;wc::systems::refresh_if_needed(faith);check(country["effective_heretic_tolerance"]==-3.,"temporary tolerance expires on its exact day");
    auto army_world=world;const auto cap=wc::military_detail::capital(army_world,"JASH");const auto army=wc::military_detail::create(army_world,"JASH",cap,"infantry");std::string target;
    for(const auto& n:army_world["provinces"][cap]["neighbors"])if(!army_world["provinces"][n.get<std::string>()].value("water",false)){target=n;break;}
    auto& origin=army_world["provinces"][cap];auto& dest=army_world["provinces"][target];origin["weather_effects"]={{"movement",1},{"production",1}};dest["weather_effects"]=origin["weather_effects"];
    const auto normal=wc::military_detail::travel_days(army_world,army_world["military"]["armies"][army],cap,target);origin["weather_effects"]["movement"]=1.65;dest["weather_effects"]["movement"]=1.65;
    check(wc::military_detail::travel_days(army_world,army_world["military"]["armies"][army],cap,target)>normal,"weather changes duration using both endpoints");
    auto production=origin;production["weather_effects"]["production"]=1.;const auto good=wc::province_economy(production,config["economy_rules"])["gross"].get<double>();production["weather_effects"]["production"]=.65;
    check(wc::province_economy(production,config["economy_rules"])["gross"].get<double>()<good,"weather reduces actual economic output");
    auto ai=world;auto& npc=ai["countries"]["JHOS"];npc["treasury"]=1000.;npc["prestige"]=100.;
    wc::ai_country_month(ai,config["nation_rules"],config["content_rules"],config["economy_rules"],"JHOS",2);
    check(!npc["technologies"].empty(),"AI researches through shared command");check(npc["governance"]=="merchant_republic","AI considers government");
    check(ai["ai_capabilities"]["decisions"]["JHOS"].contains("budget")&&ai["ai_capabilities"]["decisions"]["JHOS"].contains("development"),"AI tracks actual policy decisions");stable=ai;
    wc::ai_country_month(ai,config["nation_rules"],config["content_rules"],config["economy_rules"],"JHOS",2);check(ai==stable,"AI monthly receipt prevents duplicate purchases");
    wc::ai_country_month(ai,config["nation_rules"],config["content_rules"],config["economy_rules"],"JASH",2);check(ai==stable,"AI never changes the player country");
    ai["events"]["pending"]=json::array({{{"type","ai_diplomacy"},{"sender","JHOS"},{"action","alliance"}}});
    auto declined=ai;check(wc::ai_diplomatic_answer(declined,0).at("ok")&&wc::military_detail::str(wc::military_detail::relation(declined,"JASH","JHOS"),"status")!="alliance","player may decline AI proposal");
    check(wc::ai_diplomatic_answer(ai,1).at("ok")&&wc::military_detail::str(wc::military_detail::relation(ai,"JASH","JHOS"),"status")=="alliance","player acceptance deterministically applies agreement");
    auto battle=world;const auto defender=wc::military_detail::create(battle,"JHOS",cap,"infantry",5);const auto attacker=wc::military_detail::create(battle,"JASH",cap,"infantry",5);
    battle["military"]["relations"][wc::military_detail::pair("JASH","JHOS")]["status"]="war";
    battle["provinces"][cap]["weather_effects"]={{"battle",1.}};auto harsh=battle;harsh["provinces"][cap]["weather_effects"]["battle"]=.5;
    wc::military_detail::fight(battle,cap,{attacker,defender});wc::military_detail::fight(harsh,cap,{attacker,defender});
    check(wc::military_detail::men(harsh["military"]["armies"][attacker])>wc::military_detail::men(battle["military"]["armies"][attacker]),"weather changes real battle casualties with identical RNG");
    auto attrition=world;const auto visiting=wc::military_detail::create(attrition,"JHOS",cap,"infantry");attrition["provinces"][cap]["weather_effects"]={{"attrition",.004},{"supply",1.}};auto mild=attrition;mild["provinces"][cap]["weather_effects"]["attrition"]=0.;
    wc::military_detail::attrition(attrition);wc::military_detail::attrition(mild);
    check(wc::military_detail::real(attrition["military"]["armies"][visiting],"last_attrition_rate")>wc::military_detail::real(mild["military"]["armies"][visiting],"last_attrition_rate"),"weather raises actual field attrition");
    const auto home=wc::military_detail::create(attrition,"JASH",cap,"infantry");wc::military_detail::attrition(attrition);check(attrition["military"]["armies"][home]["last_attrition_rate"]==0.,"owned province attrition exemption remains");
    auto views=world;views["countries"]["JHOS"]["infamy"]=100.;check(wc::military_detail::opinion(views,"JASH","JHOS")==wc::military_detail::opinion(world,"JASH","JHOS")-60,"infamy changes other nations view of target");
    auto invalid=world;invalid["world_systems"]["rng"]="bad";bool rejected=false;try{wc::systems::initialize(invalid,sr);}catch(const std::exception&){rejected=true;}check(rejected,"malformed saved RNG is rejected");
    invalid=world;invalid["countries"]["JASH"]["religious_modifiers"]=json::array();rejected=false;try{wc::systems::initialize(invalid,sr);}catch(const std::exception&){rejected=true;}check(rejected,"malformed saved religious modifiers are rejected");
    auto nomadic=world["countries"]["JASH"];nomadic["nomadic"]=true;check(!wc::systems::active(nomadic,"estates","crown",json::object())&&wc::systems::active(nomadic,"estates","clansmen",json::object())&&!wc::systems::active(nomadic,"foreign_estates","foreign",{{"culture","Test"}}),"nomadic estate exclusivity preserved");
    std::set<int> review_days;bool calendar_valid=true;for(const auto& tag:world["countries"].items()){int d=wc::ai_review_day(tag.key());calendar_valid&=d>=1&&d<=28;review_days.insert(d);}check(calendar_valid,"AI scheduler days valid in every month");
    check(review_days.size()>10,"AI reviews spread across calendar days instead of tag prefixes");
    auto ready=world,wrapped=world;wc::nation_toggle_privilege_ready(ready,config["nation_rules"],"JASH","nobility","unknown");wc::nation_toggle_privilege(wrapped,config["nation_rules"],"JASH","nobility","unknown");check(ready==wrapped,"ready action preserves wrapper validation and effects");
    auto deferred=faith;deferred["countries"]["A"]["prestige"]=100.;deferred["countries"]["A"]["treasury"]=1000.;wc::systems::religious_policy(deferred,"A","freedom_of_conscience",false);check(deferred["countries"]["A"]["religious_dirty"].get<bool>(),"deferred AI religious policies invalidate cached effects");wc::systems::refresh_if_needed(deferred);check(deferred["countries"]["A"]["effective_heretic_tolerance"]==0.,"deferred policy affects the same day's religion refresh");
    auto load=rules();load["command"]="load";load["save"]={{"format","world-conquest-godot-1"},{"state",world}};check(sim.request(load).at("ok"),"new state loads without resetting economy or weather");
    check(sim.request({{"command","save"}})["state"]["world_systems"]["rng"]==world["world_systems"]["rng"],"saved RNG preserved");
    load["save"]["state"]=ai;check(sim.request(load).at("ok"),"AI planning state round-trips through campaign loader");check(sim.request({{"command","save"}})["state"]["ai_capabilities"]==ai["ai_capabilities"],"load preserves AI review receipts and decision counts");
    invalid=world;invalid["ai_capabilities"]={{"version",1},{"months",json::array()}};rejected=false;try{wc::systems::initialize(invalid,sr);}catch(const std::exception&){rejected=true;}check(rejected,"malformed saved AI receipts are rejected before simulation");
    auto legacy=world;legacy.erase("world_systems");legacy.erase("world_systems_rules");for(auto& c:legacy["countries"])for(const auto key:{"prestige","infamy","heretic_tolerance","heathen_tolerance"})c.erase(key);
    for(auto& p:legacy["provinces"])for(const auto key:{"latitude","climate","season","weather_index","weather","weather_effects","religious_unrest","religious_supply"})p.erase(key);
    for(auto& c:legacy["countries"])for(const auto group:{"estates","foreign_estates"})for(auto& e:c[group]){e.erase("wealth");e.erase("embellishment");}
    load["save"]["state"]=legacy;check(sim.request(load).at("ok"),"legacy format accepts explicit additive upgrade");
    auto upgraded=sim.request({{"command","save"}})["state"];check(upgraded["provinces"].size()==world["provinces"].size()&&upgraded["countries"]["JASH"]["prestige"]==10.,"legacy upgrade preserves locations and initializes currency once");
    std::cout<<"PASS "<<checks<<" focused v244 native assertions (5000 climate iterations included)\n";return 0;
}catch(const std::exception& e){std::cerr<<"FAIL after "<<checks<<": "<<e.what()<<'\n';return 1;}
