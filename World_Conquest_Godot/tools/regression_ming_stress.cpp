// Standalone C++20. Run in the Godot directory. All scenarios use disposable
// snapshots of the initialized frontier campaign, including the native war ledger.
#include "native_test_support.hpp"
namespace md=wc::military_detail;
namespace court=wc::expansion;
namespace cc=wc::commissions;
using std::string;
const string throne="JMNG",yan="JM01";
bool ok(const json& r){return r.value("ok",false);}
json campaign(){
    auto input=rules();
    input["map"]=read("data/scenarios/japan_1400/campaign_frontier.json");
    input["army_supplies"]=read("data/content/army_supplies.json");
    input["national_ideas"]=read("data/content/national_ideas_experimental.json");
    input["japan_technologies_json"]=read("data/content/japan_technologies.json").dump();
    input["command"]="start";
    input["country"]=throne;
    wc::Simulation game;
    check(ok(game.request(input)),"Ming campaign starts");
    return game.request({{"command","save"}}).at("state");
}
void set_day(json& w,int day){
    w["day"]=day;
    w["military"]["current_day"]=day;
}
bool close_to(double a,double b){return std::abs(a-b)<1.e-7;}
double mandate(const json& w){return md::real(w.at("mandate_state"),"value");}
json parts(const json& w,const string& t){return md::subject_liberty(w,t).at("breakdown");}
json summary(const json& w,const string& t=throne){return court::imperial_reserves(w,t);}
long long stock(const json& w,const string& k){
    long long n=0;
    for(const auto& [t,c]:w.at("countries").items())if(wc::ming::member(c))
        n+=std::llround(md::real(c,k)*(k=="treasury"?100.:1.));
    return n;
}
void opening(const json& w){
    const auto report=summary(w);
    std::cout << "Opening " << report.dump() << std::endl;
    check(report.at("districts")==16 && report.at("cooperating")>0 && report.at("cooperating")<16,
          "The emperor has only partial support");
    std::map<string,int> expected={{throne,16},{yan,13},{"JM02",10},{"JM03",10},{"JM04",10},
        {"JM05",10},{"JM06",7},{"JM07",7},{"JM08",9},{"JM09",9},{"JM10",6},{"JM11",9},
        {"JM12",6},{"JM13",7},{"JM14",7},{"JM15",7},{"JM16",7}};
    const md::CapitalScope scope(w);
    int total=0;
    for(const auto& a:w.at("military").at("armies")){
        const auto t=md::str(a,"owner");
        if(!wc::ming::realm(w,t))continue;
        check(expected.count(t)==1 && md::live(a),"Exactly one command per active Ming jurisdiction");
        check(md::men(a)==expected.at(t)*200 && a.at("regiments").size()==expected.at(t),"Opening companies fully fielded");
        check(md::force_capacity(w,t)>=md::men(a)+200,"Opening force has capacity for a further company");
        check(md::physical(a)==md::capital(w,t),"Home garrison starts at the correct capital");
        if(t!=throne){
            const auto& p=w.at("provinces").at(md::capital(w,t));
            const auto& q=w.at("provinces").at(md::capital(w,throne));
            const double distance=std::hypot(md::real(p,"x")-md::real(q,"x"),md::real(p,"y")-md::real(q,"y"));
            check(close_to(md::real(parts(w,t),"Distance to court"),std::min(14.,distance/200.)),"Distance pressure matches live seats");
        }
        check(md::str(a,"name").find("Guard Guard")==string::npos,"Guard name avoids duplicated titles");
        total+=md::men(a);
        expected.erase(t);
    }
    check(expected.empty() && total==30000 && report.at("total").at("troops")==total &&
          report.at("crown").at("troops")==3200,"Real opening strengths exclude fort garrisons");
    check(report.at("total").at("population")==stock(w,"merchant_population") &&
          report.at("total").at("manpower")==stock(w,"manpower") &&
          std::llround(md::real(report.at("total"),"gold")*100.)==stock(w,"treasury"),"Empire totals match country ledgers");
}
void offices(json w){
    const int day=md::day(w);
    const auto initial=mandate(w);
    struct Order{string tag,type;int dues,liberty,unrest,hiring;};
    const Order cases[]={{"JM06","relief",-4,-9,-3,0},{"JM02","muster",-2,4,1,-15},{"JM13","audit",4,6,2,0}};
    for(const auto& row:cases){
        const auto& t=row.tag;
        const double cash=md::real(w["countries"][t],"treasury");
        check(ok(court::commission(w,t,t,row.type)),"Local annual request");
        const auto d=cc::district(w,t);
        check(d.days==365 && d.charge && row.type==d.charge->id &&
              d.dues()==d.base.dues+row.dues && d.hiring()==d.base.hiring+row.hiring &&
              close_to(d.unrest(),d.base.unrest+row.unrest+std::max(0.,d.tension/4.)) &&
              md::real(parts(w,t),d.charge->label)==row.liberty,"Charge applied to all effect channels");
        check(close_to(wc::mandate_effects::hiring_multiplier(w,t),1.+.01*d.hiring()) &&
              close_to(wc::mandate_effects::unrest(w,t),d.unrest()),"Recruitment and unrest use active office");
        check(!ok(court::commission(w,throne,t,"relief")) && !ok(court::commission(w,t,t,"audit")) &&
              close_to(md::real(w["countries"][t],"treasury"),cash-25.) && mandate(w)==initial,"No duplicate payment by either authority");
    }
    set_day(w,day+364);
    for(const auto& row:cases)check(cc::district(w,row.tag).days==1 &&
        !ok(court::commission(w,throne,row.tag,row.type)),"Last active day is locked");
    set_day(w,day+365);
    for(const auto& row:cases){
        const auto d=cc::district(w,row.tag);
        check(d.days==0 && !d.charge && d.dues()==d.base.dues && d.hiring()==d.base.hiring &&
            !parts(w,row.tag).contains(cc::lookup(row.type)->label),"Annual commission expires exactly");
        check(ok(court::commission(w,throne,row.tag,row.type)),"Imperial renewal");
    }
    check(close_to(mandate(w),initial-6.),"Only three new orders paid");
}
void limits(json w){
    const int day=md::day(w);
    const auto cash=stock(w,"treasury"),men=stock(w,"manpower");
    auto& crown=w["countries"][throne];
    auto& locals=w["countries"]["JM16"];
    const auto capital=md::capital(w,throne),seat=md::capital(w,"JM16");
    auto& ps=w["provinces"];
    const auto original=summary(w);
    const int backing=original.at("cooperating");
    check(!ok(court::imperial_call(w,throne,"reserves")) && !ok(court::imperial_call(w,yan,"silver")),
          "Full manpower and unauthorized calls rejected");
    ps[capital]["controller"]=yan;
    check(!ok(court::imperial_call(w,throne,"silver")),"Occupied court cannot requisition");
    ps[capital]["controller"]=throne;
    ps[seat]["controller"]=yan;
    check(summary(w).at("cooperating")==backing-1,"Occupied district withholding");
    ps[seat]["controller"]="JM16";
    locals["eliminated"]=true;
    check(summary(w).at("districts")==15 && summary(w).at("total").at("troops")==28600 &&
        !ok(court::commission(w,"JM16","JM16","audit")),"Eliminated district ignored despite stale contract");
    locals["eliminated"]=false;
    auto& subjects=w["nation"]["subjects"];
    const auto contract=subjects.at("JM16");
    subjects.erase("JM16");
    check(summary(w).at("districts")==15 && !ok(court::commission(w,throne,"JM16","muster")),"Released administration leaves the council");
    subjects["JM16"]=contract;
    check(summary(w)==original && stock(w,"treasury")==cash && stock(w,"manpower")==men,"Rejections never charged");
    crown["manpower"]=md::number(crown,"manpower_capacity")-1;
    const auto initial=mandate(w);
    const auto result=court::imperial_call(w,throne,"reserves");
    check(ok(result) && result.at("contributors")==1 && result.at("amount")==1 &&
          crown.at("manpower")==crown.at("manpower_capacity") && stock(w,"manpower")==men-1,"One empty slot draws one reservist from one source");
    auto& m=w["mandate_state"];
    const string donor=m.at("call_contributors").begin().key();
    check(parts(w,donor).at("Extraordinary requisition")==4.,"Only actual contributor incurs liberty pressure");
    for(int i=0;i<8;i++){
        set_day(w,day+(i%2?364:0));
        check(!ok(court::imperial_call(w,throne,"silver")) &&
              !ok(court::imperial_call(w,throne,"reserves")),"Both calls share the lock");
    }
    check(close_to(mandate(w),initial-4.) && stock(w,"treasury")==cash && stock(w,"manpower")==men-1 &&
        parts(w,donor).contains("Extraordinary requisition"),"Day 364 still locked without repeated charge");
    set_day(w,day+365);
    check(!parts(w,donor).contains("Extraordinary requisition") && summary(w).at("cooldown")==0,"Day 365 expiration");
    m["value"]=3.99;
    check(!ok(court::imperial_call(w,throne,"silver")) && mandate(w)==3.99,"Insufficient authority");
    m["value"]=4.;
    const auto silver=court::imperial_call(w,throne,"silver");
    check(ok(silver) && mandate(w)==0. && stock(w,"treasury")==cash && stock(w,"manpower")==men-1,
          "Exactly four Mandate is enough and cash balances");
}
void walls(json w){
    const int day=md::day(w);
    int n=0;
    for(auto& p:w.at("provinces"))if(p.contains("ming_wall")){
        const int base=md::ming_wall_post(w,p);
        check(base==int(p.at("ming_wall").value("gate",false)),"Opening sentry in service");
        p["agent_fort_weakened_until"]=day+1;
        check(md::ming_wall_post(w,p)<0,"Successful sabotage disables post");
        p["controller"]="JASH";
        set_day(w,day+1);
        check(md::ming_wall_post(w,p)<0,"End of sabotage cannot restore captured post");
        p["controller"]=p.at("owner");
        check(md::ming_wall_post(w,p)==base,"Liberated post resumes service");
        set_day(w,day);
        ++n;
    }
    check(n==95,"All campaign posts checked");
}
void ai(json w){
    auto& crown=w["countries"][throne];
    crown["manpower"]=0;
    crown["treasury"]=1.;
    const auto initial=mandate(w);
    auto before=summary(w);
    court::ai(w,throne);
    check(summary(w)==before && mandate(w)==initial,"AI leaves human throne untouched");
    w["player_tag"]="JM03";
    const auto men=stock(w,"manpower");
    court::ai(w,throne);
    check(crown.at("manpower")==before.at("reserves").at("amount") && md::number(crown,"manpower")>0 &&
          stock(w,"manpower")==men && crown.at("treasury")==1.,"AI prioritizes soldiers through the quoted transfer");
    check(cc::district(w,"JM03").days==0,"AI leaves the human governor free to choose an office");
    const auto charged=mandate(w);
    const auto ledger=summary(w);
    court::ai(w,throne);
    check(charged==mandate(w) && ledger==summary(w),"Repeated AI review cannot charge twice");
}
void succession(json w){
    const auto person=wc::ming::mandate(w).at("person").get<string>();
    check(ok(court::imperial_call(w,throne,"silver")) && ok(court::commission(w,throne,"JM16","audit")),"Reigning emperor uses both powers");
    wc::people::kill(w,person);
    wc::people::house::ascend(w,throne,false);
    wc::people::sync_households(w);
    const auto next=wc::ming::mandate(w);
    check(next.at("person")!=person && next.at("emperor")!="Vacant" && next.at("holder")==throne,"Living heir succeeds");
    check(summary(w).at("cooldown")==365 && !ok(court::imperial_call(w,throne,"silver")) &&
        !ok(court::commission(w,throne,"JM16","muster")),"A new ruler does not refresh annual powers");
}
void civil_war(json w,bool transfer){
    const int day=md::day(w);
    check(ok(court::imperial_call(w,throne,"silver")) && ok(court::commission(w,throne,"JM16","relief")),
          "Contributions and office in force before war");
    check(parts(w,"JM16").contains("Extraordinary requisition"),"Wu contributed before war");
    check(!ok(wc::military_declare_war(w,yan,throne,"no_cb")) && cc::internal(w,yan),"Ordinary war cannot bypass imperial hierarchy");
    const auto war=wc::military_declare_war(w,yan,throne,"take_mandate");
    check(ok(war) && md::war(w,yan,throne) && !cc::internal(w,yan) &&
        !md::subjects(w).contains(yan) && !w["nation"]["subjects"].contains(yan),"Yan challenge ends subject contract and starts war");
    check(war.at("plan").at("attackers")==json::array({yan}) &&
        war.at("plan").at("defenders").size()==16,"Claimant faces court and fifteen rival districts");
    check(summary(w).at("districts")==15 && summary(w).at("cooperating")==0 &&
        !ok(court::commission(w,throne,yan,"audit")) && !ok(court::imperial_call(w,yan,"silver")),
        "War participants unavailable and claimant outside administration");
    auto offer=wc::peace_empty_offer(yan,throne);
    const auto seat=md::capital(w,throne);
    if(transfer){
        offer["concessions"][throne]["take_mandate"]=true;
        check(!ok(wc::peace_preview(w,offer,false,true)),"No title without imperial seat");
        w["provinces"][seat]["controller"]=yan;
        auto& conflict=w["military"]["wars"][md::pair(yan,throne)];
        conflict["score"]=md::str(conflict,"a")==yan?90.:-90.;
    }
    const auto peace=wc::peace_commit(w,offer,1,false,true);
    check(ok(peace) && peace.at("ended_wars").size()==16 && !md::war(w,yan,throne),"All connected civil war fronts close");
    check(md::controller(w.at("provinces").at(seat))==throne,"Peace restores occupied imperial city to its owner");
    const auto& holder=transfer?yan:throne;
    const auto& outsider=transfer?throne:yan;
    check(wc::mandate_effects::holder(w)==holder && !cc::internal(w,outsider) &&
        !ok(court::imperial_call(w,outsider,"silver")) && !ok(court::commission(w,outsider,"JM02","relief")),
        "Only the current throne can exercise imperial powers");
    const auto report=summary(w,holder);
    check(report.at("districts")==15 && report.at("cooperating")>0 &&
        report.at("total").at("troops")== (transfer?26800:27400),"Reserves follow surviving contracts and exclude independent rival");
    check(w["nation"]["subjects"]["JM16"]["overlord"]==holder && md::root(w,"JM16")==holder &&
        md::participants(w,holder,true).count("JM16")==1,
        "Diplomatic and military hierarchies recognize the current ruler");
    check(report.at("cooldown")==365 && !ok(court::imperial_call(w,holder,"silver")) &&
         parts(w,"JM16").contains("Extraordinary requisition"),"No same-day second call after treaty");
    check(cc::district(w,"JM16").days==365 && !ok(court::commission(w,holder,"JM16","audit")),
        "Offices of transferred districts keep their annual terms");
    set_day(w,day+365);
    check(ok(court::imperial_call(w,holder,"silver")) && ok(court::commission(w,holder,"JM16","muster")),
        "Current holder can renew both powers after a full year");
}
int main()try{
    auto w=campaign();
    opening(w);
    offices(w);
    limits(w);
    walls(w);
    ai(w);
    succession(w);
    civil_war(w,false);
    civil_war(w,true);
    std::cout << "MING_STRESS checks=" << checks << " failures=0\n";
    return 0;
}catch(const std::exception& e){std::cerr<<"FAIL after "<<checks<<" checks: "<<e.what()<<'\n';return 1;}
