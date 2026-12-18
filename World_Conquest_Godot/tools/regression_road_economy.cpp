// Build as a standalone C++20 test and run from the game directory.
#include "native_test_support.hpp"
#include <cmath>

using namespace wc;
using namespace wc::economy_detail;
static const std::string player="JASH", capital="JPN-000632";
static const std::string route_key="kyoto>hakata";

static bool near(double a,double b) {return std::abs(a-b)<1.e-8;}

static void partial_paving() {
    json world={{"id","japan_1400"},{"provinces",json::object()}};
    auto& p=world["provinces"];
    p["a"]={{"road_upgrade",1}};
    p["b"]={{"road_upgrade",2},{"development",{{"Agriculture",6}}}};
    p["c"]={{"development",{{"Infrastructure",6}}}};
    p["d"]=json::object();
    const json path={{"total_length",100.},{"available",true},
                     {"province_lengths",{{"a",10.},{"b",20.},{"c",30.},{"d",40.}}}};
    json config;
    config["_trade_roads"]={{"map_id","japan_1400"},{"has_physical_roads",true},
        {"market_centres",{{"A","a"},{"B","b"}}},{"routes",{{"A|B",path}}}};
    auto road=trade_road_bonus(world,config,"A","B","a","b");
    check(near(num(road,"road_paved_fraction"),.6),"Only improved or naturally paved length counts");
    check(near(num(road,"road_post_fraction"),.1)&&near(num(road,"road_imperial_fraction"),.2),
          "Imperial sections replace rather than stack with post roads");
    check(near(num(road,"road_bonus_rate"),.034+.02+.09),"Paving and manual levels are length weighted");
    check(road==trade_road_bonus(world,config,"B","A","b","a"),"Direction does not affect road coverage");
    world["id"]="world_1400";
    config["_trade_roads"]["map_id"]="world_1400";
    road=trade_road_bonus(world,config,"A","B","a","b");
    check(near(num(road,"road_bonus_rate"),.03),"Other maps use only their legacy development bonus");
}

static void physical_trade(json world,const json& config) {
    auto before=economy_snapshot(world,config,true);
    const auto& original=before.at("forecast").at("routes").at(route_key);
    check(num(original,"accepted")>0. && num(original,"base_factor")>1.,"Actual Kyoto export is profitable");
    const auto& adapter=config.at("_trade_roads").at("maps").at("japan_1400");
    const auto& route=adapter.at("routes").at("hakata|kyoto");
    check(route.at("land_legs").size()==2 && num(route.at("sea_leg"),"length")>0.,"Separate ferry legs");
    auto& provinces=world["provinces"];
    bool transit_found=false;
    for(const auto& [id,length]:route.at("province_lengths").items()) {
        auto& p=provinces.at(id);
        if(owner(p)==player || id==str(route,"source_province",""))continue;
        p["road_upgrade"]=2;
        auto single=economy_snapshot(world,config,true);
        const auto& transit=single.at("forecast").at("routes").at(route_key);
        check(near(num(transit,"road_imperial_fraction"),num(length)/num(route,"total_length")),
              "Foreign transit works on the exact road length");
        check(num(transit,"player_profit_exact")>num(original,"player_profit_exact"),
              "Merchant receives a share of the transit benefit");
        check(near(num(single.at("owners").at(player),"road_upkeep"),0.),"Merchant does not pay another owner's bill");
        p.erase("road_upgrade");
        transit_found=true;
        break;
    }
    check(transit_found,"A third country contributes a real section");
    for (int level : {1,2}) {
        for(auto& p:provinces)if(habitable(p))p["road_upgrade"]=level;
        const auto report=economy_snapshot(world,config,true);
        const auto& row=report.at("forecast").at("routes").at(route_key);
        const auto& option=report.at("candidates").at(route_key);
        const double rate=level==1?.25:.50;
        check(near(num(row,"road_bonus_rate"),rate),"Full dry road bonus, no water in denominator");
        check(near(num(row,"factor"),1.+(num(original,"base_factor")-1.)*(1.+rate)),
              "Upgrade scales the profit instead of the returned principal");
        // Both the court bonus and the roads apply to the unmodified
        // margin. Paving never compounds the ruler's existing trade bonus.
        const double country_rate=trade_rate(before.at("model"),player);
        const double base_profit=num(original,"player_profit_exact")/(1.+country_rate+num(original,"road_bonus_rate"));
        check(near(num(row,"accepted"),num(original,"accepted")) &&
              near(num(row,"player_road_bonus_income_exact"),base_profit*rate) &&
              near(num(row,"player_profit_exact"),base_profit*(1.+country_rate+rate)),
              "Accepted trade income reaches the source owner");
        check(near(num(row,"player_profit_exact"),num(option,"forecast_player_profit_exact")) &&
              near(num(row,"player_road_bonus_income_exact"),num(option,"forecast_player_road_bonus_income_exact")),
              "Single-destination candidate and final allocation agree");
        const auto& loss=report.at("forecast").at("routes").at("hakata>kyoto");
        check(num(loss,"factor")>num(loss,"base_factor") && num(loss,"factor")<=1.,
              "Reduced freight never manufactures a positive margin on a losing route");
        check(num(loss,"accepted")==0. && num(loss,"road_bonus_income")==0.,"No earnings on rejected goods");
    }
}

static void settlement(json world,const json& config) {
    // Remove all hub exports. The local bonus must work without any route,
    // and may not depend on occupied land, a merchant or a connected hub.
    world["economy_routes"]=json::object();
    auto& p=world["provinces"][capital];
    auto& country=world["countries"][player];
    country["inflation"]=12.;
    const auto baseline=economy_totals(world,config,player);
    const auto stock=province_economy(p,config);
    const double commerce_multiplier=1.+trade_rate(economy_model(world,config),player);
    check(num(stock,"net")>0.,"The real capital has a local surplus");
    for(int tier:{1,2}) {
        p["road_upgrade"]=tier;
        const auto report=economy_totals(world,config,player);
        const double bill=tier==1?.6:1.8;
        check(near(num(report,"road_upkeep"),bill)&&near(num(report,"upkeep")-num(baseline,"upkeep"),bill),
              "Quoted monthly cost is charged once, unaffected by inflation");
        check(near(num(report,"road_local_trade"),economy_money(num(stock,"net")*.1*tier*commerce_multiplier)),
              "Local commerce includes the national trade modifier on its 10 or 20 percent share");
    }
    // Compare the same non-Japan economy with and without a stray road level.
    // Both capital Barracks and starting Harbors are Japan-only seeds. Keep
    // the two legacy comparison worlds identical apart from the road level.
    auto other=world;
    other["id"]="north_america";
    const auto legacy_rules=read("data/content/trade_type_1.json");
    for(auto& site:other["provinces"]){
        site["buildings"].erase("Barracks");
        site["buildings"].erase("Harbor");
    }
    const auto legacy=economy_totals(other,legacy_rules,player);
    other["provinces"][capital].erase("road_upgrade");
    const auto reference=economy_totals(other,legacy_rules,player);
    check(!legacy.contains("road_upkeep") && near(num(legacy,"net"),num(reference,"net")),"No cross-map upkeep or earnings");
    p["controller"]="JAND";
    const auto occupied=economy_totals(world,config,player);
    check(near(num(occupied,"road_upkeep"),1.8) && num(occupied,"road_local_trade")==0.,
          "Occupation suspends commerce but does not transfer the owner's bill");
    p["controller"]=player;
    const auto expected=economy_totals(world,config,player);
    const int month=integer(world.at("economy"),"month")+1;
    freeze_economy_ready(world,config,month);
    auto copied=json::parse(world.dump());
    validate_economy_state(copied,config);
    copied["provinces"][capital]["owner"]="JAND";
    auto old_owner=collect_economy_country_ready(copied,config,player,month);
    auto new_owner=collect_economy_country_ready(copied,config,"JAND",month);
    check(near(num(old_owner,"road_upkeep"),1.8) && num(new_owner,"road_upkeep")==0.,
          "Mid-month transfer never bills two countries for the same road");
    const auto treasury=num(country,"treasury");
    auto paid=collect_economy_country_ready(world,config,player,month);
    check(near(num(paid,"net"),num(expected,"net")) &&
          near(num(country,"treasury")-treasury,num(expected,"net")),"Preview agrees with treasury posting");
    check(!flag(collect_economy_country_ready(world,config,player,month),"ok") &&
          near(num(country,"treasury")-treasury,num(expected,"net")),"Repeated monthly processing is idempotent");
    check(country.at("last_economy_report").at("road_upkeep")==1.8,"Report exposes the actual bill");
}

static void campaign(json input,json world) {
    world["countries"][player]["treasury"]=10000.;
    input["command"]="load";
    input["save_json"]=json({{"format","world-conquest-godot-1"},{"state",world}}).dump();
    Simulation game;
    check(game.request(input).at("ok"),"Funded campaign loads");
    const json finance={{"command","finance"},{"compact",true}};
    const auto base=game.request(finance).at("finance");
    for (int level:{1,2}) {
        auto quote=game.request({{"command","road_quote"},{"province",capital}});
        check(flag(quote,"can_upgrade") && near(num(quote,"extra_upkeep"),level==1?.6:1.2),
              "Road quote shows only the maintenance increase");
        const auto cash=game.request({{"command","save"}}).at("state").at("countries").at(player).at("treasury").get<double>();
        check(game.request({{"command","upgrade_road"},{"province",capital},{"level",level}}).at("ok"),
              "Buy one level through native command");
        auto saved=game.request({{"command","save"}});
        check(near(cash-num(saved.at("state").at("countries").at(player),"treasury"),num(quote,"cost")),
              "Purchase collects exactly its one-time quote");
        const auto current=game.request(finance).at("finance");
        check(near(num(current,"upkeep")-num(base,"upkeep"),level==1?.6:1.8),
              "Compact finance displays the full monthly bill once");
        input["save_json"]=saved.dump();
        check(game.request(input).at("ok") && game.request(finance).at("finance")==current,
              "Reopening an upgraded campaign preserves the budget");
    }
}

int main() try {
    partial_paving();
    auto input=rules();
    input["trade_roads"]=read("data/content/trade_road_routes.json");
    input["command"]="start";
    Simulation game;
    check(game.request(input).at("ok"),"Japan starts");
    const auto world=game.request({{"command","save"}}).at("state");
    auto config=input.at("economy_rules");
    economy_japan_buildings(config);
    for(const auto& site:config.at("japan_coast"))
        config["_harbor_sites"][site.get<std::string>()]=true;
    config["_trade_roads"]=input.at("trade_roads");
    physical_trade(world,config);
    settlement(world,config);
    campaign(input,world);
    std::cout << "PASS " << checks << " road economy checks\n";
} catch(const std::exception& e) {
    std::cerr << "FAIL after " << checks << ": " << e.what() << '\n';
    return 1;
}
