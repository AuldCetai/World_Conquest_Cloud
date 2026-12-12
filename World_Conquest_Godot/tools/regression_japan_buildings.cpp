// Standalone C++20 regression. Run from the game directory.
#include "native_test_support.hpp"
#include <cmath>
using std::string;
namespace ed=wc::economy_detail;

static void require(bool ok,const string& label) {check(ok,label.c_str());}
static void close_to(double actual,double expected,const string& label){
    require(std::abs(actual-expected)<1e-8,label+" got "+std::to_string(actual)+" expected "+std::to_string(expected));
}

static json world(const json& rules) {
    json w={{"id","japan_1400"},{"day",1},{"player_tag","A"}};
    for(const string tag:{"A","B"}){
        const auto id=tag+"1";
        w["countries"][tag]={{"name",tag},{"treasury",5000.},{"capital",id}};
        w["provinces"][id]={{"owner",tag},{"market",tag},{"controller",tag},{"terrain","Plains"},{"habitable",true},
            {"x",tag=="A"?1:12},{"y",1},{"urban",3000},{"rural",25000},{"resource","iron"},{"vegetation","Forest"},
            {"climate","Temperate"},{"development",{{"Agriculture",3},{"Infrastructure",1},{"Commerce",2}}},
            {"buildings",{{"Farm",21},{"Smithy",10}}}};
        w["market_centres"][tag]=id;
    }
    wc::seed_economy(w,rules);
    return w;
}

static void catalogue(const json& rules,const json& clock) {
    const auto base=world(rules);
    const auto& catalog=rules.at("buildings");
    check(catalog.size()==38,"Exactly 38 buildings");
    std::map<string,int> group_sizes;
    for(const auto& [id,spec]:catalog.items()) {
        ++group_sizes[spec.at("group").get<string>()];
        auto w=base;
        auto& p=w["provinces"]["A1"];
        if(id=="Wineyard")p["resource"]="fruit";
        if(id=="River Dam" || id=="Irrigated Rice")p["jp_irrigation_limit"]=12;
        if(id=="Irrigated Rice")p["buildings"]["River Dam"]=1;
        const auto quotes=wc::construction_previews(w,rules,p,"A1","A",clock);
        const auto& offer=quotes.at(id);
        require(offer.at("can_build"),id+" should be buildable at a suitable site: "+offer.at("reason").get<string>());
        require(offer.at("group")==spec.at("group") && offer.at("max_level")==spec.value("max_level",id=="Irrigated Rice"?12:0),id+" tooltip limits");
        require(offer.at("days")==clock.at("buildings").at(id),id+" authored duration");
        const auto before=wc::province_economy(p,rules);
        const auto started=wc::construction_start_ready(w,rules,"A1",id,"A",1,clock);
        require(started.at("ok") && started.at("cost")==offer.at("cost"),id+" quoted charge");
        close_to(w.at("countries").at("A").at("treasury"),5000.-ed::num(offer,"cost"),id+" payment");
        wc::validate_economy_state(json::parse(w.dump()),rules);
        const int finish=1+ed::integer(offer,"days");
        for(int i=2;i<=finish;++i)wc::construction_advance(w,rules,i);
        require(p.at("buildings").at(id)==offer.at("level"),id+" delivered");
        const auto after=wc::province_economy(p,rules);
        close_to(ed::num(after,"net")-ed::num(before,"net"),offer.at("net"),id+" net preview");
        close_to(ed::num(after,"army_capacity")-ed::num(before,"army_capacity"),offer.at("army_capacity"),id+" capacity preview");
        wc::validate_economy_state(json::parse(w.dump()),rules);
        wc::economy_snapshot(w,rules);
    }
    check(group_sizes==std::map<string,int>{{"economy",14},{"trade",6},{"military",10},{"research",4},{"admin",4}},
        "Building distribution");
    const auto previews=wc::construction_previews(base,rules,base.at("provinces").at("A1"),"A1","A",clock);
    for(const auto& [id,capacity]:std::map<string,int>{{"Barracks",200},{"Training Ground",300},{"Stable",100},
        {"Archery School",100},{"Yari School",200},{"Armory",300},{"Fort",400},{"Military Academy",400},
        {"Gunsmith",200},{"Cannon Foundry",100}})
        require(previews.at(id).at("army_capacity")==capacity && previews.at(id).at("workers")==0,id+" usable without free workers");
    check(previews.at("Temple School").at("research_points")==2 && previews.at("Library").at("research_points")==3 &&
        previews.at("Printing House").at("research_points")==5,"Monthly school research");
    check(previews.at("Academy").at("research_bonus_pct")==10 && previews.at("Academy").at("cost")==1200 &&
        previews.at("Academy").at("upkeep")==5,"Original Academy retained");
    check(previews.at("Harbor").at("goods").size()==2 && previews.at("Harbor").at("cost")==110,"Original Harbor retained");
}

static void siting_and_prices(const json& rules,const json& clock) {
    auto w=world(rules);
    auto& p=w["provinces"]["A1"];
    auto& c=w["countries"]["A"];
    auto quote=[&](const string& id){return wc::construction_check(w,rules,"A1",id,"A",clock);};
    const auto output=wc::province_economy(p,rules);
    close_to(output.at("gross"),5.2,"Starting farms and smithies unchanged");
    close_to(quote("Farm").at("cost"),61.5,"21 existing farms");
    close_to(quote("Smithy").at("cost"),120.,"10 existing smithies");
    c["jp_tech_effects"]={{"farm_build_cost_pct",-15},{"building_cost_pct",-5}};
    c["inflation"]=10.;
    close_to(quote("Farm").at("cost"),54.12,"Level ramp, additive discounts, then inflation");
    wc::construction_start_ready(w,rules,"A1","Farm","A",1,clock);
    const auto preview=wc::construction_previews(w,rules,p,"A1","A",clock).at("Farm");
    check(!preview.at("can_build") && preview.at("queued")==1 && preview.at("level")==23,"Pending levels count once");
    close_to(preview.at("cost"),55.44,"Pending level affects next price");
    p["resource"]="wood";p["vegetation"]="Grassland";
    check(!quote("Mine").at("ok") && !quote("Wineyard").at("ok") && !quote("Lumber Camp").at("ok"),"Local terrain and resource restrictions");
    p["resource"]="fruit";p["climate"]="Polar";
    check(!quote("Wineyard").at("ok"),"Climate restriction");
    p["buildings"]["Market"]=3;
    check(!quote("Market").at("ok"),"Market limit");
    p["buildings"]["Market"]=9;
    wc::validate_economy_state(w,rules); // Pre-expansion levels stay usable.
    check(!wc::construction_check(w,rules,"B1","Fishery","B",clock).at("ok"),"No inland fisheries");
    w["provinces"]["B1"]["neighbors"]={"lake"};
    w["provinces"]["lake"]={{"water",true},{"terrain","Lake"}};
    check(wc::construction_check(w,rules,"B1","Fishery","B",clock).at("ok") &&
        !wc::construction_check(w,rules,"B1","Harbor","B",clock).at("ok"),"Lake supports fishing but no sea port");
}

static void commerce(const json& rules,const json& clock) {
    auto w=world(rules);
    auto& p=w["provinces"]["A1"];
    auto& b=p["buildings"];
    const auto previews=wc::construction_previews(w,rules,p,"A1","A",clock);
    for(const string id:{"Market","Warehouse","Caravan Station","Harbor","Trade Center","Post Station"}){
        require(previews.at(id).at("trade_bonus_pct")==1,id+" trade tooltip");
        b[id]=1;
    }
    auto plain=rules;
    for(auto& spec:plain["buildings"])spec.erase("trade_bonus_pct");
    const auto base=wc::economy_snapshot(w,plain,true);
    w["countries"]["A"]["jp_tech_effects"]["trade_income_pct"]=10;
    const auto snap=wc::economy_snapshot(w,rules,true);
    const auto& route=snap.at("forecast").at("routes").at("A>B");
    check(ed::num(route,"profit")>0.,"Positive trade");
    close_to(route.at("player_profit_exact"),ed::num(base.at("forecast").at("routes").at("A>B"),"player_profit_exact")*1.16,"Additive building and tech bonuses");
    close_to(snap.at("candidates").at("A>B").at("forecast_player_profit_exact"),
        ed::num(base.at("candidates").at("A>B"),"forecast_player_profit_exact")*1.16,"Trade hover forecast");
    close_to(snap.at("owners").at("A").at("trade_exact"),route.at("player_profit_exact"),"Forecast matches credited trade");
    close_to(ed::trade_rate(snap.at("model"),"B"),0.,"No foreign bonus");
    p["controller"]="B";
    close_to(ed::trade_rate(wc::economy_model(w,rules),"A"),.10,"Occupied trade sites inactive");
    p["controller"]="A";
    b["Market"]=60;
    close_to(ed::trade_rate(wc::economy_model(w,rules),"A"),.60,"Cap on trade buildings independent of technology");
}

static void automation(const json& rules,const json& clock) {
    auto w=world(rules);
    auto& country=w["countries"]["A"];
    country["last_economy_report"]["net"]=3;
    country["technologies"]={"JP_MIL_01","JP_MIL_03","JP_MIL_07","JP_IND_04","JP_IND_06"};
    for(int month=0;month<37;++month){
        const int start=month*30+1;
        wc::economy_ai_build_ready(w,rules,"A",start,month,clock);
        for(int day=start;day<start+30;++day)wc::construction_advance(w,rules,day);
    }
    const auto& built=w.at("provinces").at("A1").at("buildings");
    for(const string id:{"Barracks","Stable","Archery School","Gunsmith","Yari School","Training Ground","Temple School"})
        require(ed::integer(built,id)>0,id+" built by AI in its capital");
    check(ed::integer(built,"Academy")==0,"AI avoids unaffordable maintenance");
}

static void previous_inventory() {
    auto input=rules();
    input["command"]="start";
    wc::Simulation game;
    check(game.request(input).at("ok"),"Real Japan starts");
    auto save=game.request({{"command","save"}});
    auto& w=save["state"];
    const string home=w.at("countries").at("JASH").at("capital");
    check(w.at("provinces").at(home).at("buildings").at("Barracks")==1,"New capital receives a Barracks");
    // Reproduce a legacy inventory. Existing sites may exceed new local limits.
    for(auto& site:w["provinces"]){
        site["buildings"].erase("Barracks");
        auto& order=site["building_order"];
        order.erase(std::remove(order.begin(),order.end(),"Barracks"),order.end());
    }
    w["building_projects"]=json::object();
    auto& buildings=w["provinces"][home]["buildings"];
    buildings["Market"]=4;
    buildings["Academy"]=1;
    const auto port=input.at("economy_rules").at("japan_coast").at(0).get<string>();
    w["provinces"][port]["buildings"]["Harbor"]=2;
    w["building_projects"][home]["Market"]={{"owner","JASH"},{"progress",10},{"days",60},
        {"start_day",1},{"last_day",11}};
    input["command"]="load";
    input["save_json"]=save.dump();
    check(game.request(input).at("ok"),"Restore previous inventory with an existing market project");
    const auto restored=game.request({{"command","save"}}).at("state");
    check(restored.at("provinces").at(home).at("buildings")==buildings,"No retroactive barracks, Academy and markets retained");
    check(restored.at("provinces").at(port).at("buildings").at("Harbor")==2,"Existing coastal port retained");
    check(restored.at("building_projects")==w.at("building_projects"),"Previous project keeps progress and duration");
    const auto info=game.request({{"command","inspect"},{"province",home},{"building_previews",true}});
    check(info.at("building_previews").size()==38 && info.at("building_previews").at("Academy").at("national_reserved")==1,
        "Full catalogue and active Academy available after loading");
}

int main() try {
    const auto raw=read("data/content/trade_type_1.json");
    auto rules=raw;
    wc::economy_japan_buildings(rules);
    rules["_harbor_sites"]["A1"]=true;
    const auto clock=read("data/content/construction.json");
    catalogue(rules,clock);
    siting_and_prices(rules,clock);
    commerce(rules,clock);
    automation(rules,clock);
    previous_inventory();
    auto legacy=world(raw);
    legacy["id"]="world_1400";
    check(raw.at("buildings").size()==14 && !wc::construction_check(legacy,raw,"A1","Barracks","A",clock).at("ok"),
        "Original catalogue on World");
    close_to(wc::construction_check(legacy,raw,"A1","Farm","A",clock).at("cost"),30.,"No level ramp on World");
    std::cout<<"Japan buildings: "<<checks<<" checks passed\n";
    return 0;
} catch(const std::exception& e) {
    std::cerr<<e.what()<<'\n';
    return 1;
}
