#include "native_test_support.hpp"
static bool near(double a,double b){return std::abs(a-b)<1.e-8;}
int main()try {
 auto in=rules();in["command"]="start";in["map"]=read("data/scenarios/japan_1400/campaign_frontier.json");
 in["army_supplies"]=read("data/content/army_supplies.json");in["national_ideas"]=read("data/content/national_ideas_experimental.json");
 in["japan_technologies_json"]=read("data/content/japan_technologies.json").dump();
 wc::Simulation sim;auto start=sim.request(in);if(!start.value("ok",false))std::cerr<<start.dump()<<"\n";
 check(start.value("ok",false),"Expanded campaign starts");
 auto saved=sim.request({{"command","save"}});auto w=saved.at("state");
 bool clean=true,horses=false;std::string neutral;
 for(const auto& [id,p]:w["provinces"].items()) {
  if(p.value("resource",std::string{})!="saltpeter")clean=clean&&!p.contains("saltpeter_value");
  horses=horses||p.value("resource",std::string{})=="horses";
  if(wc::frontier_goods::land(p)&&p.value("owner",std::string{})=="Neutral")neutral=id;
 }
 check(clean,"Only primary Saltpeter provinces retain Saltpeter values");check(!horses,"Horses never appear as primary map goods");
 check(w["provinces"]["JPN-000995"]["resource"]=="coal"&&w["provinces"]["JPN-001071"]["resource"]=="coal","Taiyuan and Datong use Coal");
 auto odds=wc::frontier_goods::chances(w,w["provinces"][neutral]);double sum=0;for(const auto& chance:odds)sum+=chance.get<double>();
 check(near(sum,100.)&&odds["coal"]==10.&&odds["gold"]==.625&&odds["silver"]==.625&&!odds.contains("horses"),"Colonization: fixed 10 percent Coal, unchanged precious metals, no Horses");
 auto config=in["economy_rules"];wc::economy_japan_buildings(config);auto p=w["provinces"][w["countries"]["JASH"]["capital"].get<std::string>()];
 const auto cap=w["countries"]["JASH"]["capital"].get<std::string>();
 p["owner"]=p["controller"]="JASH";p["buildings"]={{"Mine",2},{"Nitrary",2},{"Pasture",2}};p["rural"]=10000;p["urban"]=10000;p["resource"]="wood";
 auto flow=wc::resource_supply::monthly(p,config);
 check(near(flow.iron,.02)&&near(flow.saltpeter,.02)&&near(flow.horses,.02),"Off-resource buildings supply exactly 0.01 per staffed level");
 p["resource"]="iron";check(near(wc::resource_supply::monthly(p,config).iron,2.42),"Iron deposit: 10 percent per Mine level plus meager output");
 p["resource"]="saltpeter";p["saltpeter_value"]=1.5;check(near(wc::resource_supply::monthly(p,config).saltpeter,1.82),"Saltpeter deposit uses Nitrary levels");
 p["resource"]="livestock";check(near(wc::resource_supply::monthly(p,config).horses,2.42),"Livestock base Horse supply grows with Pastures");
 p["resource"]="wood";p["rural"]=2000;check(near(wc::resource_supply::monthly(p,config).iron,.01),"Staffing reduces military extraction");
 p["controller"]="JMNG";flow=wc::resource_supply::monthly(p,config);check(near(flow.iron+flow.saltpeter+flow.horses,0),"Occupation stops owner supply extraction");
 p["controller"]="JASH";p["rural"]=290000;p["terrain"]="Plains";p["buildings"]=json::object();p["demographics"]["social_counts"]["Elite"]=4500;
 auto tiny=w;tiny["provinces"]={{cap,p}};tiny["countries"]["JASH"]["treasury"]=10000.;tiny["countries"]["JASH"]["technologies"]={"JP_IND_01","JP_IND_02","JP_AGR_01"};
 auto& site=tiny["provinces"][cap];
 check(wc::construction_check(tiny,config,cap,"Pasture","JASH",in["construction_rules"]).value("ok",false),"Pasture builds on Plains");
 site["terrain"]="Hills";check(!wc::construction_check(tiny,config,cap,"Pasture","JASH",in["construction_rules"]).value("ok",false),"Pasture rejects non-Plains terrain");
 for(const char* terrain:{"Tundra","Savanna","Savannah"}){site["terrain"]=terrain;check(!wc::construction_check(tiny,config,cap,"Nitrary","JASH",in["construction_rules"]).value("ok",false),"Nitrary rejects frozen and savanna sites");}
 site["terrain"]="Plains";check(wc::construction_check(tiny,config,cap,"Nitrary","JASH",in["construction_rules"]).value("ok",false),"Nitrary allowed at suitable site");
 site["buildings"]["Armory"]=1;
 auto previews=wc::construction_previews(tiny,config,site,cap,"JASH",in["construction_rules"]);
 check(!previews["Armory"]["visible"].get<bool>()&&!previews["Armory"]["can_build"].get<bool>(),"Unresearched building stays hidden even when a level exists");
 tiny["countries"]["JASH"]["technologies"].push_back("JP_IND_04");previews=wc::construction_previews(tiny,config,site,cap,"JASH",in["construction_rules"]);
 check(previews["Armory"]["visible"].get<bool>(),"Correct research reveals building");
 check(previews["Agricultural Office"]["development_type"]=="Agriculture","Construction preview reports actual local development track");
 site["buildings"]={{"Agricultural Office",1},{"Commercial Office",1},{"Public Works Office",1}};site["development"]={{"Agriculture",3},{"Commerce",3},{"Infrastructure",3}};
 check(near(wc::province_economy(site,config)["operating"],1.35),"Three offices each cost 0.05 times total development");
 wc::province_ram::pack(site);check(near(wc::workforce_available(site,"elite"),4500),"Packed Elite census supports construction and office output");
 bool bonuses=true;for(const char* kind:{"Agriculture","Commerce","Infrastructure"})bonuses=bonuses&&near(wc::development_office_bonus(site,kind),.5);
 check(bonuses,"All three matching local development bonuses work with packed provinces");
 auto second=site;second["buildings"]=json::object();check(near(wc::development_office_bonus(second,"Agriculture"),0),"Office effects do not spill into another province");
 site["development_progress"]=json::object();tiny["countries"]["JASH"]["budget"]["development"]=50;wc::monthly_society(tiny,"JASH");
 auto progress=site["development_progress"];wc::province_ram::unpack_numbers(progress,wc::province_ram::progress_keys);
 check(near(progress["Agriculture"],(.018+50*.00055)*2.2*1.5),"Actual packed monthly society applies local office bonus");
 wc::CountyAccounts accounts;auto observe=[&]{accounts.begin(config);accounts.observe(cap,site,"kyoto","test_area",config,json::object());return accounts.view("JASH")["test_area"]["upkeep"].get<double>();};
 auto before=observe();site["development"]["Infrastructure"]=4;auto after=observe();check(near(after-before,.15),"Live account cache reprices all office upkeep when total development grows");
 site["buildings"]={{"Mine",1}};site["resource"]="wood";auto goods=wc::local_production::view(site,config,json::object());bool iron_row=false;for(const auto& row:goods)if(row["good"]=="iron"&&row["unit"]=="supply/month")iron_row=near(row["amount"],.01);check(iron_row,"Goods panel shares actual supply formulas");
 auto old=w;old["provinces"][cap]["saltpeter_value"]=99.;old["countries"]["JASH"]["weapon_horses"]=7.;wc::army_supplies::initialize(old,in["army_supplies"]);check(!old["provinces"][cap].contains("saltpeter_value")&&old["countries"]["JASH"]["weapon_horses"]==7.,"Loaded legacy trace removed while horse reserve preserved");
 auto month=tiny;month["provinces"][cap]["buildings"]={{"Pasture",1}};month["provinces"][cap]["resource"]="livestock";month.erase("weapons_last_month");month["countries"]["JASH"]["weapon_horses"]=0.;wc::army_supplies::monthly(month,config);double horses_stock=month["countries"]["JASH"]["weapon_horses"];wc::army_supplies::monthly(month,config);check(near(horses_stock,2.21)&&month["countries"]["JASH"]["weapon_horses"]==horses_stock,"Monthly Horse storage is credited once");
 auto restore=in;restore["command"]="load";restore["save"]=saved;check(sim.request(restore).value("ok",false),"Current save reloads with additive supply rules");
 std::cout<<checks<<" v299 focused native checks passed\n";return 0;
}catch(const std::exception& e){std::cerr<<"FAIL after "<<checks<<": "<<e.what()<<"\n";return 1;}
