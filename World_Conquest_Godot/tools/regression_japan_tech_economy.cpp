// Build this C++20 regression from the game directory, with native/vendor on the include path.
#include "native_test_support.hpp"
#include <cmath>

static void near(double got,double want,const char* label) {
    if(std::abs(got-want)>1e-8) std::cerr<<label<<" got "<<got<<" expected "<<want<<'\n';
    check(std::abs(got-want)<1e-8,label);
}

static json fixture() {
    json w={{"id","japan_1400"},{"day",1},{"player_tag","A"}};
    for(const std::string tag:{"A","B"}) {
        const auto id=tag+"1";
        w["countries"][tag]={{"name",tag},{"treasury",20000.},{"capital",id}};
        w["provinces"][id]={{"owner",tag},{"market",tag},{"controller",tag},{"terrain","Plains"},{"habitable",true},
            {"x",tag=="A"?1:12},{"y",1},{"urban",2000},{"rural",22000},{"resource","iron"},
            {"buildings",{{"Farm",10},{"Mine",10},{"Smithy",10}}}};
        w["market_centres"][tag]=id;
    }
    return w;
}

int main() try {
    auto config=read("data/content/trade_type_1.json");
    config["buildings"]["Academy"]=config.at("japan_academy");
    const auto clock=read("data/content/construction.json");
    auto w=fixture();
    wc::seed_economy(w,config);
    auto& country=w["countries"]["A"];
    auto& p=w["provinces"]["A1"];
    const auto old=wc::economy_snapshot(w,config,true);
    auto& t=country["jp_tech_effects"];
    t={{"agriculture_output_pct",10},{"industry_output_pct",20},{"iron_output_pct",25},{"silver_output_pct",7},
       {"tax_income_pct",15},{"army_upkeep_pct",-10},{"building_cost_pct",-5},{"farm_build_cost_pct",-15},
       {"building_speed_pct",10},{"food_storage_capacity_pct",20},{"trade_income_pct",40}};
    near(wc::province_economy(p,config)["gross"],6.,"unmodified output");
    near(wc::province_economy(p,config,t)["gross"],7.75,"iron and industry add once");
    p["resource"]="silver";
    near(wc::province_economy(p,config,t)["gross"],7.21,"silver bonus instead of iron");
    p["resource"]="wood";
    near(wc::province_economy(p,config,t)["gross"],7.,"non-metal mine excludes iron and silver");
    p["resource"]="iron";
    const auto market=wc::economy_snapshot(w,config,true);
    near(market["owners"]["A"]["gross"],7.75,"frozen owner receives production");
    near(market["owners"]["B"]["gross"],6.,"no foreign production bonus");
    const double profit=old.at("forecast").at("routes").at("A>B").at("player_profit_exact");
    check(profit>0,"positive trade fixture");
    near(market.at("forecast").at("routes").at("A>B").at("player_profit_exact"),profit*1.4,"national merchant profit");
    near(market.at("candidates").at("A>B").at("forecast_player_profit_exact"),profit*1.4,"merchant hover forecast");
    near(market.at("owners").at("A").at("trade_exact"),profit*1.4,"income matches forecast");
    const json report={{"gross",100.},{"income",110.},{"cost",0.},{"trade",10.}};
    const auto national=wc::economy_totals(w,config,"A",report,20.);
    near(national["income"],131.25,"tax boost excludes trade");
    near(national["upkeep"],18.20,"military upkeep discount excludes diplomacy");
    const auto previews=wc::construction_previews(w,config,p,"A1","A",clock);
    near(previews["Farm"]["cost"],24.,"Farm combines both discounts");
    near(previews["Mine"]["cost"],42.75,"mine excludes Farm discount");
    near(previews["Academy"]["days"],328.,"construction speed rounds up");
    near(previews["Academy"]["upkeep"],5.,"academy upkeep");
    const auto step=wc::construction_start_ready(w,config,"A1","Farm","A",1,clock);
    check(step.at("ok") && step.at("days")==28,"commission uses exact time");
    near(country["treasury"],19976.,"commission uses exact price");
    for(int i=1;i<=29;++i) wc::construction_advance(w,config,i);
    check(p["buildings"]["Farm"]==11,"boosted construction delivered");
    w["day"]=29;
    const auto school_site=p;
    for(int n=1;n<=6;++n) {
        const auto id="A"+std::to_string(n);
        if(n>1)w["provinces"][id]=school_site;
        if(n<=4)w["provinces"][id]["buildings"]["Academy"]=1;
    }
    check(!wc::construction_check(w,config,"A1","Academy","A",clock)["ok"],"one academy per province");
    const auto reserved=wc::construction_start_ready(w,config,"A5","Academy","A",29,clock);
    if(!reserved.at("ok"))std::cerr<<reserved.dump()<<'\n'<<w["provinces"]["A5"]<<'\n';
    check(reserved.at("ok"),"reserve fifth slot");
    check(!wc::construction_check(w,config,"A6","Academy","A",clock)["ok"],"pending academies count");
    const auto restricted=wc::construction_previews(w,config,w["provinces"]["A6"],"A6","A",clock).at("Academy");
    check(!restricted.at("can_build") && restricted.at("national_reserved")==5 && !restricted.at("reason").get<std::string>().empty(),"locked preview explains limit");
    for(int i=0;i<20;++i)wc::military_detail::japan_provisions(country,10.,3.);
    near(country["jp_grain_reserve"],66.,"food reserve bounded by farm output and technology");
    near(wc::military_detail::japan_provisions(country,0.,5.),5.,"stored grain covers a shortage");
    near(country["jp_grain_reserve"],61.,"grain debited only once");
    wc::validate_economy_state(w,config);
    w["provinces"]["A6"]["buildings"]["Academy"]=1;
    wc::validate_economy_state(w,config);
    check(wc::academy_slots_used(w,"A")==6,"captured sixth site can still be saved");
    auto other=fixture();
    other["id"]="world_1400";
    other["countries"]["A"]["jp_tech_effects"]=t;
    auto foreign=read("data/content/trade_type_1.json");
    wc::seed_economy(other,foreign);
    near(wc::economy_snapshot(other,foreign)["owners"]["A"]["gross"],6.,"non-Japan modifiers ignored");
    check(!wc::construction_check(other,config,"A1","Academy","A",clock)["ok"],"no foreign academies");
    near(wc::construction_cost(other,"A","Farm",foreign["buildings"]["Farm"]),30.,"foreign cost unchanged");
    std::cout<<"PASS "<<checks<<" Japanese technology economy checks\n";
} catch(const std::exception& ex) {
    std::cerr<<"After "<<checks<<" checks: "<<ex.what()<<'\n';
    return 1;
}
