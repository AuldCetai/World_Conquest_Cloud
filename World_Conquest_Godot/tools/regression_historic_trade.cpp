// Run from the application directory. All markets live in a disposable world.
#include "../native/simulation.hpp"
#include "../native/map_transport.hpp"
#include <chrono>
#include <cmath>
#include <fstream>
#include <iostream>

using wc::json;
using wc::economy_detail::num;

namespace {
int checked = 0;
void check(bool condition, const char* message) {
    if (!condition) throw std::runtime_error(message);
    ++checked;
}
bool near(double x, double y) { return std::abs(x-y)<1.e-9; }
constexpr auto origin = "hub_sben", target = "hub_smin";
constexpr auto coast = "JPN-011998", landfall = "JPN-012697";
constexpr auto outward = "hub_sben>hub_smin", homeward = "hub_smin>hub_sben";
constexpr auto lane = "hub_sben|hub_smin";

json fixture(const json& config) {
    json w={{"id","japan_1400"},{"region_modules",json::array({{{"id","southern"}}})},
        {"day",1},{"player_tag","A"},{"date",{{"year",1400},{"month",1},{"day",1}}},
        {"market_centres",{{origin,"Bengal"},{target,"Sumatra"}}},
        {"actors",{{"tasks",json::object()}}}};
    for (const auto* tag:{"A","B"}) {
        w["countries"][tag]={{"treasury",1000.},{"merchant_population",210000},
            {"agent_capacity",{{"merchant",1}}},{"budget",{{"taxation",50},{"army_maintenance",0},
            {"cultural",0},{"diplomatic",0}}}};
    }
    auto province=[&](const char* id,const char* name,const char* market,const char* tag,int x,bool pier){
        w["provinces"][id]={{"name",name},{"owner",tag},{"controller",tag},{"habitable",true},
            {"market",market},{"x",x},{"y",0.},{"urban",5000},{"rural",pier?1000:200000},{"economy_seeded",true},
            {"development",{{"Commerce",3},{"Agriculture",3},{"Infrastructure",1}}},
            {"buildings",pier?json{{"Harbor",1}}:json{{"Farm",200},{"Market",3},{"Smithy",10}}}};
    };
    province("Bengal","Pandua",origin,"A",0,false);
    province("Sumatra","Pagaruyung",target,"B",640,false);
    province(coast,"Satgaon",origin,"A",20,true);
    province(landfall,"Lamuri",target,"B",620,true);
    wc::seed_economy(w,config);
    // Keep the reverse market idle so its AI cannot mask the outgoing lane's state.
    w["economy"]["preferences"][target]={{"owner","B"},{"manual",true},{"shares",json::object()}};
    check(wc::economy_set_trade_preferences(w,origin,"A",true,{{target,100}},config).at("ok").get<bool>(),
          "One merchant can direct a complete export");
    return w;
}

void channels(const json& config) {
    auto w=fixture(config);
    const auto before=w;
    const auto quote=wc::economy_snapshot(w,config,true);
    const auto& row=quote.at("forecast").at("routes").at(outward);
    const auto& candidate=quote.at("candidates").at(outward);
    check(w==before,"Forecast cannot pay or mutate the world");
    check(row.at("historic_ports")=="Satgaon / Lamuri","Route uses coastal ports, not inland seats");
    check(row.at("accepted")>0. && row.at("historic_trading")==true,"Accepted cargo marks actual trade");
    check(near(num(row,"historic_freight_pct"),70.) && near(num(row,"historic_risk_pct"),52.5),
          "January southbound wind affects freight and risk");
    check(near(num(candidate,"historic_freight_pct"),70.) && near(num(candidate,"forecast_player_profit"),num(row,"player_profit")),
          "Candidate and booked route share the same quote");
    auto model=wc::economy_model(w,config);
    auto route=model.at("routes").at(outward);
    check(near(num(route,"transport_cost"),640./20000.*.30) && near(num(route,"risk"),640./15000.*.475),
          "Freight and risk change before offers are ranked");
    wc::historic_trade::connect(w,route);
    check(route==model.at("routes").at(outward),"No second discount when a quote is reused");
    const auto& reverse=model.at("routes").at(homeward);
    check(near(num(reverse,"historic_freight_pct"),38.) && reverse.at("historic_ports")=="Lamuri / Satgaon",
          "Opposing trade reverses wind and harbor order");
    auto neutral=w;neutral["date"]["month"]=4;
    check(near(num(wc::economy_model(neutral,config)["routes"][outward],"historic_freight_pct"),54.),
          "April uses the transition season");
    auto summer=w;summer["date"]["month"]=7;
    check(near(num(wc::economy_model(summer,config)["routes"][outward],"historic_freight_pct"),38.) &&
          wc::economy_trade_usage_signature(summer)!=wc::economy_trade_usage_signature(w),
          "Summer reverses wind and invalidates cached service");
    auto ordinary=w;ordinary.erase("region_modules");
    check(!wc::economy_model(ordinary,config)["routes"][outward].contains("historic_name"),
          "Standalone maps remain unchanged");
    auto paid=w;
    wc::settle_economy(paid,config,1);wc::settle_economy(ordinary,config,1);
    const auto cash=num(paid["countries"]["A"],"treasury");
    check(cash>num(ordinary["countries"]["A"],"treasury"),"Savings reach the exporting treasury");
    wc::settle_economy(paid,config,1);
    check(num(paid["countries"]["A"],"treasury")==cash,"A frozen month cannot be paid twice");

    wc::economy_refresh_trade_route_usage(w,config);
    check(w["countries"]["A"]["trade_routes_used"]==1 && w["economy"]["historic_lanes"][lane]==2,
          "One active merchant produces one active map lane");
    auto& observer=w["intelligence"]["observers"]["A"];
    observer["known"]=json::array({coast,landfall});
    observer["visible"]=json::array({coast});
    check(wc::intelligence_view(w,"A")["historic_lanes"].empty(),"Explored far port remains behind fog");
    observer["visible"]=observer["known"];
    check(wc::intelligence_view(w,"A")["historic_lanes"][lane]==2,"Two visible ports expose the trading lane");
    w["actors"]["tasks"]["busy"]={{"owner","A"},{"role","merchant"}};
    wc::economy_refresh_trade_route_usage(w,config,false);
    check(w["countries"]["A"]["trade_routes_used"]==0 && w["economy"]["historic_lanes"][lane]==1,
          "Merchant task returns the passage to eligible status");
    w["actors"]["tasks"].clear();
    wc::economy_refresh_trade_route_usage(w,config,false);
    check(w["economy"]["historic_lanes"][lane]==2,"Releasing the task restores the saved policy");
    w["provinces"][coast]["controller"]="B";
    wc::economy_refresh_trade_route_usage(w,config,false);
    const auto disrupted=wc::economy_model(w,config).at("routes").at(outward);
    check(!disrupted.contains("historic_freight_pct") && disrupted.at("blocked")==false &&
          !w["economy"]["historic_lanes"].contains(lane),"Occupied port removes the discount while inland exchange remains");
    w["provinces"][coast]["controller"]="A";
    w["provinces"][landfall]["buildings"].erase("Harbor");
    check(!wc::economy_model(w,config)["routes"][outward].contains("historic_freight_pct"),
          "Missing harbor prevents service");
    w["provinces"][landfall]["buildings"]["Harbor"]=1;
    w["military"]["wars"]["AB"]={{"active",true},{"attacker","A"},{"defender","B"}};
    wc::economy_refresh_trade_route_usage(w,config,false);
    check(w["economy"]["historic_lanes"].empty() && w["countries"]["A"]["trade_routes_used"]==0 &&
          wc::economy_model(w,config)["routes"][outward]["blocked"]==true,"War closes the market and frees its merchant");

    // The automatic allocator normally considers only the three nearest hubs.
    auto distant=before;
    distant["economy"]["preferences"].erase(origin);
    for(int i=1;i<=3;++i) {
        const auto id="nearby_"+std::to_string(i);
        distant["market_centres"][id]=id;
        auto& p=distant["provinces"][id]=before.at("provinces").at("Sumatra");
        p["market"]=id;
        p["x"]=i*10;
    }
    check(wc::economy_model(distant,config)["routes"].contains(outward),
          "Automatic routing finds the fourth, historic destination");
    distant.erase("region_modules");
    check(!wc::economy_model(distant,config)["routes"].contains(outward),
          "Control fixture excludes the fourth destination without historical links");

    // Port controllers can be different from the two market owners.
    auto leased=before;
    leased["countries"]["C"]=before.at("countries").at("B");
    leased["provinces"][landfall]["owner"]="C";
    leased["provinces"][landfall]["controller"]="C";
    wc::economy_refresh_trade_route_usage(leased,config);
    check(leased["economy"]["historic_lanes"].contains(lane),"Independent harbor participates during peace");
    leased["military"]["wars"]["AC"]={{"active",true},{"attacker","A"},{"defender","C"}};
    wc::economy_refresh_trade_route_usage(leased,config,false);
    check(!leased["economy"]["historic_lanes"].contains(lane) &&
          wc::economy_model(leased,config)["routes"][outward]["blocked"]==false,
          "Third-party harbor war suspends shipping without closing the inland markets");
    leased["military"]["wars"]["AC"]["active"]=false;
    wc::economy_refresh_trade_route_usage(leased,config,false);
    check(leased["economy"]["historic_lanes"].contains(lane),"Peace restores shipping without a forced refresh");

    // Two physical crossings serve the same Fujian–Ryukyu market pair.
    // Hold actual port levels constant while varying occupation and sight.
    auto alternatives=before;
    auto& ps=alternatives["provinces"];
    alternatives["market_centres"]={{"fuzhou","Bengal"},{"naha","Sumatra"}};
    ps["Bengal"]["market"]="fuzhou";
    ps["Sumatra"]["market"]="naha";
    ps["Bengal"]["name"]="Fuzhou";
    ps["Sumatra"]["name"]="Naha";
    constexpr auto first="JPN-003360", first_end="JPN-000683";
    constexpr auto second="JPN-003892", second_end="JPN-000681";
    constexpr auto both="fuzhou|naha", closure="!JPN-000683|JPN-003360";
    for (const auto* id:{first,second}) {
        ps[id]=ps.at(coast);
        ps[id]["market"]="fuzhou";
        ps[id]["name"]=id;
    }
    for (const auto* id:{first_end,second_end}) {
        ps[id]=ps.at(landfall);
        ps[id]["market"]="naha";
        ps[id]["name"]=id;
    }
    ps.erase(coast);
    ps.erase(landfall);
    alternatives["economy"]["preferences"]={
        {"fuzhou",{{"owner","A"},{"manual",true},{"shares",{{"naha",100}}}}},
        {"naha",{{"owner","B"},{"manual",true},{"shares",json::object()}}}};
    auto& sight=alternatives["intelligence"]["observers"]["A"];
    const auto all_ports=json::array({first,first_end,second,second_end});
    sight["known"]=all_ports;
    auto viewed=[&](const json& visible) {
        sight["visible"]=visible;
        return wc::intelligence_view(alternatives,"A").at("historic_lanes");
    };
    wc::economy_refresh_trade_route_usage(alternatives,config);
    check(viewed(all_ports)==json{{both,2}} && alternatives["countries"]["A"]["trade_routes_used"]==1,
          "Two port pairs use only one market allocation");
    ps[first]["controller"]="B";
    wc::economy_refresh_trade_route_usage(alternatives,config,false);
    const auto rerouted=wc::economy_model(alternatives,config).at("routes").at("fuzhou>naha");
    check(near(num(rerouted,"historic_freight_pct"),54.) && rerouted.at("historic_ports")=="JPN-003892 / JPN-000681",
          "Second open harbor pair restores service exactly once");
    check(viewed(all_ports)==json{{both,2},{closure,0}},"Visible occupied pair gets a separate closure");
    const auto blocked_only=viewed(json::array({first,first_end}));
    check(!blocked_only.contains(both),"Hidden alternate cannot light an occupied crossing");
    check(viewed(json::array({second,second_end}))==json{{both,2}},"Hidden closed berth stays private");
    check(viewed(json::array({first,second_end})).empty(),"Visible ends of different passages cannot be paired");
    ps[second_end]["controller"]="A";
    wc::economy_refresh_trade_route_usage(alternatives,config,false);
    check(viewed(all_ports).empty(),"Closing both routes clears service markers");
    ps[second_end]["controller"]="B";
    ps[first]["controller"]="A";
    wc::economy_refresh_trade_route_usage(alternatives,config,false);
    check(viewed(all_ports)==json{{both,2}},"Reopening both ports clears stale closures");
}

void transport(const json& config) {
    auto w=fixture(config);
    auto& observer=w["intelligence"]["observers"]["A"];
    observer["known"]=observer["visible"]=json::array({coast,landfall});
    wc::MapTransport transport;
    auto frame=[&](const json& request) {
        wc::economy_refresh_trade_route_usage(w,config,false);
        auto reply=wc::intelligence_view(w,"A",false);
        reply["ok"]=true;
        return json::parse(transport.encode(reply,request));
    };
    json request={{"map_base",0},{"compact_snapshot",true},{"map_delta",true}};
    auto next=[&](){
        auto r=frame(request);
        request["map_base"]=r.at("map_frame");
        return r;
    };
    check(next().at("historic_lanes").at(lane)==2,"Initial map transport carries trade");
    const auto reused=next().at("reuse_map");
    check(std::find(reused.begin(),reused.end(),"historic_lanes")!=reused.end(),"Unchanged trade reuses a frame");
    w["actors"]["tasks"]["busy"]={{"owner","A"},{"role","merchant"}};
    check(next().at("map_delta").at("historic_lanes").at(lane)==1,"Task reservation patches the lane alone");
    observer["visible"]=json::array({coast});
    check(next().at("map_delta").at("historic_lanes").at(lane).is_null(),"Fog removes a previously visible lane");
    request["map_base"]=1;
    const auto full=next();
    check(full.at("historic_lanes").empty() && !full.contains("map_delta"),"Rejected stale base receives complete current sight");
    observer["visible"]=observer.at("known");
    w["actors"]["tasks"].clear();
    check(next().at("map_delta").at("historic_lanes").at(lane)==2,"Visibility restored through a sparse patch");
    for(const auto* seat:{"Bengal","Sumatra"}){
        auto& p=w["provinces"][seat];
        p["controller"]="Occupier";
        auto closed=next();
        const auto report=wc::economy_snapshot(w,config,true);
        const auto& route=report.at("forecast").at("routes").at(outward);
        check(closed.at("map_delta").at("historic_lanes").at(lane).is_null() &&
              route.at("accepted")==0. && !route.contains("historic_freight_pct") &&
              report.at("candidates").at(outward).at("forecast_profit")==0.,
              "Occupied market seat zeroes offers, quotes and map traffic");
        p["controller"]=p.at("owner");
        check(next().at("map_delta").at("historic_lanes").at(lane)==2,"Restored market seat reactivates shipping");
    }
    const auto before=w;
    const auto start=std::chrono::steady_clock::now();
    for(int i=0;i<1000;++i)wc::economy_refresh_trade_route_usage(w,config,false);
    std::cout<<"1000 cached four-province checks (ms) "
             <<std::chrono::duration<double,std::milli>(std::chrono::steady_clock::now()-start).count()<<'\n';
    check(w==before,"Cached refresh loop leaves money and allocations untouched");
    const auto expected=wc::economy_snapshot(w,config,true);
    bool stable=true;
    for(int i=0;i<20;++i)stable&=wc::economy_snapshot(w,config,true)==expected;
    check(stable && w==before,"Repeated finance views cannot compound a discount or mutate state");
}

void survey() {
    // Every inter-market physical crossing must resolve to one native link.
    // The local coasters and the separately authored road links are excluded.
    std::ifstream index("data/regions/frontier/merchant_passages.json");
    const auto passages=json::parse(index);
    std::set<std::string> displayed,commercial;
    auto encode=[](const std::string& a,const std::string& b,const std::string& left,const std::string& right) {
        return a<b?a+"|"+b+"|"+left+"|"+right:b+"|"+a+"|"+right+"|"+left;
    };
    bool unique=true;
    for(const auto& row:passages)if(row.at("origin")!=row.at("destination")){
        unique&=displayed.insert(encode(row.at("origin"),row.at("destination"),row.at("from"),row.at("to"))).second;
    }
    for(const auto& link:wc::historic_trade::links)if(*link.from){
        unique&=commercial.insert(encode(link.a,link.b,link.from,link.to)).second;
    }
    check(unique && !commercial.empty() && commercial==displayed,
          "Every inter-market shipping pair has one exact physical native counterpart");

    // Exercise every route in both directions for every month. One funded pair
    // per disposable world isolates routes that share a market or a quay.
    const json port={{"owner","A"},{"controller","A"},{"urban",2500},{"rural",1000},
        {"habitable",true},{"buildings",{{"Harbor",1}}}};
    bool stable=true,closed=true,date=true;
    int quotes=0;
    for(const auto& link:wc::historic_trade::links)if(*link.from){
        json w={{"id","japan_1400"},{"region_modules",json::array()},
                {"provinces",{{link.from,port},{link.to,port}}}};
        for(int month=1;month<=12;++month){
            w["date"]={{"year",1400},{"month",month}};
            for(int direction:{-1,1}){
                const auto* a=direction>0?link.a:link.b;
                const auto* b=direction>0?link.b:link.a;
                json r={{"source",a},{"target",b},{"transport_cost",.075},{"risk",.12}};
                wc::historic_trade::connect(w,r);
                ++quotes;
                const auto prior=r;
                wc::historic_trade::connect(w,r);
                stable&=prior==r;
                const int relative=(month==4||month==10?0:(month>=5&&month<=9?-1:1))*direction*link.south;
                const double saving=relative>0?.70:relative<0?.38:.54;
                date&=near(num(r,"transport_cost"),.075*(1.-saving)) && near(num(r,"risk"),.12*(1.-.75*saving));
            }
        }
        w["provinces"][link.to]["controller"]="Occupier";
        json r={{"source",link.a},{"target",link.b},{"transport_cost",.075},{"risk",.12}};
        wc::historic_trade::connect(w,r);
        closed&=!r.contains("historic_freight_pct") && near(num(r,"transport_cost"),.075) && near(num(r,"risk"),.12);
    }
    std::cout<<quotes<<" bidirectional monthly shipping quotes\n";
    check(stable,"No route discounts twice after a repeat quote");
    check(date,"Monthly wind boundaries work across all market pairs and both directions");
    check(closed,"Loss of the only usable berth removes every sea discount");
}

void road_network(json config) {
    auto w=fixture(config);
    w["market_centres"]={{"beiping","Bengal"},{"nanjing","Sumatra"}};
    auto& ps=w["provinces"];
    ps["Bengal"]["market"]="beiping";
    ps["Sumatra"]["market"]="nanjing";
    ps["Sumatra"]["x"]=700;
    ps["Stage"]=ps.at(coast);
    ps["Stage"]["market"]="beiping";
    ps["Stage"]["buildings"]=json::object();
    ps.erase(coast);
    ps.erase(landfall);
    w["economy"]["preferences"]={{"nanjing",{{"owner","B"},{"manual",true},{"shares",json::object()}}}};
    config["_trade_roads"]={{"map_id","japan_1400"},{"has_physical_roads",true},{"market_centres",w["market_centres"]}};
    auto& link=config["_trade_roads"]["routes"]["beiping|nanjing"];
    link={{"available",true},{"total_length",700.},
          {"province_lengths",{{"Bengal",100.},{"Stage",500.},{"Sumatra",100.}}}};
    auto quote=[&](){return wc::economy_model(w,config).at("routes").at("beiping>nanjing");};
    w["date"]={{"year",1414},{"month",12}};
    const auto early=quote();
    check(near(num(early,"historic_freight_pct"),30.) && early.at("road_available")==true,"Physical pre-canal relay applies");
    wc::economy_refresh_trade_route_usage(w,config);
    const auto slots=w["countries"]["A"]["trade_routes_used"];
    w["date"]={{"year",1415},{"month",1}};
    const auto mature=quote();
    check(near(num(mature,"historic_freight_pct"),48.) && num(mature,"risk")<num(early,"risk"),"Canal date changes real shipment risk");
    auto automatic=w;
    wc::economy_refresh_trade_route_usage(automatic,config,false);
    auto forced=w;
    wc::economy_refresh_trade_route_usage(forced,config);
    check(slots==0 && forced["countries"]["A"]["trade_routes_used"]==1 &&
          automatic["countries"]["A"]["trade_routes_used"]==1,
          "Unforced January refresh switches to the newly profitable canal relay");
    check(forced["economy"]["historic_lanes"].empty(),"Inland relay never creates an ocean lane");
    ps["Stage"]["urban"]=ps["Stage"]["rural"]=0;
    check(!quote().contains("historic_freight_pct") && quote().at("road_available")==false,"Empty intermediate province interrupts stages");
    ps["Stage"]["urban"]=200;
    check(near(num(quote(),"historic_freight_pct"),48.),"Repopulating a road section restores the canal relay");
    link["available"]=false;
    check(!quote().contains("historic_freight_pct"),"Damaged survey link cannot claim a relay saving");
    link["available"]=true;
    config["_trade_roads"]["market_centres"]["beiping"]="Stage";
    check(!quote().contains("historic_freight_pct"),"Changed market seat rejects stale road survey");
    config["_trade_roads"]["market_centres"]["beiping"]="Bengal";
    for(const json& malformed:{json(-1),json(0),json("500"),json(nullptr),json(499)}) {
        link["province_lengths"]["Stage"]=malformed;
        check(!quote().contains("historic_freight_pct") && quote().at("road_reason")=="invalid_section",
              "Invalid length or inconsistent total interrupts trade");
    }
    link["province_lengths"].erase("Stage");
    check(!quote().contains("historic_freight_pct"),"A deleted section cannot earn a discount");
    link["province_lengths"]["Stage"]=500.;
    ps.erase("Stage");
    check(!quote().contains("historic_freight_pct") && quote().at("road_reason")=="missing_section",
          "Missing map province cancels the route");
    link.erase("province_lengths");
    check(!quote().contains("historic_freight_pct"),"Missing length table safely rejects a quote");
    link["province_lengths"]={{"Bengal",100.},{"Sumatra",100.}};
    link["sea_leg"]={{"length",500.}};
    check(quote().at("road_available")==true,"Mixed route includes its ferry distance in the total");
    link["sea_leg"]["length"]="500";
    check(!quote().contains("historic_freight_pct"),"Malformed sea section interrupts a mixed route");
}

void canal() {
    json w={{"id","japan_1400"},{"region_modules",json::array()},{"date",{{"year",1414},{"month",12}}}};
    auto quote=[&](bool connected){
        json r={{"source","beiping"},{"target","nanjing"},{"risk",.08},{"transport_cost",.05},{"road_available",connected}};
        wc::historic_trade::connect(w,r);
        return r;
    };
    check(!quote(false).contains("historic_freight_pct"),"No saving on interrupted land stages");
    check(near(num(quote(true),"historic_freight_pct"),30.),"Ordinary relay before 1415");
    w["date"]={{"year",1415},{"month",1}};
    check(near(num(quote(true),"historic_freight_pct"),48.),"Grand Canal relay from 1415");
}
}

int main() try {
    std::ifstream file("data/content/trade_type_1.json");
    auto config=json::parse(file);
    wc::economy_japan_buildings(config);
    channels(config);
    canal();
    survey();
    transport(config);
    road_network(config);
    std::cout<<"Historic trade "<<checked<<" checks passed\n";
    return 0;
} catch(const std::exception& e) {
    std::cerr<<"FAIL after "<<checked<<" checks: "<<e.what()<<'\n';
    return 1;
}
