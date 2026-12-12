// Standalone C++20 regression. Run from the game directory.
#include "native_test_support.hpp"
#include <cmath>

namespace md = wc::military_detail;
using std::string;

struct Expected {
    string id;
    int gold,training,march;
    double fire,shock;
    string group;
    std::vector<string> tech;
};

// Independent copy of the proposed base values. In particular these are final
// gold prices before inflation/discounts, not the legacy raw equipment costs.
static const Expected roster[]={
    {"infantry",         14, 10,10,.78,1.16,"infantry",{}},
    {"militia",           7,  5,12,.30,.65, "infantry",{}},
    {"light_infantry",   12, 15, 8,.65,.95, "infantry",{"JP_MIL_01"}},
    {"spearmen",         18, 20,10,.45,1.45,"infantry",{"JP_MIL_01"}},
    {"pikemen",          22, 30,11,.35,1.65,"infantry",{"JP_MIL_04"}},
    {"heavy_infantry",   32, 50,12,.55,1.85,"infantry",{"JP_IND_04"}},
    {"elite_infantry",   45, 75,10,.90,2.10,"infantry",{"JP_MIL_03"}},
    {"archers",          16, 30,10,1.15,.45,"ranged",{}},
    {"crossbowmen",      23, 25,11,1.35,.40,"ranged",{"JP_IND_03","JP_ECO_03"}},
    {"matchlock",        30, 45,10,1.52,.82,"ranged",{"JP_MIL_07"}},
    {"musketeers",       42, 60,11,1.95,.65,"ranged",{"JP_MIL_07","JP_IND_08"}},
    {"pike_and_shot",    48, 75,11,1.65,1.6,"ranged",{"JP_MIL_08","JP_ECO_07"}},
    {"cavalry",          30, 60, 5,.42,1.65,"cavalry",{}},
    {"light_cavalry",    24, 40, 4,.50,1.25,"cavalry",{"JP_MIL_02"}},
    {"horse_archers",    35, 75, 5,1.25,1.1,"cavalry",{"JP_MIL_03","JP_ECO_03"}},
    {"heavy_cavalry",    55,100, 7,.25,2.35,"cavalry",{"JP_MIL_04","JP_IND_04"}},
    {"mounted_gunners",  48, 80, 6,1.45,1.05,"cavalry",{"JP_MIL_07","JP_MIL_06"}},
    {"artillery",        43,120,15,1.55,.35,"artillery",{"JP_IND_06"}},
    {"field_artillery",  60,100,12,2.00,.25,"artillery",{"JP_IND_06","JP_MIL_07"}},
    {"siege_artillery",  90,180,22,3.00,.10,"artillery",{"JP_IND_08","JP_ECO_07"}},
    {"dutch_musketeers", 72, 90,11,2.40,.85,"ranged",{}}
};

static void require(bool ok,const string& label) {
    check(ok,label.c_str());
}

static void near(double got,double want,const string& label) {
    require(std::abs(got-want)<1e-8,label+" got "+std::to_string(got)+", expected "+std::to_string(want));
}

static json fixture() {
    static const json ruleset=read("data/content/battle_rules.json");
    json w={{"id","japan_1400"},{"day",1},{"player_tag","A"},{"date",{{"year",1400},{"month",1},{"day",1}}},
        {"battle_rules",ruleset},{"military",{{"initial_armies_seeded",true},{"rng_state",235}}}};
    for(const string tag:{"A","B"}){
        w["countries"][tag]={{"capital",tag},{"treasury",5000.},{"technologies",json::array()}};
        w["provinces"][tag]={{"owner",tag},{"controller",tag},{"terrain","Plains"},{"habitable",true},
            {"resource","rice"},{"buildings",{{"Farm",10},{"Armory",24}}},{"neighbors",json::array({"F"})}};
    }
    w["provinces"]["F"]={{"owner","Neutral"},{"controller","Neutral"},{"terrain","Plains"},
        {"habitable",true},{"neighbors",{"A","B"}}};
    for(auto& u:wc::japan_units::all)for(const auto* name:{u.site,u.second_site})
        if(*name && string(name)!="Armory") w["provinces"]["A"]["buildings"][name]=1;
    w["provinces"]["A"]["dutch_settlement"]={{"months",12},{"founded",true}};
    wc::military_initialize(w);
    return w;
}

static void war(json& w) {
    auto& m=w["military"];
    const auto key=md::pair("A","B");
    m["relations"][key]={{"status","war"}};
    m["wars"][key]={{"a","A"},{"b","B"},{"attacker","A"},{"defender","B"},{"declaration_id",key},
        {"active",true},{"battle_score",0.},{"casualties",{{"A",0},{"B",0}}}};
}

static void recruitment(const json& initial,const string& id,bool allowed) {
    for(const bool targeted:{false,true}){
        auto w=initial;
        const auto army=md::create(w,"A","A","infantry");
        const auto result=targeted?wc::military_queue_army_recruits(w,"A",army,{{id,1}}):
            wc::military_queue_recruit(w,"A","A",id);
        const auto& queue=w.at("countries").at("A").at("recruitment_queue");
        const auto label=id+(targeted?" targeted":" local");
        require(result.at("ok")==allowed,label+": "+result.value("message",""));
        if(allowed){
            require(queue.size()==1 && queue.at(0).at("unit")==id,label+" queues the correct type");
            require(queue.at(0).value("reinforce_army","")==(targeted?army:""),label+" preserves its assignment");
        }else{
            require(queue.empty() && !result.value("message","").empty(),label+" explains lock without queuing");
        }
    }
}

static void catalogue() {
    const auto start=fixture();
    const auto summary=wc::military_summary(start,"A");
    const auto& rows=summary.at("unit_roster");
    check(rows.is_array() && rows.size()==21,"Twenty-one Japan unit choices");
    std::map<string,json> by_id;
    std::set<string> codes;
    for(const auto& row:rows){
        const auto id=row.at("id").get<string>();
        require(by_id.emplace(id,row).second,id+" unique roster entry");
        require(row.at("name")!="" && row.at("code")!="" && codes.insert(row.at("code").get<string>()).second,
            id+" name and distinct battle code");
    }
    auto other=start;
    other["id"]="world_1400";
    check(!wc::military_summary(other,"A").contains("unit_roster"),"No Japan roster on World");
    for(const auto& u:roster){
        const auto& r=by_id.at(u.id);
        const auto spec=md::unit(u.id);
        require(r.at("group")==u.group,u.id+" group");
        require(r.at("days")==u.training && spec.training==u.training,u.id+" training days");
        require(r.at("travel")==u.march && spec.travel==u.march,u.id+" march days");
        near(r.at("fire"),u.fire,u.id+" displayed Fire");
        near(r.at("shock"),u.shock,u.id+" displayed Shock");
        near(r.at("gold"),u.gold,u.id+" displayed base price");
        near(md::recruitment_price(start,start.at("countries").at("A"),"A",u.id,spec),u.gold,u.id+" actual base price");
        require(r.at("available")==u.tech.empty() && (r.at("reason")=="")==u.tech.empty(),u.id+" starting lock");
        recruitment(start,u.id,u.tech.empty());
        recruitment(other,u.id,u.id=="infantry" || u.id=="cavalry" || u.id=="artillery");
        if(u.tech.empty())continue;
        auto late=start;
        late["date"]["year"]=1600;
        late["countries"]["A"]["technologies"]=u.tech;
        recruitment(late,u.id,true);
        const auto& model=*wc::japan_units::find(u.id);
        for(const auto* site:{model.site,model.second_site})if(*site) {
            auto missing=late;
            missing["provinces"]["A"]["buildings"].erase(site);
            recruitment(missing,u.id,false);
        }
        for(std::size_t missing=0;missing<u.tech.size();++missing){
            auto partial=late;
            partial["countries"]["A"]["technologies"].erase(missing);
            recruitment(partial,u.id,false);
        }
    }
    recruitment(start,"unknown",false);
    auto legacy=start;
    legacy["countries"]["A"]["jp_tech_effects"]["unlock_matchlock_units"]=1;
    recruitment(legacy,"matchlock",true);
}

static void training() {
    for(const auto& u:roster){
        auto w=fixture();
        w["date"]["year"]=1600;
        w["countries"]["A"]["technologies"]=u.tech;
        const auto army=md::create(w,"A","A","infantry");
        const auto order=wc::military_queue_army_recruits(w,"A",army,{{u.id,1}});
        require(order.at("ok"),u.id+" queued for training");
        // A dirt road at the capital delivers exactly one training day per tick.
        for(int elapsed=1;elapsed<u.training;++elapsed)wc::military_tick(w,1+elapsed);
        const auto& country=w.at("countries").at("A");
        require(country.at("recruitment_queue").at(0).at("training_days")==u.training-1 &&
                country.at("treasury")==5000.,u.id+" no early completion or payment");
        wc::military_tick(w,1+u.training);
        require(country.at("recruitment_queue").empty() && country.at("treasury")==5000.-u.gold,
            u.id+" completes and charges its quoted price");
        const auto& host=w.at("military").at("armies").at(army);
        require(md::men(host)==400 && host.at("regiments").back().at("unit")==u.id,u.id+" joins receiving army");
    }

    auto old=fixture();
    auto pending=md::recruitment_order(old,"A","artillery",1);
    pending["training_days"]=119;
    old["countries"]["A"]["recruitment_queue"].push_back(pending);
    auto loaded=json::parse(old.dump());
    wc::military_tick(loaded,2);
    check(loaded.at("military").at("armies").at("army-1").at("composition").at("artillery")==1,
        "Grandfathered artillery finishes without the new technology");
    check(!wc::military_queue_recruit(loaded,"A","A","artillery").at("ok").get<bool>(),
        "A previous artillery order does not unlock additional orders");
}

// Hold the dice, terrain, strength and starting morale constant. Compare
// unrounded pressure against infantry in each phase, without passive losses.
static std::pair<double,double> duel(const string& id,bool bonus) {
    auto w=fixture();
    war(w);
    auto& cfg=w["battle_rules"]["japan_phases"];
    cfg["casualties"]=0.;
    cfg["daily_pressure"]=0.;
    if(bonus)w["countries"]["A"]["jp_tech_effects"]["firearm_attack_pct"]=9;
    const auto a=md::create(w,"A","F",id),b=md::create(w,"B","F","infantry");
    auto& m=w["military"];
    double fire=0.,shock=0.;
    for(int day=1;day<=4;++day) {
        m["current_day"]=day;
        for(auto& army:m["armies"])army["regiments"][0]["morale"]=1.;
        md::fight(w,"F",{a,b});
        const auto& battle=m.at("battles").at("F");
        if(day==1)fire=battle.at("daily_damage").at("reg-2").at("morale");
        if(day==4)shock=battle.at("daily_damage").at("reg-2").at("morale");
    }
    return {fire,shock};
}

static void combat() {
    const auto baseline=duel("infantry",false);
    check(baseline.first>0 && baseline.second>0,"Control regiment participates in both phases");
    for(const auto& u:roster){
        const auto [fire,shock]=duel(u.id,false);
        const double exposed=u.group=="artillery"?.55:1.;
        near(fire/baseline.first,exposed*u.fire/.78,u.id+" effective Fire");
        near(shock/baseline.second,exposed*u.shock/1.16,u.id+" effective Shock");
        const auto boosted=duel(u.id,true);
        const bool eligible=u.id=="matchlock" || u.id=="pike_and_shot" || u.id=="musketeers" ||
            u.id=="dutch_musketeers" || u.id=="mounted_gunners";
        near(boosted.first/fire,eligible?1.09:1.,u.id+" specific research bonus");

        auto w=fixture();
        war(w);
        // Put the tested unit first, so position is determined by its actual role.
        const auto a=md::create(w,"A","F",u.id);
        const auto line=md::create(w,"A","F","infantry",4);
        const auto enemy=md::create(w,"B","F","infantry");
        md::fight(w,"F",{a,line,enemy});
        const auto& battle=w.at("military").at("battles").at("F");
        const auto& side=battle.at("sides").at(0);
        const bool horse=u.group=="cavalry",battery=u.group=="artillery";
        require(side.at(battery?"back":"front").at(horse?6:4)=="reg-1",u.id+" family placement");
        bool acted=false;
        for(const auto& roll:battle.at("history").back().at("dice"))if(roll.at("unit")=="reg-1"){
            acted=roll.at("target")=="reg-6" && roll.at("rear")==battery && roll.at("flanking")==horse;
        }
        require(acted,u.id+" front, flank or support attack");
        md::validate_battle_formations(json::parse(w.dump()));
    }
}

static void mixed_army() {
    auto w=fixture();
    std::vector<string> keys;
    for(const auto& u:roster)keys.push_back(md::create(w,"A","A",u.id));
    check(wc::military_merge(w,"A",keys).at("ok"),"Merge a mixed roster");
    w=json::parse(w.dump());
    const auto& armies=w.at("military").at("armies");
    const auto& parent=armies.at(keys.front());
    for(const auto& u:roster)require(parent.at("composition").at(u.id)==1,u.id+" retained through merge and serialization");
    check(md::travel_days(w,parent,"A","F")==18,"Mixed march uses slowest travel time on plains");
    const json selection={{"militia",1},{"pike_and_shot",1},{"mounted_gunners",1},{"siege_artillery",1},{"dutch_musketeers",1}};
    const auto split=wc::military_split(w,"A",keys.front(),selection);
    check(split.at("ok"),"Split a selection containing all four families");
    const auto& child=armies.at(split.at("army_id").get<string>());
    check(md::men(child)==1000 && md::men(parent)==3200,"Mixed split conserves strength");
    for(const auto& u:roster){
        const bool taken=selection.contains(u.id);
        require(child.at("composition").value(u.id,0)==int(taken) &&
                parent.at("composition").value(u.id,0)==int(!taken),u.id+" split by exact type");
    }
}

static void local_sites() {
    auto w=fixture();
    auto& p=w["provinces"]["A"];
    const auto army=md::create(w,"A","A","infantry");
    p["neighbors"]=json::array({"D"});
    auto extra=p;
    extra["buildings"]={{"Farm",10}};
    extra["neighbors"]=json::array({"A"});
    w["provinces"]["D"]=extra;
    auto& c=w["countries"]["A"];
    c["technologies"]=json::array({"JP_MIL_01"});
    auto& queue=c["recruitment_queue"];
    const auto mixed=wc::military_queue_army_recruits(w,"A",army,{{"militia",1},{"spearmen",1}});
    check(mixed.at("ok") && queue.size()==2 && queue.at(0).at("province")=="D" &&
          queue.at(1).at("province")=="A","Levy leaves the sole Yari School for the second model");
    const auto orders=queue;
    check(!wc::military_queue_army_recruits(w,"A",army,{{"militia",1}}).at("ok").get<bool>() &&
        queue==orders,"Occupied training slots are never double booked");
    queue=json::array();
    check(!wc::military_queue_army_recruits(w,"A",army,{{"spearmen",2}}).at("ok").get<bool>() &&
        queue.empty(),"Missing second site rejected atomically");
    check(wc::military_queue_army_recruits(w,"A",army,{{"militia",1}}).at("ok") &&
          queue.at(0).at("province")=="A","Closest eligible site");
    queue=json::array();
    w["provinces"]["D"]["buildings"]["Archery School"]=1;
    p["buildings"].erase("Archery School");
    check(wc::military_queue_army_recruits(w,"A",army,{{"archers",1}}).at("ok") &&
          queue.at(0).at("province")=="D","A nearby province with no school is bypassed");
    const int limit=md::force_capacity(w,"A");
    w["provinces"]["D"]["buildings"].erase("Archery School");
    check(md::force_capacity(w,"A")==limit-100,"Building loss reduces army limit");
    wc::military_tick(w,2);
    check(queue.size()==1 && queue.at(0).at("training_days")==0,"Training paused after the school is lost");
    w["provinces"]["D"]["buildings"]["Archery School"]=1;
    wc::military_tick(w,3);
    check(queue.at(0).at("training_days")>0,"Training resumes at restored site");
    w["provinces"]["D"]["controller"]="B";
    check(md::force_capacity(w,"A")==limit-100,"Occupied facilities do not add force capacity");
    for(const auto& row:wc::military_summary(w,"A").at("unit_roster").get<json::array_t>())
        if(row.at("id")=="archers") check(row.at("sites")==0,"No occupied school in roster");
}

static void dutch_costs_and_ai() {
    auto w=fixture();
    auto& p=w["provinces"]["A"];
    p["buildings"]={{"Artificial Island",1}};
    w["date"]["day"]=wc::japan_recruitment_day("A");
    w["military"]["ai_war_enabled"]=false;
    w["countries"]["A"]["manpower"]=600;
    auto forces=w;
    md::create(forces,"A","A","dutch_musketeers",5);
    near(wc::military_monthly_upkeep(forces,"A"),26.,"Dutch military upkeep");
    near(wc::economy_military_upkeep(forces,"A"),26.,"Dutch finance upkeep");

    // With two infantry, the next AI choice is ranged. Only an island is
    // available, so this also exercises fallback to the levy when locked.
    md::create(w,"A","A","infantry",2);
    const auto recruited=[](json world){
        wc::military_ai_step(world,"B");
        const auto& orders=world.at("countries").at("A").at("recruitment_queue");
        return orders.size()==1 && orders.at(0).at("unit")=="dutch_musketeers";
    };
    check(recruited(w),"A solvent AI can train Dutch Musketeers");
    w["countries"]["A"]["treasury"]=90.;
    check(!recruited(w),"AI retains its upkeep reserve");
    w["countries"]["A"]["treasury"]=5000.;
    p.erase("dutch_settlement");
    check(!recruited(w),"AI cannot recruit before settlement");
}

static void dutch_sites() {
    const string unit="dutch_musketeers";
    const auto row=[&](const json& w){
        const auto report=wc::military_summary(w,"A");
        for(const auto& r:report.at("unit_roster"))if(r.at("id")==unit)return r;
        throw std::runtime_error("Missing Dutch regiment");
    };
    const auto invalid=[](const json& w){
        try { md::validate_dutch_units(w); }
        catch(const std::invalid_argument&) { return true; }
        return false;
    };
    auto w=fixture();
    auto& p=w["provinces"]["A"];
    p["buildings"]={{"Artificial Island",1}};
    p.erase("dutch_settlement");
    recruitment(w,unit,false);
    p["dutch_settlement"]={{"months",11},{"founded",false}};
    recruitment(w,unit,false);
    check(row(w).at("sites")==0,"An unfinished settlement cannot train troops");
    check(wc::dutch::arrive(w,"A",p,365,false),"The twelfth controlled month opens the site");
    recruitment(w,unit,true);
    const auto card=row(w);
    check(card.at("sites")==1 && card.at("free_sites")==1 && card.at("site_ids")==json::array({"A"}) &&
        card.at("requires").empty() && card.at("buildings")==json::array({"Artificial Island"}),
        "A settled island is sufficient without research, schools or a harbor");
    near(card.at("upkeep"),5.2,"Dutch monthly cost");
    near(card.at("daily"),.25,"Dutch daily provisions");
    p["controller"]="B";
    recruitment(w,unit,false);
    check(row(w).at("sites")==0,"Occupation blocks Dutch recruitment");
    p["controller"]="A";
    p["buildings"].erase("Artificial Island");
    recruitment(w,unit,false);
    auto& island=w["provinces"]["D"];
    island=p;
    island["neighbors"]=json::array({"A"});
    island["buildings"]["Artificial Island"]=1;
    p["neighbors"]=json::array({"D"});
    p.erase("dutch_settlement");
    p["buildings"]["Artificial Island"]=1;
    const auto army=md::create(w,"A","A","infantry");
    const auto local=wc::military_queue_recruit(w,"A","A",unit);
    check(!local.at("ok").get<bool>() && local.value("message","").find("Dutch settlement")!=string::npos,
          "Another province's settlement never opens the local button");
    check(wc::military_queue_army_recruits(w,"A",army,{{unit,1}}).at("ok") &&
          w["countries"]["A"]["recruitment_queue"][0].at("province")=="D",
          "Army orders skip a closer unsettled island");
    check(row(w).at("free_sites")==0 && row(w).at("sites")==1,"Army menu sees a busy site");
    check(!wc::military_queue_army_recruits(w,"A",army,{{unit,1}}).at("ok").get<bool>(),
          "Cannot reserve the only settled island twice");
    island["controller"]="B";
    auto restored=json::parse(w.dump());
    md::validate_dutch_units(restored);
    wc::military_tick(restored,2);
    check(restored.at("countries").at("A").at("recruitment_queue")[0].at("training_days")==0,
          "Occupied training is paused after a reload");
    restored["provinces"]["D"]["controller"]="A";
    restored["provinces"]["D"].erase("dutch_settlement");
    check(invalid(restored),"A pending Dutch order needs a valid settlement in its save");
    restored["countries"]["A"]["recruitment_queue"][0].erase("local_training");
    wc::military_tick(restored,3);
    check(restored.at("countries").at("A").at("recruitment_queue")[0].at("training_days")==0,
          "Omitting local_training cannot bypass the charter check");
    restored["countries"]["A"]["recruitment_queue"]=json::array();
    md::create(restored,"A","A",unit);
    md::validate_dutch_units(restored);
    restored["id"]="world_1400";
    check(invalid(restored),"Dutch regiments cannot be smuggled into World saves");
}

int main() try {
    catalogue();
    local_sites();
    dutch_sites();
    dutch_costs_and_ai();
    training();
    combat();
    mixed_army();
    std::cout<<"Japan roster: "<<checks<<" checks passed\n";
    return 0;
} catch(const std::exception& e) {
    std::cerr<<e.what()<<'\n';
    return 1;
}
