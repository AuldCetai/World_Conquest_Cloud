#include "../native/value_requirements.hpp"
#include "../native/japan_events.hpp"
#include <fstream>
#include <iostream>

using wc::json;
using std::string;
namespace fx=wc::jp_effects;
namespace jc=wc::jp_conditions;
static int checks=0;
static void check(bool passed,const string& note){
    if(!passed)throw std::runtime_error(note);
    ++checks;
}
static json read(const char* file){
    std::ifstream input(file);
    return json::parse(input);
}
static const string kyoto="JPN-000632",tokai="JPN-000532";
static const int day=70000;
static json fixture(const json& aliases,const json& research){
    json w={{"id","japan_1400"},{"day",day},{"player_tag","A"},{"start_year",1400},
        {"date",{{"year",1599},{"month",9},{"day",1}}},{"economy",json::object()}};
    auto& cs=w["countries"];
    auto& c=cs["A"];
    c={{"treasury",35.},{"stability",45.},{"manpower",300},{"manpower_capacity",3000},{"army_capacity",5000},
        {"estates",{{"nobility",{{"loyalty",45.}}}}},{"technologies",json::array()},
        {"jp_research",{{"active","JP_ADM_05"},{"points",100.}}},{"last_economy_report",{{"trade",10.}}},
        {"jp_last_battle_won",day-15},{"jp_last_battle_lost",day-15},{"jp_last_peace",day-100}};
    for(const auto& item:research)if(item.at("type")=="technology")c["technologies"].push_back(item.at("id"));
    auto& m=w["military"];
    m["wars"]=json::object();
    for(const string tag:{"B","C"}){
        cs[tag]={{"stability",80},{"treasury",80},{"war_exhaustion",30},{"technologies",json::array({"JP_ADM_07"})}};
        m["relations"]["A|"+tag]={{"opinion",80},{"status","peace"}};
    }
    auto& army=m["armies"]["one"];
    army["owner"]="A";
    for(const auto* type:{"infantry","archers","cavalry","matchlock","artillery","infantry","infantry","infantry","infantry","infantry"})
        army["regiments"].push_back({{"men",200},{"unit",type}});
    json buildings=json::object();
    for(const auto& item:aliases.items())buildings[fx::building(item.key())]=1;
    buildings["Farm"]=3;
    buildings["Market"]=buildings["Smithy"]=buildings["Mine"]=2;
    auto& ps=w["provinces"];
    const std::vector<string> own={kyoto,tokai,"Kaga","Sakai",string(jc::geo::crossings.front()),string(jc::geo::rivers.back()),
        "X1","X2","X3","X4","X5","X6","X7"};
    for(const auto& id:own){
        ps[id]={{"owner","A"},{"controller","A"},{"urban",3000},{"rural",25000},{"habitable",true},
            {"terrain",id=="X1"?"Mountains":"Plains"},{"resource","iron"},{"market",id},{"buildings",buildings},
            {"name",id==kyoto?"Kyoto":id==tokai?"Tokai":id},{"region",id==kyoto?"Kansai":"Chubu"},
            {"vegetation","Forest"},{"jp_last_cession",day-5},{"jp_cession_recipient","A"},
            {"neighbors",json::array({id=="X1"?"X2":"X1","B1","C1"})}};
    }
    for(const string tag:{"B","C"})ps[tag+"1"]={{"owner",tag},{"habitable",true}};
    return w;
}
static void war(json& w,int elapsed=560){
    auto& m=w["military"];
    m["relations"]["A|B"]["status"]="war";
    m["wars"]["A|B"]={{"a","A"},{"b","B"},{"active",true},{"start_day",day-elapsed},{"declaration_id","campaign"}};
}
int main(int argc,char** argv)try{
    auto economy=read("data/content/trade_type_1.json");
    wc::economy_japan_buildings(economy);
    wc::japan_tech::Catalog catalog;
    const auto research=read("data/content/japan_technologies.json").at("entries");
    catalog.configure({{"japan_technologies",research}},true);
    const fx::Scope scope(economy,catalog);
    const auto data=read("data/events/japan_events_1400_1600.json");
    const auto& events=data.at("events");
    check(events.size()==jc::last_catalog_number,"catalog size");
    const auto initial=fixture(data.at("building_aliases"),research);
    wc::jp_events::Catalog definitions;
    definitions.configure(data);
    std::set<std::pair<string,int>> illustrations;
    // Construct an eligible world for every event. The scheduler separately
    // enforces years, cooldown, chain order, choices and affordability.
    int matched=0;
    for(const auto& event:events){
        const int n=event.at("number");
        auto w=initial;
        auto& c=w["countries"]["A"];
        auto in=[&](std::initializer_list<int> values){return std::find(values.begin(),values.end(),n)!=values.end();};
        if(in({18,19,30,31,32,33,35,39,41,44,45,48,50,53,69,105,121,141,200,211,217,223,228}))war(w);
        if(n==30)for(int i=2;i<=8;++i)w["provinces"]["B"+std::to_string(i)]=w["provinces"]["B1"];
        if(n==11)c["jp_last_peace"]=day-500;
        if(in({20,21,51,99,148,149,166,224}))c["stability"]=55;
        if(in({27,80,130}))c["stability"]=65;
        if(in({65,73,75,78,80,225}))c["estates"]["nobility"]["loyalty"]=75;
        if(n==179)w["date"]["month"]=7;
        if(n==202)w["date"]["month"]=4;
        json prior;
        if(event.at("trigger")=="chain_followup"){
            prior=json::object();
            if(jc::between(n,32,35))prior["war_id"]="campaign";
            if(n>=187)prior["partner"]="B";
            if(n>=192)prior["partner2"]="C";
            if(n<=10||jc::between(n,32,35)||jc::between(n,57,60)||event.at("scope")=="province")
                prior["province"]=jc::between(n,7,10)?tokai:jc::between(n,132,135)?"Kaga":kyoto;
        }
        const jc::Context ctx(w,"A");
        auto picked=ctx.target(event,prior);
        if(picked.is_null()){std::cerr<<"No target for "<<event.at("id")<<'\n';continue;}
        check(ctx.target(event,picked)==picked,"unstable target for "+event.at("id").get<string>());
        if(n>200){
            check(event.at("trigger")=="pool" && event.at("once_only")==true,"normal pool / once only");
            const auto* key=n<=220?"shiba_art":"court_art";
            const int art=n-(n<=220?201:221);
            check(event.at(key)==art && illustrations.emplace(key,art).second,"unique event painting");
            if(n>=221){
                check(!event.contains("shiba_art") && event.at("scope")=="country" && picked.empty(),"court event has no local target");
                check(event.at("category")==(n<=230?"politics":n==231?"economy":"nobility"),"court event category");
            }
            c["treasury"]=1000.;
            auto view=definitions.preview(w,"A",event,picked,40.);
            check(view.at(key)==art && view.at("options").size()==2,"illustrated choice");
            for(int choice:{0,1}){
                check(view.at("options").at(choice).at("enabled"),"valid effects for "+event.at("id").get<string>());
                auto play=w;
                play["events"]={{"rng",235},{"pending",json::array({view})}};
                auto answer=definitions.answer(play,choice,ctx.index);
                const auto& outcome=play.at("events").at("pending").front();
                check(answer.at("ok") && outcome.at("type")=="jp_outcome" && outcome.at(key)==art,"illustrated result");
                const auto& history=play.at("events").at("jp").at("A");
                check(history.at("choices").at(event.at("id").get<string>())==event.at("options")[choice].at("option_id"),"records decision");
                check(!wc::jp_events::eligible_date(event,history,1600,ctx.index+12),"one appearance per clan");
            }
        }
        ++matched;
    }
    check(matched==jc::last_catalog_number,"not all entries reachable");
    auto w=initial;
    const auto accepts=[&](int n,const json& prior=json()){
        return !jc::target(w,"A",events.at(n-1),prior).is_null();
    };
    check(!accepts(223)&&!accepts(228)&&!accepts(224)&&!accepts(225),"court war, stability and loyalty requirements");
    w["countries"]["A"]["stability"]=50;
    w["countries"]["A"]["estates"]["nobility"]["loyalty"]=50;
    check(accepts(224)&&accepts(225),"court thresholds include 50");
    w["countries"]["A"]["stability"]=60;
    check(accepts(226),"court unrest includes stability 60");
    w["countries"]["A"]["stability"]=61;
    check(!accepts(226),"court unrest excludes stability above 60");
    war(w);
    check(!accepts(221)&&!accepts(224)&&!accepts(229)&&!accepts(231)&&accepts(232),"peace-only court stories");
    w=initial;
    w["provinces"]={{"X1",initial.at("provinces").at("X1")}};
    check(!accepts(222)&&!accepts(227)&&!accepts(230)&&accepts(232),"isolated single-province clan");
    w["provinces"]["X2"]=initial.at("provinces").at("X2");
    check(accepts(222)&&!accepts(227)&&!accepts(230),"a domestic border is not a foreign neighbor");
    w["provinces"]["X3"]=initial.at("provinces").at("X3");
    check(accepts(230),"three-province court story");
    w=initial;
    check(!accepts(7),"missing original port");
    check(!accepts(7,{{"province",kyoto}}),"inland port");
    w["provinces"][tokai]["controller"]="B";
    check(!accepts(7,{{"province",tokai}}),"occupied original port");
    check(!accepts(171,{{"province",kyoto}}),"incorrect seismic zone");
    check(!accepts(112,{{"province","X1"},{"destination","X1"}}),"transfer to self");
    check(!accepts(112,{{"province","X1"},{"destination","B1"}}),"transfer abroad");
    w["military"]["sieges"]["X1"]={{"owner","B"},{"status","insufficient_manpower"}};
    check(!accepts(93,{{"province","X1"}}),"besieged mine");
    w["provinces"]["X2"]["buildings"].erase("Smithy");
    check(!accepts(164,{{"province","X2"}}),"market and smithy must be together");
    w["provinces"]["X3"].erase("rural");
    check(!accepts(113,{{"province","X3"}}),"incomplete population data");
    w=initial;
    w["player_tag"]="B";
    check(!accepts(186,{{"partner","B"}}),"human consent");
    w["player_tag"]="A";
    w["military"]["relations"]["A|B"]["opinion"]=-100;
    check(!accepts(186,{{"partner","B"}}),"hostile AI consent");
    check(!accepts(191),"two consenting clans required");
    check(!accepts(192,{{"partner","C"},{"partner2","C"}}),"duplicate partners");
    w=initial;
    war(w,90);
    check(!accepts(31),"short war");
    war(w);
    check(accepts(31),"long war");
    const auto source=jc::target(w,"A",events.at(30));
    check(accepts(32,source),"war-specific follow-up");
    w["military"]["wars"]["A|B"]["declaration_id"]="later campaign";
    check(!accepts(32,source),"different war after peace");
    w["date"]["month"]=6;
    check(!accepts(200),"wrong harvest season");
    w=initial;
    for(auto& site:w["provinces"].items())if(jc::indexed(jc::geo::coast,site.key()))
        site.value()["buildings"].erase("Market");
    check(accepts(143),"coast and separate inland market");
    w=initial;
    war(w);
    auto& sites=w["provinces"];
    for(const string key:{"X1","X2","X3","X4","X5","X6","X7"})sites[key]["owner"]="B";
    for(int i=2;i<=8;++i)sites["C"+std::to_string(i)]=sites["C1"];
    auto& conflict=w["military"]["wars"]["B|C"];
    conflict={{"a","B"},{"b","C"},{"active",true},{"declaration_id","other"}};
    check(!accepts(30),"two large powers in a different war");
    conflict["declaration_id"]="campaign";
    check(accepts(30),"small participant in a war between two large powers");
    w=initial;
    auto& c=w["countries"]["A"];
    c["technologies"]=json::array();
    check(!accepts(151),"missing gunsmith technology");
    c["jp_last_battle_lost"]=day-180;
    check(!accepts(47),"stale defeat");
    c.erase("estates");
    check(!accepts(56),"no active nobility");
    w=initial;
    const json anchored={{"province",kyoto}};
    auto& p=w["provinces"][kyoto];
    p["jp_last_plague_month"]=jc::Context(w,"A").index-11;
    check(!accepts(183,anchored),"same-year plague");
    p["jp_last_plague_month"]=jc::Context(w,"A").index-12;
    check(accepts(183,anchored),"plague cooldown elapsed");
    p["rural"]=0;
    check(!accepts(183,anchored),"plague population threshold");
    p["owner"]="B";
    check(!accepts(2,anchored),"lost Kyoto");
    w["id"]="world_1400";
    check(!accepts(17),"different map");
    w=initial;
    auto& cs=w["countries"];
    cs["A"].erase("jp_last_battle_won");
    cs["A"].erase("jp_last_battle_lost");
    auto& armies=w["military"]["armies"];
    armies["two"]=armies["one"];
    armies["two"]["owner"]="B";
    json battle={{"status","resolved"},{"history",json::array({1})},
        {"sides",json::array({{{"tags",json::array({"A"})}},{{"tags",json::array({"B"})}}})}};
    wc::military_detail::japan_remember_battle(w,battle,{"one","two"});
    check(!accepts(55)&&!accepts(47),"no winner inferred when both armies remain");
    armies["two"]["routed_from"]="X1";
    armies["two"]["movement"]=json::object();
    wc::military_detail::japan_remember_battle(w,battle,{"one","two"});
    check(accepts(55)&&cs["B"]["jp_last_battle_lost"]==day,"battle history updates both sides");
    if(argc>1){
        const auto snapshot=read(argv[1]);
        const auto& world=snapshot.contains("state")?snapshot.at("state"):snapshot;
        std::set<int> seen;
        std::size_t eligible=0;
        const auto before=std::chrono::steady_clock::now();
        for(const auto& item:world.at("countries").items()){
            const jc::Context ctx(world,item.key());
            for(const auto& event:events)if(event.at("trigger")=="pool"){
                const auto t=ctx.target(event);
                if(t.is_null())continue;
                check(ctx.target(event,t)==t,"invalid campaign target for "+event.at("id").get<string>());
                seen.insert(event.at("number").get<int>());++eligible;
            }
        }
        const auto elapsed=std::chrono::steady_clock::now()-before;
        check(eligible>0,"empty campaign selection");
        std::cout<<world.at("countries").size()<<" countries, "<<eligible<<" eligible targets, "
                 <<seen.size()<<" unique events, "<<std::chrono::duration<double,std::milli>(elapsed).count()<<" ms\n";
    }
    std::cout<<"Japan event conditions: "<<matched<<" entries, "<<checks<<" checks\n";
    return 0;
}catch(const std::exception& e){std::cerr<<e.what()<<'\n';return 1;}
