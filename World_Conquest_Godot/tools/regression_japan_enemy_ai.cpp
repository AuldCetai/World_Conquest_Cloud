// Run from the game directory. All orders go through the public military actions.
#include "native_test_support.hpp"
namespace md=wc::military_detail;
using std::string;

static json fixture() {
    json w={{"id","japan_1400"},{"day",3},{"player_tag","B"},{"date",{{"year",1400},{"month",1},{"day",3}}},
        {"military",{{"initial_armies_seeded",true},{"ai_war_enabled",false},{"current_day",3}}}};
    for(const string tag:{"A","B"})w["countries"][tag]={{"capital",tag},{"treasury",5000.},{"technologies",json::array()}};
    auto province=[&](string id,string owner,json edges){
        w["provinces"][id]={{"owner",owner},{"controller",owner},{"terrain","Plains"},{"habitable",true},
            {"resource","rice"},{"buildings",{{"Farm",10},{"Armory",24},{"Barracks",1}}},{"neighbors",edges}};
    };
    province("A","A",{"B","Y","X"});
    province("B","B",{"A"});
    province("X","A",{"A"});
    province("Y","A",{"A","Z"});
    province("Z","B",{"Y"});
    wc::military_initialize(w);
    const auto key=md::pair("A","B");
    w["military"]["relations"][key]={{"status","war"}};
    w["military"]["wars"][key]={{"a","A"},{"b","B"},{"attacker","A"},{"defender","B"},{"objective","Z"},{"active",true}};
    return w;
}
static json& army(json& w,const string& id){return w["military"]["armies"][id];}
static string destination(json& w,const string& id) {
    const auto& mv=md::object(army(w,id),"movement");
    const auto& path=md::array(mv,"route");
    return path.empty()?md::str(mv,"target"):path.back().get<string>();
}

int main() try {
    {
        auto w=fixture();const auto a=md::create(w,"A","A","infantry",3);
        wc::military_ai_step(w,"B");
        check(destination(w,a)=="Z","war objective outranks lexicographically first enemy capital");
    }
    {
        auto w=fixture();const auto a=md::create(w,"A","Y","infantry",3),b=md::create(w,"B","B","infantry",2);
        check(wc::military_order_move(w,"B",b,"A").at("ok").get<bool>(),"legal incoming march");
        const auto player=army(w,b);
        wc::military_ai_step(w,"B");
        check(destination(w,a)=="A","defend threatened capital before attacking");
        check(player==army(w,b),"player order unchanged");
    }
    {
        auto w=fixture();const auto a=md::create(w,"A","A","infantry",3),b=md::create(w,"B","B","infantry",2);
        wc::military_order_move(w,"B",b,"A");
        wc::military_ai_step(w,"B");
        check(destination(w,a).empty(),"hold threatened ground");
    }
    {
        auto w=fixture();const auto a=md::create(w,"A","X","infantry",3),other=md::create(w,"A","A","infantry",3);
        check(wc::military_order_move(w,"A",a,"Z").at("ok").get<bool>(),"legal multi-leg march");
        wc::military_ai_step(w,"B");
        check(destination(w,a)=="Z"&&destination(w,other)=="B","count final destination only once");
    }
    {
        auto w=fixture();w["provinces"]["A"]["controller"]="B";
        const auto a=md::create(w,"A","Y","infantry",3);
        wc::military_ai_step(w,"B");
        check(destination(w,a)=="A","recover occupied capital first");
    }
    {
        auto w=fixture();w["provinces"]["Z"]["buildings"]["Fort"]=1;
        const auto a=md::create(w,"A","A","infantry",3);
        wc::military_ai_step(w,"B");
        check(destination(w,a)=="B","do not waste understrength troops on a fort");
    }
    {
        auto w=fixture();const auto a=md::create(w,"A","A","infantry",3);
        for(auto& r:army(w,a)["regiments"]){r["morale"]=.1;r["men"]=125;}
        wc::military_ai_step(w,"B");
        check(army(w,a).value("request_replacements",false) && destination(w,a).empty(),"rest and request replacements");
        check(md::men(army(w,a))==375,"no instant replacement");
    }
    {
        auto w=fixture();w["date"]["day"]=wc::japan_recruitment_day("A");
        check(wc::military_queue_recruit(w,"A","A","militia").at("ok").get<bool>(),"queue before occupation");
        w["provinces"]["A"]["controller"]="B";
        wc::military_ai_step(w,"B");
        const auto& q=w["countries"]["A"]["recruitment_queue"];
        check(q.size()==1 && q.front().at("province")!="A","recruit in controlled alternative province");
    }
    {
        auto w=fixture();w["countries"]["A"]["nomadic"]=true;w["jp_research_month"]=1;
        for(auto& p:w["provinces"])p["neighbors"]=json::array();
        wc::ai_country_month(w,json::object(),json::object(),json::object(),"A",1);
        check(w["countries"]["A"]["budget"]["army_maintenance"]==100,"coalition war without land border still gets wartime funding");
        w["military"]["relations"][md::pair("A","B")]["status"]="neutral";
        wc::ai_country_month(w,json::object(),json::object(),json::object(),"A",2);
        check(w["countries"]["A"]["budget"]["army_maintenance"]==60,"peacetime funding restored after war");
    }
    {
        auto w=fixture();w["provinces"]["A"]["owner"]="C";w["provinces"]["A"]["controller"]="C";
        const auto a=md::create(w,"A","X","infantry",3);
        wc::military_ai_step(w,"B");
        check(destination(w,a).empty(),"third party without access blocks transit");
    }
    {
        auto w=fixture();w["provinces"]["Z"]["buildings"]["Fort"]=1;
        const auto a=md::create(w,"A","A","infantry",3),b=md::create(w,"A","Y","infantry",3);
        wc::military_ai_step(w,"B");
        check(destination(w,a)=="Y" && destination(w,b).empty(),"combine armies on friendly ground before a fortified assault");
    }
    {
        std::set<int> dates;
        for(const auto* tag:{"JASH","JHOS","JHAT","JODA","JTAK","JUES","JCHI","JITO"}){
            const int d=wc::japan_recruitment_day(tag);
            dates.insert(d);
            check(d>=1 && d<=28 && d!=wc::ai_review_day(tag),"recruitment spread apart from strategy reviews");
        }
        check(dates.size()>4,"Japanese clans no longer all recruit on day 10");
    }
    {
        auto w=fixture();w["id"]="world_1400";const auto a=md::create(w,"A","A","infantry",3);
        wc::military_ai_step(w,"B");
        check(destination(w,a)=="B","other maps retain the original planner");
    }
    {
        auto w=fixture();
        wc::intelligence_update(w);
        auto reference=w;
        auto compare=[&](const char* reason) {
            reference["provinces"]=w.at("provinces");
            const auto update=wc::intelligence_update(w,"B",true);
            const auto expected=wc::intelligence_update(reference,"B");
            check(update==expected && w.at("intelligence")==reference.at("intelligence"),reason);
        };
        compare("Stable sight matches full reconciliation");
        w["provinces"]["A"]["owner"]="B";
        compare("Visible transfer without moving the sight boundary");
        w["provinces"]["A"]["controller"]="B";
        compare("Capture reveals adjacent lands");
        w["provinces"]["A"]["controller"]="A";
        compare("Loss of sight keeps last known control");
        w["provinces"]["X"]["owner"]="B";
        compare("An unseen ownership change does not leak");
        check(wc::intelligence_view(w,"B").at("territory_owner").at("X")=="A","Fog retains the old owner");
    }
    std::cout<<"Japan enemy planning: "<<checks<<" checks passed\n";
    return 0;
} catch(const std::exception& e){std::cerr<<e.what()<<'\n';return 1;}
