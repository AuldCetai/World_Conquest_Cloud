// Build as a standalone C++20 test and run from the game directory.
#include "native_test_support.hpp"
#include <cmath>

namespace md = wc::military_detail;
namespace roads = wc::japan_roads;
using std::string;

static bool close_to(double a,double b) { return std::abs(a-b)<1.e-8; }

// Capital -- pass -- garrison. One damaged regiment, one almost full,
// and one destroyed. The pass is the only way through.
static json corridor(const string& scenario="japan_1400") {
    json w={{"id",scenario},{"player_tag","A"},{"economy_mode","trade_type_1"},{"day",1},
        {"military",{{"initial_armies_seeded",true},{"ai_war_enabled",false}}}};
    for(const string tag:{"A","B"})
        w["countries"][tag]={{"name",tag},{"treasury",1000.},{"capital",tag=="A"?"home":"other"}};
    for(const string id:{"home","pass","post","other"}) {
        const string tag=id=="other"?"B":"A";
        w["provinces"][id]={{"owner",tag},{"controller",tag},{"resource","food"},{"habitable",true},
            {"terrain","Plains"},{"vegetation","Grassland"},{"buildings",{{"Farm",20}}}};
    }
    auto& p=w["provinces"];
    p["home"]["neighbors"]={"pass"};
    p["pass"]["neighbors"]={"home","post"};
    p["post"]["neighbors"]={"pass"};
    wc::military_initialize(w);
    const auto key=md::create(w,"A","post","infantry",3);
    auto& army=w["military"]["armies"].at(key);
    for(auto& regiment:army["regiments"])regiment["morale"]=.5;
    army["regiments"][0]["men"]=120;
    army["regiments"][1]["men"]=199;
    army["regiments"][2]["men"]=0;
    md::update(army);
    w["countries"]["A"]["manpower"]=500;
    return w;
}

static auto line(const json& w) { return md::SupplyAtlas{}.line(w,"A","post"); }
static json& unit(json& w) { return w.at("military").at("armies").at("army-1"); }
static void set_grade(json& w,int grade) {
    for(const string id:{"home","pass","post"})w["provinces"][id]["road_upgrade"]=grade;
}

static void connections() {
    auto w=corridor();
    auto& p=w["provinces"];
    auto& pass=p["pass"];
    const auto dirt=line(w);
    check(dirt.links==2 && dirt.improved==0 && close_to(dirt.ratio,1./1.055),"Two controlled links supply the garrison");
    pass["controller"]="B";
    check(!line(w).ratio,"Foreign control breaks supply without access");
    check(!roads::purchase(w,"A","pass",1).at("ok").get<bool>(),"Occupied roads cannot be upgraded");
    check(!wc::military_replenish(w,"A","army-1").at("ok").get<bool>(),"A cut-off army cannot start replacements");
    auto& relation=w["military"]["relations"][md::pair("A","B")];
    relation["status"]="alliance";
    check(line(w).links==2,"Allied passage restores the route");
    relation["status"]="peace";
    relation["access_until"]=10;
    check(line(w).links==2,"A valid transit agreement permits deliveries");
    relation["status"]="war";
    check(!line(w).ratio,"War overrides the transit agreement");
    pass["controller"]="A";
    pass["impassable"]=true;
    check(!line(w).ratio,"Impassable land is never a supply shortcut");
    pass.erase("impassable");
    p["home"]["controller"]="B";
    check(!line(w).ratio,"An occupied capital cannot dispatch replacements");
    p["home"]["controller"]="A";
    const auto& a=unit(w);
    auto days=[&](){return md::travel_days(w,a,"pass","post");};
    check(days()==8,"Ordinary infantry uses the terrain duration");
    pass["development"]["Infrastructure"]=6;
    p["post"]["development"]["Agriculture"]=6;
    check(days()==7 && line(w).ratio>dirt.ratio,"Natural paving improves supply and speed");
    set_grade(w,1);
    const auto post=line(w);
    check(days()==6 && post.improved==3 && close_to(post.ratio,1.45/1.055),"Post roads improve the whole corridor");
    set_grade(w,2);
    const auto highway=line(w);
    check(days()==5 && close_to(highway.ratio,1.9/1.055),"Imperial highway improves travel and deliveries again");
    pass.erase("road_upgrade");
    pass.erase("development");
    check(days()==6 && md::travel_days(w,a,"post","pass")==days(),"Mixed endpoint speed is symmetric");
    check(line(w).ratio> dirt.ratio && line(w).ratio<post.ratio,"A dirt bottleneck limits two premium endpoints");
    pass["controller"]="B";
    check(!line(w).ratio,"An upgrade does not bypass a hostile cut");
}

// Test the actual daily tick, accounting for national manpower recovery
// independently of regimental spending. Never charge for empty/full slots.
static void recovery() {
    for(int grade:{0,1,2}) {
        auto w=corridor();
        set_grade(w,grade);
        auto& a=unit(w);
        auto& c=w["countries"]["A"];
        c["inflation"]=20.;
        const auto service=line(w);
        check(wc::military_replenish(w,"A","army-1").at("ok"),"Orders accepted on a safe route");
        check(md::men(a)==319 && c["treasury"]==1000. && c["manpower"]==500,"An order itself spends nothing");
        for(int day=2;day<=6;++day) {
            const auto before=md::men(a);
            const int manpower=c["manpower"];
            const double treasury=c["treasury"],morale=md::morale(a);
            w["day"]=day;
            wc::military_tick(w,day);
            const int delivered=md::men(a)-before;
            const int recovered=std::min(md::number(c,"manpower_capacity"),manpower+md::number(c,"manpower_daily"));
            check(delivered>0 && recovered-md::number(c,"manpower")==delivered &&
                  wc::manpower::spent_today(c,day)==delivered,"Manpower usage equals the troops actually received");
            check(close_to(treasury-md::real(c,"treasury"),std::round(delivered*1.2)/100.),"Daily gold exact including inflation");
            check(close_to(md::morale(a)-morale,.02*service.ratio),"Better supply gives faster morale recovery");
            check(a["regiments"][1]["men"]==200 && a["regiments"][2]["men"]==0,"No overfill or revival of destroyed regiments");
            if(day==2)check(delivered==(grade==0?3:grade==1?5:6),"Road grades progressively increase delivery");
            wc::military_tick(w,day);
            check(md::men(a)==before+delivered && wc::manpower::spent_today(c,day)==delivered,"Repeating a day cannot double the delivery");
        }
        check(wc::military_replenish(w,"A","army-1").at("ok") && !a.contains("request_replacements") &&
              !a.contains("replacement_credit"),"A second order cancels remaining deliveries");
    }
    auto w=corridor();
    auto& a=unit(w);
    auto& c=w["countries"]["A"];
    check(wc::military_replenish(w,"A","army-1").at("ok"),"Replacement order before interruption");
    auto rest=[&](){md::SupplyAtlas atlas;md::japan_rest(w,a,atlas);};
    w["provinces"]["pass"]["controller"]="B";
    rest();
    check(md::men(a)==319 && close_to(md::morale(a),.503) && c["manpower"]==500 && c["treasury"]==1000.,
          "Cut-off troops recover slowly without replacements or charges");
    w["provinces"]["pass"]["controller"]="A";
    c["treasury"]=0.;
    rest();
    check(md::men(a)==319 && c["manpower"]==500,"No replacements or manpower charge without funds");
    c["treasury"]=100.;
    c["manpower"]=1;
    rest();
    check(md::men(a)==320 && c["manpower"]==0 && c["treasury"]==99.99,"Reconnected army can use its last reserve soldier");
    c["manpower"]=500;
    for(int i=0;i<40 && a.contains("request_replacements");++i)rest();
    check(md::men(a)==400 && !a.contains("request_replacements") && !a.contains("replacement_credit"),
          "A finished order clears automatically when all survivors are full");
}

static void campaign() {
    auto in=rules();
    in["command"]="start";
    wc::Simulation game;
    const string home="JPN-000632";
    check(game.request(in).at("ok"),"Actual Japanese campaign starts");
    auto save=game.request({{"command","save"}});
    auto& w=save["state"];
    w["countries"]["JASH"]["treasury"]=1000.;
    w["countries"]["JASH"]["inflation"]=10.;
    w["events"]["pending"]=json::array();
    const auto key=md::create(w,"JASH",home,"infantry");
    auto& a=w["military"]["armies"][key];
    a["regiments"][0]["men"]=100;
    a["regiments"][0]["morale"]=.5;
    md::update(a);
    in["command"]="load";
    in["save_json"]=save.dump();
    check(game.request(in).at("ok"),"Load logistics campaign");
    auto quote=[&](){return game.request({{"command","road_quote"},{"province",home}});};
    auto buy=[&](int level){return game.request({{"command","upgrade_road"},{"province",home},{"level",level}}).at("ok").get<bool>();};
    const auto first=quote();
    check(first.at("ok") && first.at("can_upgrade") && first.at("cost")==198. && first.at("extra_upkeep")==.6,
          "Quote includes inflation on purchase only");
    check(!buy(2) && buy(1) && !buy(1),"No skipped level and no duplicate purchase");
    const auto second=quote();
    check(second.at("level")==1 && second.at("cost")==495. && second.at("extra_upkeep")==1.2 &&
          second.at("tiers")[1].at("speed_percent")==35 && second.at("tiers")[2].at("trade_percent")==50,
          "Post road quote previews incremental upkeep and final benefits");
    check(buy(2) && !buy(2) && !quote().at("can_upgrade").get<bool>(),"Highest tier is final");
    check(game.request({{"command","replenish"},{"army",key}}).at("ok"),"Player orders gradual replacements");
    const auto paid=game.request({{"command","save"}});
    check(paid.at("state").at("countries").at("JASH").at("treasury")==307.,"Only accepted levels debit the treasury");
    const json next={{"command","advance"},{"days",1},{"compact_snapshot",true}};
    check(game.request(next).at("ok"),"First delivery day");
    const auto partial=game.request({{"command","save"}});
    const auto& after=partial.at("state").at("military").at("armies").at(key);
    check(md::men(after)==105 && close_to(after.at("replacement_credit"),.7),"Fractional delivery credit carried forward");
    in["save_json"]=partial.dump();
    wc::Simulation resumed;
    const auto snapshot=resumed.request(in);
    check(snapshot.at("ok") && snapshot.at("road_upgrades").at(home)==2,"Road grade survives real save/load");
    bool seen=false;
    for(const auto& item:snapshot.at("armies"))if(item.at("id")==key)
        seen=item.at("request_replacements") && item.at("supply_line").at("connected") &&
             close_to(item.at("supply_line").at("efficiency"),1.9);
    check(seen,"Owner sees actual capital supply and pending replacements after load");
    game.request(next);
    resumed.request(next);
    const auto uninterrupted=game.request({{"command","save"}}).at("state");
    const auto restored=resumed.request({{"command","save"}}).at("state");
    const auto& replay=restored.at("military").at("armies").at(key);
    check(md::men(replay)==111 && replay==uninterrupted.at("military").at("armies").at(key),
          "Reload preserves the fractional credit and the next delivery");
}

static void detachment_training() {
    for(int tier:{0,1,2}){
        auto w=corridor();
        set_grade(w,tier);
        w["provinces"]["post"]["buildings"]["Armory"]=10;
        auto order=md::recruitment_order(w,"post","infantry",1);
        order["reinforce_army"]="army-1";
        w["countries"]["A"]["recruitment_queue"]=json::array({order});
        for(int d=2;d<=6;++d)wc::military_tick(w,d);
        const auto& queued=w["countries"]["A"]["recruitment_queue"];
        check(queued.size()==1 && md::number(queued.at(0),"training_days")==static_cast<int>(5.*line(w).ratio),
              "Capital supply sets fractional training progress of detachments");
        const int training=md::number(queued.at(0),"training_days");
        w["provinces"]["pass"]["controller"]="B";
        wc::military_tick(w,7);
        check(md::number(queued.at(0),"training_days")==training,"A cut pass pauses incoming reinforcement training");
    }
}

static void other_scenarios() {
    for(const string id:{"world_1400","north_america"}) {
        auto w=corridor(id);
        auto& a=unit(w);
        check(!roads::quote(w,"A","pass").at("ok").get<bool>() && !roads::purchase(w,"A","pass",1).at("ok").get<bool>(),
              "Japanese road purchases unavailable elsewhere");
        set_grade(w,2);
        check(md::travel_days(w,a,"pass","post")==8,"Other maps retain original march times");
        w["day"]=2;
        wc::military_tick(w,2);
        check(close_to(md::morale(a),.52),"Other maps retain flat morale recovery");
        check(wc::military_replenish(w,"A","army-1").at("ok") && md::men(a)==400 &&
              !a.contains("request_replacements"),"Other maps retain instant replenishment");
    }
}

int main() try {
    connections();
    recovery();
    campaign();
    detachment_training();
    other_scenarios();
    std::cout << "PASS " << checks << " Japan logistics checks\n";
} catch(const std::exception& e) {
    std::cerr << "FAIL after " << checks << ": " << e.what() << '\n';
    return 1;
}
