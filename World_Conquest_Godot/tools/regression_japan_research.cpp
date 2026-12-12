// Build as the other standalone native regressions and run in the game root.
// --pace: model 34 peaceful realms from 1400, selecting the next technology
// immediately. Vary borders, sponsors and academies while keeping loyalty fixed.
#include "native_test_support.hpp"
#include <chrono>

namespace jp = wc::japan_tech;
using std::string;

static void staged_rolls(const json& graph) {
    auto pick=[&](const string& id)->json{
        for(const auto& r:graph.at("entries"))if(r.at("id")==id)return r;
        throw std::runtime_error("Missing test tech "+id);
    };
    json main=pick("JP_MIL_01"),child=pick("JP_INV_MIL_01A");
    main["technology_diffusion_monthly_chance_pct"]=100;
    child["innovation_monthly_chance_pct"]=0;
    child["neighbor_innovation_bonus_pp"]=100;
    json graph_rules={{"japan_technologies",json::array({main,child})},
        {"japan_land_borders",json::array({{"a","b"},{"a","b2"},{"b","c"}})}};
    json state={{"id","japan_1400"},{"player_tag","A"},{"date",{{"year",1400},{"month",1},{"day",1}}}};
    for(const string tag:{"A","B","C","D"}){
        state["countries"][tag]={{"stability",75.}};
        string id(1,static_cast<char>(tag[0]-'A'+'a'));
        state["provinces"][id]={{"owner",tag},{"habitable",true}};
    }
    state["provinces"]["b2"]=state["provinces"]["b"];
    state["countries"]["B"]["technologies"]={"JP_MIL_01","JP_INV_MIL_01A"};
    jp::Catalog rules;
    rules.configure(graph_rules,true);
    rules.initialize(state);
    auto& a=state["countries"]["A"];
    check(rules.info(state,graph_rules,"A")["neighbors_known"].size()==2,"duplicate land borders give one set of known IDs");
    check(rules.info(state,graph_rules,"D")["neighbors_known"].empty(),"no over-water knowledge");
    check(rules.select(state,"A","JP_MIL_01","clan")["ok"],"research begun");
    a["jp_research"]["progress"]["JP_MIL_01"]=300.;
    rules.end_month(state);
    check(a["technologies"].size()==1,"innovation cannot piggyback on same-month diffusion");
    check(a["jp_research"]["progress"].empty() && a["jp_research"]["active"]=="","diffusion closes project");
    check(std::abs(jp::num(a["jp_research"],"points")-jp::monthly_base*1.1)<.001,
          "no refund of invested points, monthly surplus still banked");
    check(a.at("jp_tech_effects").at("army_morale_pct")==2,"persistent benefit granted once");
    const auto once=state;
    rules.end_month(state);
    check(once==state,"monthly settlement is idempotent");
    state["date"]["month"]=2;
    rules.begin_month(state);
    const auto saved=state;
    rules.initialize(state);
    check(saved==state,"mid-month reload preserves rolls, AI choices and effects");
    rules.end_month(state);
    check(a["technologies"].size()==2 && a["technologies"][1]=="JP_INV_MIL_01A","neighbor innovation bonus arrives the next month");
    auto& ps=state["provinces"];
    for(int n=0;n<7;n++)ps["p"+std::to_string(n)]={{"owner","A"},{"controller",n==0?"B":"A"},{"habitable",true},{"buildings",{{"Academy",1}}}};
    auto info=rules.info(state,graph_rules,"A");
    check(info["academy_levels"]==6 && info["academy_pct"]==50,"occupation and Academy cap");
    ps["p0"]["buildings"]["Library"]=1;
    ps["p1"]["buildings"]["Temple School"]=1;
    ps["p1"]["buildings"]["Library"]=1;
    ps["p1"]["buildings"]["Printing House"]=1;
    auto schools=rules.info(state,graph_rules,"A");
    check(schools["school_points"]==10 && schools.at("monthly_points").get<double>()==info.at("monthly_points").get<double>()+10.,"Only controlled schools grant flat points");
    for(int n=2;n<=6;++n)ps["p"+std::to_string(n)]["buildings"]["Printing House"]=1;
    schools=rules.info(state,graph_rules,"A");
    check(schools["school_total"]==35 && schools["school_points"]==30,"Research buildings national cap");
    a["estates"]["nobility"]={{"power",24},{"loyalty",50}};
    check(rules.info(state,graph_rules,"A")["nobility_pct"]==10,"actual noble power and loyalty");
    rules.configure(graph_rules,false);
    check(!rules.enabled() && !rules.info(state,graph_rules,"A")["ok"].get<bool>(),"non-Japan country has no Japanese tree");
}

static void live(const json& graph) {
    wc::Simulation sim;
    auto input=rules();
    input["japan_technologies_json"]=graph.dump();
    input["command"]="start";
    auto started=sim.request(input);
    check(started.at("ok"),"Japan starts");
    const auto info=[&](){return sim.request({{"command","japan_research"}});};
    const auto pick=[&](const string& id){return sim.request({{"command","research"},{"technology",id},{"sponsor","clan"}}).at("ok").get<bool>();};
    const auto save=[&](){return sim.request({{"command","save"}});};
    const auto restore=[&](const json& saved){
        input["command"]="load";input["save"]=saved;
        const auto answer=sim.request(input);
        if(!answer.at("ok"))std::cerr<<answer.dump()<<"\n";
        return answer.at("ok").get<bool>();
    };
    const auto initial=info();
    check(initial.at("entries").size()==120 && initial.at("active")=="","40 technologies and 80 innovations");
    check(!pick("JP_INV_MIL_01A") && !pick("JP_MIL_07") && !pick("missing"),"locked, invalid and automatic projects unavailable");
    check(pick("JP_MIL_01"),"start military research");
    check(info().at("sponsor_pct")==10,"matching category");
    auto saved=save();
    saved["state"]["day"]=30;
    check(restore(saved),"restore before month-end");
    sim.request({{"command","advance"},{"days",1}});
    const auto after=info();
    check(after.at("progress").at("JP_MIL_01")==after.at("monthly_points"),"one actual monthly credit");
    check(pick("JP_AGR_01") && info().at("sponsor_pct")==0,"mismatched sponsorship and project switch");
    check(info().at("progress").at("JP_MIL_01")==after.at("progress").at("JP_MIL_01"),"switching preserves invested progress");
    auto future=save();
    auto& world=future["state"];
    auto& player=world["countries"]["JASH"];
    const auto years=std::chrono::sys_days{std::chrono::year{1600}/1/1}-std::chrono::sys_days{std::chrono::year{1400}/1/1};
    world["day"]=years.count()+1;
    wc::hud_monthly::initialize(world,"load");
    player["jp_research"]["points"]=600000.;
    player["stability"]=72.;
    check(restore(future),"restore banked points");
    check(!pick("JP_MIL_06"),"year alone cannot substitute for prerequisites");
    for(const auto& row:graph.at("entries"))if(row.at("type")=="technology"){
        const auto id=row.at("id").get<string>();
        check(pick(id),"instant grant with enough savings");
        check(!pick(id),"no repeated research");
    }
    const auto complete=info();
    check(complete.at("known").size()==40 && complete.at("progress").empty() && complete.at("active")=="","all branches complete");
    check(complete.at("effects").at("unlock_matchlock_units")==1,"unlock granted");
    const auto stability=save().at("state").at("countries").at("JASH").at("stability");
    check(stability==81,"flat stability points awarded only once");
    check(restore(save()) && info()==complete,"complete tree roundtrip");
    check(save().at("state").at("countries").at("JASH").at("stability")==stability,"load does not repeat flat stability bonus");
    auto legacy=save();
    legacy["state"].erase("jp_research_month");
    for(auto& c:legacy["state"]["countries"]){
        c.erase("jp_research");c.erase("jp_tech_effects");c["technologies"]={"legacy_research"};
    }
    check(restore(legacy) && info().at("effects").empty(),"legacy saves start clean without losing older knowledge");
}

static void pace(const json& graph) {
    const auto map=read("data/scenarios/japan_1400/map.json");
    for(bool borders:{false,true})for(int count:{0,1,5})for(bool sponsor:{true,false}){
        json content={{"japan_technologies",graph["entries"]},
                      {"japan_land_borders",borders?graph["land_borders"]:json::array()}};
        json world={{"countries",json::object()},{"provinces",json::object()},
                    {"date",{{"year",1400},{"day",1},{"month",1}}},{"player_tag","Neutral"}};
        std::map<string,int> installed;
        for(const auto& [id,p]:map["provinces"].items()){
            const auto owner=jp::text(p,"owner");
            int academy=0;
            if(owner!="Neutral" && p.value("habitable",false)){
                world["countries"][owner]["estates"]["nobility"]={{"power",24},{"loyalty",50}};
                if(installed[owner]<count){++installed[owner];academy=1;}
            }
            world["provinces"][id]={{"owner",owner},{"controller",owner},{"habitable",p.value("habitable",false)},
                                     {"buildings",{{"Academy",academy}}}};
        }
        jp::Catalog catalog;
        catalog.configure(content,true);
        auto& countries=world.at("countries");
        auto& date=world.at("date");
        std::map<string,int> completed;
        const auto eligible=std::count_if(installed.begin(),installed.end(),[&](const auto& pair){return pair.second==count;});
        catalog.initialize(world);
        for(int i=0;i<2700;++i){
            date["year"]=1400+i/12;
            date["month"]=1+i%12;
            catalog.begin_month(world);
            if(!sponsor)for(auto& c:countries)c.at("jp_research")["sponsor"]="";
            catalog.end_month(world);
            for(auto& [tag,c]:countries.items()){
                if(completed.count(tag) || installed[tag]!=count)continue;
                int n=0;
                for(const auto& item:c.at("technologies"))if(item.get_ref<const string&>().rfind("JP_INV_",0)!=0)++n;
                if(n>=40)completed[tag]=i;
            }
            if(completed.size()==eligible)break;
        }
        check(!completed.empty() && completed.size()==eligible,"all eligible countries complete the tree");
        int sum=0,lo=2700,hi=0;
        for(const auto& [tag,m]:completed){sum+=m;lo=std::min(lo,m);hi=std::max(hi,m);}
        std::cout<<"borders "<<borders<<" academies "<<count<<" sponsors "<<sponsor
                 <<" n="<<completed.size()<<" years min/avg/max "<<(1400.+lo/12.)<<"/"
                 <<(1400.+sum/(12.*completed.size()))<<"/"<<(1400.+hi/12.)<<std::endl;
    }
}

int main(int argc,char** argv){
    try{
        const auto graph=read("data/content/japan_technologies.json");
        staged_rolls(graph);
        live(graph);
        if(argc>1 && string(argv[1])=="--pace")pace(graph);
        std::cout<<"PASS "<<checks<<" Japanese research checks\n";
    }catch(const std::exception& e){
        std::cerr<<"FAIL after "<<checks<<" checks: "<<e.what()<<"\n";
        return 1;
    }
}
