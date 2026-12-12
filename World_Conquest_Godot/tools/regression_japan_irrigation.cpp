// Standalone C++20 regression. Run from the game directory.
#include "native_test_support.hpp"
#include <cmath>

static json campaign(const json& cfg) {
    json w={{"id","japan_1400"},{"day",1},{"player_tag","A"}};
    w["countries"]["A"]={{"treasury",5000},{"capital","A1"},{"last_economy_report",{{"net",18}}}};
    w["provinces"]["A1"]={{"owner","A"},{"market","A"},{"controller","A"},{"habitable",true},{"terrain","Plains"},
        {"urban",3000},{"rural",21000},{"buildings",{{"Farm",21}}},{"development",{{"Agriculture",1}}}};
    w["market_centres"]["A"]="A1";
    wc::seed_economy(w,cfg);
    return w;
}

static bool rejected(const json& w,const json& cfg){
    try {wc::validate_economy_state(w,cfg);}
    catch(const std::invalid_argument&){return true;}
    return false;
}

static void campaign_round_trip(){
    auto input=rules();
    const auto plans=read("data/scenarios/japan_1400/irrigation.json");
    for(const auto& [id,plan]:plans.at("sites").items()){
        check(plan.at("capacity")==plan.at("fields").size(),"Map must have a plot for every field level");
        input["japan_irrigation"][id]=plan.at("capacity");
    }
    input["command"]="start";
    wc::Simulation game;
    check(game.request(input).at("ok"),"Real Japan starts with waterworks");
    auto save=game.request({{"command","save"}});
    auto& w=save.at("state");
    auto& ps=w.at("provinces");
    std::string site;
    for(const auto& [id,cap]:input.at("japan_irrigation").items()){
        const auto& p=ps.at(id);
        check(p.at("jp_irrigation_limit")==cap,"Native catalog matches surveyed capacity");
        if(site.empty() && p.at("owner")=="JASH" && p.at("buildings").value("Farm",0)>0)site=id;
    }
    check(!site.empty(),"Playable Japanese survey site");
    auto& p=ps.at(site);
    p["jp_irrigation_limit"]=64;
    p["buildings"]["River Dam"]=1;
    w["countries"]["JASH"]["treasury"]=5000;
    input["command"]="load";
    input["save_json"]=save.dump();
    check(game.request(input).at("ok"),"Load a funded clan with an existing dam");
    const auto view=game.request({{"command","inspect"},{"province",site},{"building_previews",true}})
        .at("building_previews").at("Irrigated Rice");
    check(view.at("irrigation_limit")==input.at("japan_irrigation").at(site),"Load ignores an invented limit");
    json order={{"command","build"},{"province",site},{"building","Irrigated Rice"}};
    if(view.at("converts_farm"))check(!game.request(order).at("ok"),"Native command requires informed consent");
    order["convert_farm"]=true;
    check(game.request(order).at("ok"),"Native campaign command starts rice");
    input["save_json"]=game.request({{"command","save"}}).dump();
    check(game.request(input).at("ok"),"Campaign restores active rice job");
    check(!game.request({{"command","remove_building"},{"province",site},{"building","River Dam"}}).at("ok"),
          "Restored rice protects dam");
    input["japan_irrigation"].erase(site);
    bool refused=false;
    try{refused=!game.request(input).at("ok");}
    catch(const std::invalid_argument&){refused=true;}
    check(refused,"Cannot restore an unsurveyed dam by editing the saved limit");
}

int main() try {
    auto cfg=read("data/content/trade_type_1.json");
    wc::economy_japan_buildings(cfg);
    const auto clock=read("data/content/construction.json");
    auto w=campaign(cfg);
    auto& p=w.at("provinces").at("A1");
    auto& levels=p.at("buildings");
    auto& country=w.at("countries").at("A");
    const std::string dam="River Dam",rice="Irrigated Rice";
    int day=1;
    auto build=[&](const std::string& kind,bool consent=false){
        return wc::construction_start_ready(w,cfg,"A1",kind,"A",day,clock,consent);
    };
    auto remove=[&](const std::string& kind){return wc::construction_remove_level(w,"A1",kind,"A").at("ok").get<bool>();};
    auto offer=[&](const std::string& kind){return wc::construction_previews(w,cfg,p,"A1","A",clock).at(kind);};
    auto advance=[&](int days){
        for(int i=0;i<days;++i)wc::construction_advance(w,cfg,++day);
        w["day"]=day;
    };

    check(!build(dam).at("ok") && !build(rice,true).at("ok"),"No irrigation outside surveyed rivers");
    p["jp_irrigation_limit"]=2;
    check(!build(rice,true).at("ok"),"Requires finished dam");
    w["id"]="world_1400";
    check(!build(dam).at("ok"),"Japan only");
    w["id"]="japan_1400";
    const auto initial=wc::jp_population::inspect(w,p,{});

    check(offer(dam).at("irrigation_limit")==2 && offer(dam).at("workers")==0 && offer(dam).at("net")==-1.25,"Dam preview");
    check(build(dam).at("ok") && country.at("treasury")==4100 && !build(dam).at("ok"),"One dam and one payment");
    advance(449);
    check(!build(rice,true).at("ok"),"Cannot reserve fields before the dam is complete");
    advance(1);
    check(levels.at(dam)==1 && !build(dam).at("ok"),"One dam per surveyed site");
    check(wc::jp_population::inspect(w,p,{}).capacity==initial.capacity,"Dam alone supplies no rice");
    const auto quote=offer(rice);
    check(quote.at("can_build") && quote.at("max_level")==2 && quote.at("converts_farm") &&
          quote.at("food")==3 && quote.at("food_capacity")==1860 && quote.at("workers")==300,"Conversion preview");
    check(!build(rice).at("ok") && country.at("treasury")==4100,"Conversion requires confirmation");
    const auto before=wc::province_economy(p,cfg);
    check(build(rice,true).at("ok") && country.at("treasury")==4030,"Confirmed conversion");
    check(!remove(dam) && !build(rice,true).at("ok"),"Pending rice protects dam and prevents duplicate orders");
    check(wc::economy_food_allowance(w,"A")==21 && wc::free_workers(w,cfg,"A1","rural")==0,"Farm stays productive during conversion");
    wc::japan_record_vacancies(w,cfg,"A1");
    check(!p.contains("jp_vacancies"),"No second workforce charged");
    wc::validate_economy_state(json::parse(w.dump()),cfg);
    auto copy=w;
    copy["provinces"]["A1"]["buildings"]["Farm"]=1;
    check(!wc::construction_remove_level(copy,"A1","Farm","A").at("ok"),"Final farm reserved for conversion");
    copy["provinces"]["A1"]["buildings"]["Farm"]=0;
    check(rejected(copy,cfg),"Reject missing conversion source");
    copy=w;
    copy["provinces"]["A1"]["owner"]="B";
    wc::construction_advance(copy,cfg,day+1);
    check(copy.at("building_projects").empty() && copy.at("provinces").at("A1").at("buildings").at("Farm")==21,
          "Conquest cancels the job without losing the source farm");
    p["controller"]="B";
    advance(25);
    p["controller"]="A";
    advance(74);
    check(levels.at("Farm")==21 && !levels.contains(rice),"Occupation pauses work");
    advance(1);
    check(levels.at("Farm")==20 && levels.at(rice)==1 && wc::free_workers(w,cfg,"A1","rural")==700,"One farm converted on completion");
    const auto after=wc::province_economy(p,cfg);
    check(std::abs(after.at("net").get<double>()-before.at("net").get<double>()-quote.at("net").get<double>())<1.e-7,"Actual income matches preview");
    const auto census=wc::jp_population::inspect(w,p,{});
    check(census.capacity==initial.capacity+1860 && census.rate>initial.rate && census.natural>initial.natural,"Food increases growth");
    check(wc::economy_food_allowance(w,"A")==24 && wc::military_detail::CapitalScope(w).view().daily_provisions.at("A")==24,
          "Shared national provisions");
    check(!remove(dam),"Built rice protects the dam");
    country["jp_tech_effects"]["agriculture_output_pct"]=20.;
    check(!offer(rice).at("converts_farm") && offer(rice).at("food_capacity")==2976 && offer(rice).at("food")==4,
          "Free workers allow expansion and agricultural technology improves yield");
    check(build(rice,true).at("ok") && wc::free_workers(w,cfg,"A1","rural")==400,"Ordinary labor reservation");
    copy=w;
    copy["provinces"]["A1"]["jp_irrigation_limit"]=1;
    check(rejected(copy,cfg),"Pending field counts against site limit");
    wc::validate_economy_state(json::parse(w.dump()),cfg);
    advance(75);
    check(levels.at("Farm")==20 && levels.at(rice)==2 && !build(rice,true).at("ok"),"No unnecessary conversion and cap enforced");
    check(!offer(rice).at("can_build") && !offer(rice).at("reason").empty(),"Limit explained");
    copy=w;
    copy["provinces"]["A1"]["buildings"].erase(dam);
    check(rejected(copy,cfg),"Invalid saved rice without dam");
    copy=w;
    copy["provinces"]["A1"].erase("jp_irrigation_limit");
    check(rejected(copy,cfg),"Reject irrigation away from surveyed sites");
    copy=w;
    copy["provinces"]["A1"]["rural"]=10300;
    wc::japan_record_vacancies(copy,cfg,"A1");
    check(wc::economy_food_allowance(copy,"A")==24,"Vacancies reduce rice yield");
    check(remove(rice) && remove(rice) && remove(dam),"Fields can be removed before demolishing dam");
    wc::validate_economy_state(w,cfg);

    auto ai=campaign(cfg);
    ai["provinces"]["A1"]["jp_irrigation_limit"]=12;
    ai["provinces"]["A1"]["buildings"]["Barracks"]=1;
    wc::economy_ai_build_ready(ai,cfg,"A",1,2,clock);
    check(ai.at("building_projects").at("A1").contains(dam),"Prosperous AI funds a dam");
    for(int i=2;i<=451;++i)wc::construction_advance(ai,cfg,i);
    wc::economy_ai_build_ready(ai,cfg,"A",451,17,clock);
    check(ai.at("building_projects").at("A1").at(rice).at("converts_farm"),"AI uses existing farms to staff rice");
    campaign_round_trip();
    std::cout<<"Japan irrigation: "<<checks<<" checks passed\n";
    return 0;
} catch(const std::exception& e) {
    std::cerr<<e.what()<<'\n';
    return 1;
}
