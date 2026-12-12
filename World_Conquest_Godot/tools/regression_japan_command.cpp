// Standalone Japan commander progression, conservation and observation tests.
#include "native_test_support.hpp"
namespace md=wc::military_detail;
namespace jc=md::japan_command;
using std::string;

static json fixture(){
    const auto map=read("data/scenarios/japan_1400/map.json");
    json w={{"id","japan_1400"},{"battle_rules",read("data/content/battle_rules.json")},{"day",1},{"player_tag","A"},
        {"military",{{"initial_armies_seeded",true},{"ai_war_enabled",false}}}};
    for(const string key:{"field","a","b"}){
        auto& p=w["provinces"][key];
        p=map.at("provinces").at("JPN-000632");
        p["owner"]=p["controller"]=key=="field"?"Neutral":key=="a"?"A":"B";
        p["buildings"]=json::object();
        p["neighbors"]=key=="field"?json::array({"a","b"}):json::array({"field"});
    }
    for(const string tag:{"A","B","C"})w["countries"][tag]={{"capital",tag=="A"?"a":"b"},{"treasury",800.}};
    wc::military_initialize(w);
    auto& m=w["military"];
    m["relations"]["A|B"]={{"status","war"}};
    m["wars"]["A|B"]={{"a","A"},{"b","B"},{"active",true},{"declaration_id","A|B"},{"casualties",{{"A",0},{"B",0}}}};
    for(const string tag:{"A","B"}){
        const auto army=md::create(w,tag,"field","infantry",5);
        auto hire=wc::nation_hire_general(w,json::object(),tag,1,json::array({1,1,2,1}));
        check(hire.at("ok"),"Can hire commander");
        check(wc::nation_assign_general(w,json::object(),tag,army,hire.at("general")).at("ok"),"Can assign commander");
        w["intelligence"]["observers"][tag]["visible"]=json::array({"field"});
    }
    return w;
}
static void fight_day(json& w,int day){
    w["day"]=day;
    w["military"]["current_day"]=day;
    md::fight(w,"field",{"army-1","army-2"});
}
int main()try{
    auto w=fixture();
    auto& leaders=w["nation"]["leaders"];
    auto& career=leaders["general-00001"]["jp_command"];
    check(career.at("rank")==1&&career.at("next_xp")==18,"Initial rank");
    auto old=w;
    old["nation"]["leaders"]["general-00001"].erase("jp_command");
    wc::nation_initialize(old,json::object());
    check(w==old,"Deterministic old-save upgrade without random draws");
    const auto observer_view=wc::intelligence_view(w,"A");
    check(observer_view.at("armies").size()==2,"Sighted armies");
    for(const auto& record:observer_view.at("armies"))
        check(record.contains("jp_command")== (record.at("owner")=="A"),"No commander leak in public army snapshots");
    auto foreign=old;
    foreign["id"]="world_1400";
    foreign["nation"]["leaders"]["general-00001"].erase("jp_command");
    wc::nation_initialize(foreign,json::object());
    check(!foreign["nation"]["leaders"]["general-00001"].contains("jp_command"),"Other maps unchanged");
    auto practice=career;
    for(int threshold:{18,50,100,180}){
        const int before=practice["rank"];
        jc::award(w,leaders["general-00001"],practice,threshold-md::number(practice,"xp"));
        check(practice["rank"]==before+1,"Promotion at intended threshold");
    }
    check(practice.at("next_xp")==0&&practice.at("resistance_pct")==6.,"Rank capped");
    for(int trait=0;trait<8;++trait){
        practice["trait_index"]=trait;
        json side={{"jp_command",practice},{"stratagem",practice["preferred"]}};
        const auto fx=jc::modifiers(side,trait!=1,trait!=5);
        check(fx.attack>1.||fx.defense>1.||fx.reserve<1.||fx.pressure>1.||fx.morale_loss<.94,"Every trait affects combat");
    }
    auto& catalog=w["battle_rules"]["stratagems"];
    for(const auto& record:{career,practice}){
        json side={{"jp_command",record}};
        int hits=0;
        for(int i=0;i<2000;++i){
            md::japan_combat::phase_roll(w,side,catalog,true);
            if(side["stratagem"]==record["preferred"])++hits;
        }
        check(record["rank"]==1?(hits>566&&hits<770):(hits>770&&hits<950),"Preferred stratagem weight");
        for(const auto& plan:catalog.items())if(plan.key()!=record.at("preferred").get<string>()){
            side["stratagem_pool"]=json::array({plan.key()});
            md::japan_combat::phase_roll(w,side,catalog,true);
            check(side["stratagem"]==plan.key(),"Respect restricted tactical pool");
        }
    }
    career["xp"]=17;
    fight_day(w,1);
    check(career["xp"]==19&&career["rank"]==2&&career["battles"]==1&&career["days"]==1,"Player promotes in battle");
    check(leaders["general-00002"]["jp_command"]["xp"]==2,"AI receives the same XP");
    const auto first=w;
    fight_day(w,1);
    check(first==w,"No duplicate XP or rerolls");
    auto copy=json::parse(w.dump());
    const auto strat=w["military"]["battles"]["field"]["sides"][0].at("stratagem");
    fight_day(w,2);fight_day(copy,2);
    check(copy==w,"Restored battle and command resolve identically");
    auto& battle=w["military"]["battles"]["field"];
    check(battle["sides"][0]["stratagem"]==strat,"Promotion does not reroll a held strategy");
    check(battle["sides"][0]["jp_command"]["rank"]==2,"New trait enters next day");
    check(!wc::battle_report(w,"A","field")["units"].empty(),"Participant sees deployed units");
    check(!wc::battle_report(w,"C","field").at("ok"),"No sight means no report");
    w["intelligence"]["observers"]["C"]["visible"]=json::array({"field"});
    auto view=[&](){auto r=wc::battle_report(w,"C","field");
        check(r.at("public_only")&&r.at("units").empty()&&r["battle"]["history"].empty(),"Public reports never leak combat log or units");
        return r["battle"]["sides"][0];};
    check(!view().contains("observation"),"Distant viewer sees only banners");
    auto other=md::create(w,"C","a","infantry",1);
    auto& observer=w["military"]["armies"][other];
    observer["leader_skills"]["maneuver"]=2;
    observer["general_id"]="scout";
    auto intel=view().at("observation");
    check(intel.at("source")=="Field scouts"&&!intel.contains("commander")&&intel["high"].get<int>()-intel["low"].get<int>()==499,"Only coarse scouting estimates");
    observer["leader_skills"]["maneuver"]=1;
    check(!view().contains("observation"),"Insufficient scouting skill");
    w["provinces"]["field"]["controller"]="C";
    w["provinces"]["field"]["buildings"]["Fort"]=1;
    check(view()["observation"]["source"]=="Castle watch","Controlled fort observes the field");
    w["military"]["relations"]["A|C"]["status"]="alliance";
    intel=view().at("observation");
    check(intel.at("source")=="Allied dispatch"&&intel.contains("commander")&&intel.contains("stratagem"),"Allied side reports command");
    auto& army=w["military"]["armies"]["army-1"];
    const auto morale=md::morale(army);
    w["people"]["records"]["person"]={{"alive",true},{"leader_id","general-00001"},{"country","A"},{"name","Commander"}};
    wc::people::kill(w,"person");
    wc::people::kill(w,"person");
    check(leaders["general-00001"]["retired"]&&!army.contains("general_id")&&!w["nation"]["assignments"].contains("army-1"),"Commander death clears service and active assignment");
    check(std::abs(morale-md::morale(army)-.04)<1e-8,"Loss of command disrupts assigned army");
    check(battle["sides"][0].at("command_lost")&&!battle["sides"][0].contains("jp_command"),"No phantom trait after death");
    auto& resolved=copy["military"]["battles"]["field"];
    resolved["status"]="resolved";
    auto finish=[&](){md::japan_remember_battle(copy,resolved,{"army-1"});};
    finish();finish();
    const auto& veteran=copy.at("nation").at("leaders").at("general-00001").at("jp_command");
    check(veteran["wins"]==1&&veteran["xp"]==25,"Winner XP granted once");
    std::cout<<"PASS "<<checks<<" Japan commander checks\n";
}catch(const std::exception& e){std::cerr<<e.what()<<'\n';return 1;}
