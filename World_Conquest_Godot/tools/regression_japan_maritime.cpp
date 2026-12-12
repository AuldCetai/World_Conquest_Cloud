#include "native_test_support.hpp"
#include "../native/japan_maritime.hpp"
namespace sea=wc::jp_maritime;
using std::string;

static json fixture(const json& cfg){
    json w={{"id","japan_1400"},{"day",32},{"player_tag","A"},{"people",{{"records",json::object()},{"next_id",1}}}};
    for(const string tag:{"A","B"}){
        w["countries"][tag]={{"name",tag},{"treasury",500.},{"capital",tag},{"court_people",json::array()}};
        w["provinces"][tag]={{"owner",tag},{"market",tag},{"controller",tag},{"terrain","Plains"},{"habitable",true},
            {"x",tag=="A"?1:12},{"y",1},{"urban",2000},{"rural",22000},{"resource","iron"},{"unrest",20.},
            {"name",tag+" Port"},{"buildings",{{"Farm",10},{"Mine",10},{"Smithy",10},{"Harbor",2}}}};
        w["market_centres"][tag]=tag;
    }
    wc::seed_economy(w,cfg);
    return w;
}
static json post(string port,string who,string mission,string action="post"){
    return {{"action",action},{"province",port},{"person",who},{"mission",mission}};
}
static void near(double got,double want,const char* why){check(std::abs(got-want)<1e-7,why);}
static void campaign(){
    auto input=rules();
    input["command"]="start";
    input["country"]="JHOS";
    wc::Simulation game;
    check(game.request(input).at("ok"),"Japan campaign starts");
    const auto ports=game.request({{"command","maritime"}});
    check(ports.at("ok") && !ports.at("ports").empty(),"real Japan map lists coastal provinces");
    const auto id=ports.at("ports").begin().key();
    auto save=game.request({{"command","save"}});
    auto& p=save["state"]["provinces"][id];
    p["buildings"]["Harbor"]=2;
    save["state"]["countries"]["JHOS"]["treasury"]=1000.;
    input["command"]="load";
    input["save"]=std::move(save);
    check(game.request(input).at("ok"),"campaign accepts a completed sea port");
    const auto hired=game.request({{"command","hire_person"},{"role","admiral"}});
    check(hired.at("ok"),"campaign hire");
    const string who=hired.at("person");
    auto order=post(id,who,"fishing");
    order["command"]="maritime_order";
    check(game.request(order).at("ok"),"campaign order");
    const auto active=game.request({{"command","maritime"}});
    check(active.at("posts").at(id).at("person")==who,"campaign post visible");
    check(game.request({{"command","finance"}}).at("finance").at("maritime_dues")>0.,"finance reflects maritime earnings");
    auto saved=game.request({{"command","save"}});
    auto& w=saved.at("state");
    auto cfg=input.at("economy_rules");
    wc::economy_japan_buildings(cfg);
    for(const auto& site:cfg.at("japan_coast"))cfg["_harbor_sites"][site.get<string>()]=true;
    wc::freeze_economy_ready(w,cfg,2);
    check(w.at("economy").at("frozen").at("JHOS").at("maritime_upkeep")>0.,"frozen settlement stores harbor upkeep");
    wc::validate_economy_state(w,cfg);
    input["save"]=json::parse(saved.dump());
    check(game.request(input).at("ok"),"campaign reload accepts the frozen port settlement");
    const auto restored=game.request({{"command","maritime"}});
    check(restored.at("posts")==active.at("posts") && restored.at("treasury")==active.at("treasury"),
          "reload preserves command without charging again");
    auto& receipt=w["economy"]["frozen"]["JHOS"];
    receipt["maritime_upkeep"]=-1.;
    bool rejected=false;
    try{wc::validate_economy_state(w,cfg);}catch(const std::invalid_argument&){rejected=true;}
    check(rejected,"negative frozen port upkeep rejected");
}
int main()try{
    auto cfg=read("data/content/trade_type_1.json");
    wc::economy_japan_buildings(cfg);
    for(const auto id:{"A","B","C","D"})cfg["_harbor_sites"][id]=true;
    auto w=fixture(cfg);
    auto& c=w["countries"]["A"];
    auto& p=w["provinces"]["A"];
    auto submit=[&](const json& in){return sea::order(w,"A",cfg,in).value("ok",false);};
    auto reject=[&](const json& in){const auto saved=w;check(!submit(in) && w==saved,"failed order has no effects");};
    p["buildings"].erase("Harbor");
    check(!sea::hire(w,"A",cfg).value("ok",true),"no harbor no commission");
    check(sea::view(w,"A",cfg).at("ports").at("A").at("build").at("ok"),"build path from empty port");
    p["buildings"]["Harbor"]=2;
    c["treasury"]=5.;
    check(!sea::hire(w,"A",cfg).value("ok",true),"cannot hire without funds");
    c["treasury"]=500.;
    const string who=sea::hire(w,"A",cfg).at("person");
    near(c.at("treasury"),450.,"hire price charged once");
    w["people"]["records"][who]["skills"]={{"administrative",6},{"diplomatic",6},{"military",6}};
    const auto escort=post("A",who,"escort");
    reject(post("B",who,"patrol"));
    reject(post("A",who,"unknown"));
    reject(post("A","unknown","escort"));
    c["employed_advisors"]=json::array({who});
    reject(escort);
    c["employed_advisors"]=json::array();
    c["treasury"]=2.;
    reject(escort);
    c["treasury"]=450.;
    auto& person=w["people"]["records"][who];
    person["roles"]=json::array({"advisor"});reject(escort);
    person["roles"]=json::array({"admiral"});person["country"]="B";reject(escort);person["country"]="A";
    const auto before=wc::economy_snapshot(w,cfg);
    check(submit(escort),"valid convoy escort");
    reject(escort);
    near(c.at("treasury"),440.,"one commission");
    const auto view=sea::view(w,"A",cfg);
    check(view.at("posts").size()==1 && view.at("admirals").at(who).at("base")=="A","court shows assigned admiral");
    check(view.at("trade_pp")==10,"escort uses diplomacy and harbor size");
    auto market=wc::economy_snapshot(w,cfg);
    auto gain=[](const json& snap){return snap.at("forecast").at("routes").at("A>B").at("player_profit_exact").get<double>();};
    check(gain(market)>gain(before) && gain(before)>0,"escort increases real route profits");
    near(market["owners"]["A"]["maritime_upkeep"],.30,"monthly cost");
    auto saved=json::parse(w.dump());
    sea::reconcile(saved,cfg);
    check(sea::view(saved,"A",cfg)==view,"orders survive save/load");
    wc::freeze_economy_ready(w,cfg,2);
    check(submit(post("A",who,"","recall")),"recall free");
    const auto receipt=wc::collect_economy_country_ready(w,cfg,"A",2);
    near(receipt.at("maritime_upkeep"),.30,"recalling after freeze still bills once");
    near(receipt.at("maritime_dues"),view.at("dues"),"frozen port receipts");
    near(c.at("treasury"),440.+receipt.at("net").get<double>(),"posted net credited once");
    check(!wc::collect_economy_country_ready(w,cfg,"A",2).at("ok"),"no duplicate payday");
    check(submit(post("A",who,"patrol")),"patrol active");
    sea::month(w,3,cfg);
    check(p.at("unrest")<20. && w.at("countries").at("B").at("jp_maritime").at("B").at("mission")=="patrol","patrol calms a port and AI protects its own");
    const auto snapshot=w;
    sea::month(w,3,cfg);
    check(w==snapshot,"month guard");
    check(submit(post("A",who,"fishing")),"fishing active");
    const auto dues=sea::totals(w,cfg,"A").dues;
    p["buildings"]["Fishery"]=3;
    check(sea::totals(w,cfg,"A").dues>dues,"fisheries improve catch");
    p["controller"]="B";
    check(sea::totals(w,cfg,"A").upkeep==0. && sea::totals(w,cfg,"A").dues==0.,"occupation immediately suspends receipts and charges");
    reject(escort);
    sea::reconcile(w,cfg);
    check(!c.contains("jp_maritime"),"cancel occupied port");
    p["controller"]="A";
    for(const string port:{"C","D"})w["provinces"][port]=p;
    check(submit(escort),"reappoint after liberation");
    reject(post("C",who,"patrol"));
    for(const string port:{"C","D"}){
        const string extra=sea::hire(w,"A",cfg).at("person");
        w["people"]["records"][extra]["skills"]["diplomatic"]=6;
        reject(post("A",extra,"patrol"));
        check(submit(post(port,extra,"escort")),"new port new officer");
    }
    check(!sea::hire(w,"A",cfg).at("ok") && sea::totals(w,cfg,"A").trade==18,"officer and trade caps");
    person["alive"]=false;
    w["provinces"]["C"]["buildings"].erase("Harbor");
    w["provinces"]["D"]["owner"]="B";
    sea::reconcile(w,cfg);
    check(!c.contains("jp_maritime"),"death, demolition and cession end posts");
    w["id"]="world_1400";
    const auto foreign=w;
    sea::month(w,5,cfg);
    check(!sea::hire(w,"A",cfg).at("ok") && !submit(escort) && w==foreign,"Japan only");
    campaign();
    std::cout<<"PASS "<<checks<<" maritime checks\n";
}catch(const std::exception& e){std::cerr<<"FAIL "<<e.what()<<'\n';return 1;}
