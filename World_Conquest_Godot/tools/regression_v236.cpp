#include "native_test_support.hpp"
int main() try {
    auto input=rules();wc::Simulation simulation;input["command"]="start";
    auto started=simulation.request(input);check(started.at("ok"),"start");
    auto world=simulation.request({{"command","save"}}).at("state");
    const auto tag=std::string("JASH"),cap=world["countries"][tag]["capital"].get<std::string>();
    for(auto date:{"1399-12-31","1400-01-01","1400-01-02"}) {
        bool expected=std::string(date)>="1400-01-01";
        check(wc::campaign_events::eligible(world,tag,{{"past_date",date}})==expected,"inclusive past_date");
    }
    check(wc::campaign_events::eligible(world,tag,{{"min_date","1400-01-01"},{"past_date","1400-01-01"}}),"inclusive date bounds");
    check(!wc::campaign_events::eligible(world,tag,{{"min_date","1400-01-02"}}),"future min date");
    check(simulation.request({{"command","government"},{"government","military_dictatorship"}}).at("ok"),"government command");
    auto changed=simulation.request({{"command","snapshot"}});
    check(changed["military"]["manpower_daily"].get<int>()==started["military"]["manpower_daily"].get<int>()+10,"government summary bonus");
    auto save=simulation.request({{"command","save"}});save["state"]["countries"][tag]["manpower"]=0;save["state"]["events"]["pending"]=json::array();
    auto load=input;load["command"]="load";load["save"]=save;
    check(simulation.request(load).at("ok"),"save round trip");
    auto advanced=simulation.request({{"command","advance"},{"days",1}});
    check(advanced["military"]["manpower"].get<int>()==changed["military"]["manpower_daily"].get<int>(),"actual daily manpower bonus");

    auto capitals=world;
    std::string second;for(const auto& item:capitals["provinces"].items())if(item.key()!=cap&&item.value()["owner"]==tag&&wc::military_detail::land(item.value())){second=item.key();break;}
    check(!second.empty(),"capital fixture");capitals["provinces"][second]["development"]["Infrastructure"]=1000;
    capitals["provinces"][cap]["controller"]="JUES";wc::military_reconcile_capitals(capitals);
    check(capitals["countries"][tag]["capital"]==cap,"occupation preserves capital");
    capitals["provinces"][cap]["owner"]="JUES";wc::military_reconcile_capitals(capitals);
    check(capitals["countries"][tag]["capital"]==second,"ownership loss picks highest development");
    for(auto& p:capitals["provinces"])if(p["owner"]==tag)p["owner"]="JUES";
    wc::military_reconcile_capitals(capitals);check(capitals["countries"][tag]["capital"]=="","elimination removes capital");

    auto seen=world;seen["military"]["armies"]=json::object();seen["military"]["relations"]=json::object();
    wc::military_detail::create(seen,tag,cap,"infantry");
    auto enemy=wc::military_detail::create(seen,"JUES",cap,"infantry");
    auto ally=wc::military_detail::create(seen,"JTAK",cap,"infantry");
    auto neutral=wc::military_detail::create(seen,"JMOR",cap,"infantry");
    seen["military"]["relations"][wc::military_detail::pair(tag,"JUES")]["status"]="war";
    seen["military"]["relations"][wc::military_detail::pair(tag,"JTAK")]["status"]="alliance";
    wc::intelligence_update(seen);
    auto observations=wc::intelligence_view(seen);
    for(const auto& a:observations["armies"]) {
        auto id=a["id"].get<std::string>();
        if(id==enemy||id==neutral)check(!a.contains("men")&&!a.contains("regiments")&&!a.contains("leader_skills"),"foreign information redaction");
        if(id==enemy)check(a["hostile"]==true&&a["friendly"]==false,"hostile classification");
        if(id==ally)check(a["friendly"]==true&&a.contains("regiments"),"allied classification");
        if(id==neutral)check(a["friendly"]==false&&a["hostile"]==false,"neutral classification");
    }
    seen["military"]["relations"][wc::military_detail::pair(tag,"JUES")]["status"]="peace";
    auto peaceful=wc::intelligence_view(seen);
    for(const auto& a:peaceful["armies"])if(a["id"]==enemy)check(!a["hostile"].get<bool>(),"peace changes relation tint");

    auto ai=world;const std::string ai_tag="JUES";auto& ps=ai["provinces"];
    std::string home;for(auto& item:ps.items())if(item.value()["owner"]==ai_tag&&wc::military_detail::land(item.value())){home=item.key();break;}
    check(!home.empty(),"AI fixture");ps[home]["controller"]=ai_tag;ps[home]["cores"]=json::object();ps[home]["neighbors"]=json::array({cap});
    ps[cap]["claims"]=json::object();ps[cap]["cores"]=json::object();
    ai["nation"]["projects"]=json::object();ai["nation"]["leaders"]=json::object();ai["nation"]["assignments"]=json::object();
    ai["countries"][ai_tag]["treasury"]=1000.;
    auto army=wc::military_detail::create(ai,ai_tag,home,"infantry");
    wc::nation_ai_month_ready(ai,input["nation_rules"],ai_tag,1,1);
    check(ai["nation"]["projects"].contains("core:"+ai_tag+":"+home),"AI coring");
    check(ai["nation"]["projects"].contains("claim:"+ai_tag+":"+cap),"AI claims");
    check(ai["nation"]["leaders"].size()==1&&ai["nation"]["assignments"].size()==1,"AI hires and assigns a general");
    const auto after=ai;wc::nation_ai_month_ready(ai,input["nation_rules"],ai_tag,1,1);check(ai==after,"AI monthly receipt is idempotent");
    auto resumed=json::parse(ai.dump());wc::nation_ai_month_ready(resumed,input["nation_rules"],ai_tag,1,1);check(resumed==ai,"AI receipt persists in JSON saves");
    const auto player_before=ai;wc::nation_ai_month_ready(ai,input["nation_rules"],tag,1,1);check(ai==player_before,"planner never controls player");
    ai["countries"][ai_tag]["treasury"]=0;ai["nation"]["leaders"]=json::object();wc::nation_ai_month_ready(ai,input["nation_rules"],ai_tag,2,32);
    check(ai["countries"][ai_tag]["treasury"]==0&&ai["nation"]["leaders"].empty(),"AI affordability");
    auto scheduled=world;scheduled["day"]=9;scheduled["events"]["pending"]=json::array();scheduled["countries"][ai_tag]["treasury"]=1000.;
    load["save"]={{"format","world-conquest-godot-1"},{"state",scheduled}};
    check(simulation.request(load).at("ok"),"scheduled AI fixture loads");
    simulation.request({{"command","advance"},{"days",1}});
    auto settled=simulation.request({{"command","save"}}).at("state");
    check(settled["nation"]["receipts"].contains("ai_nation:1:"+ai_tag),"monthly simulation invokes domestic AI on its pay day");
    bool hired=false;for(const auto& leader:settled["nation"]["leaders"])if(leader["owner"]==ai_tag)hired=true;
    check(hired,"monthly AI integration hires generals");
    std::cout<<"PASS "<<checks<<" focused native v236 checks\n";return 0;
} catch(const std::exception& e){std::cerr<<"FAIL "<<e.what()<<" after "<<checks<<" checks\n";return 1;}
