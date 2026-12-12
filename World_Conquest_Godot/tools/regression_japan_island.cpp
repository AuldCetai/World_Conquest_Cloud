// Standalone C++20. Run in the game directory with native/vendor on the include path.
#include "../native/japan_population.hpp"
#include "../native/society.hpp"
#include <fstream>
#include <iostream>

namespace {
using wc::json;
using std::string;
namespace ed=wc::economy_detail;
constexpr auto island="Artificial Island";
int checks=0;

void check(bool ok,const string& name){
    if(!ok)throw std::runtime_error(name);
    ++checks;
}
void near(double actual,double expected,const string& name){
    check(std::abs(actual-expected)<1e-8,name+" got "+std::to_string(actual)+", expected "+std::to_string(expected));
}
json read(const string& path){
    std::ifstream input(path);
    if(!input)throw std::runtime_error(path);
    return json::parse(input);
}
json fixture(const json& model){
    // No routes, merchants, ports or army costs. At 45% tax the national
    // modifier is 1.0, so a net change of ten gold posts as ten whole gold.
    json w={{"id","japan_1400"},{"day",1},{"player_tag","A"},{"economy_routes",json::object()}};
    for(const string tag:{"A","B"}){
        w["countries"][tag]={{"name",tag},{"treasury",5000.},{"stability",75.},
            {"budget",{{"taxation",45},{"diplomatic",0},{"cultural",0}}}};
    }
    for(const string key:{"shore","inland","second","foreign"}){
        const string tag=key=="foreign"?"B":"A";
        w["provinces"][key]={{"name",key},{"owner",tag},{"controller",tag},{"habitable",true},
            {"terrain","Plains"},{"market",tag},{"urban",1000},{"rural",1000},{"buildings",json::object()}};
    }
    w["market_centres"]={{"A","shore"},{"B","foreign"}};
    wc::seed_economy(w,model);
    return w;
}
json restore(const json& w,const json& model){
    auto restored=json::parse(w.dump());
    wc::validate_economy_state(restored,model);
    return restored;
}
void invalid(const json& w,const json& model,const string& reason){
    bool rejected=false;
    try{restore(w,model);}catch(const std::invalid_argument&){rejected=true;}
    check(rejected,"load accepted "+reason);
}

json build(const json& model,const json& clock){
    auto w=fixture(model);
    auto& p=w["provinces"]["shore"];
    auto& c=w["countries"]["A"];
    const auto quote=wc::construction_previews(w,model,p,"shore","A",clock).at(island);
    check(quote.at("can_build") && quote.at("max_level")==1 && quote.at("group")=="trade",
          "controlled coast without Harbor is eligible");
    check(quote.at("days")==720 && quote.at("cost")==2000,"construction quote");
    near(quote.at("dutch_trade"),12.,"trader quote");
    near(quote.at("net"),-2.,"local operating cost is separate from merchant income");
    auto denied=[&](const string& site,const string& label){
        const auto before=w;
        const auto result=wc::construction_start_ready(w,model,site,island,"A",1,clock);
        check(!result.at("ok") && !ed::str(result,"message","").empty() && w==before,label);
    };
    denied("foreign","foreign site rejected without spending");
    denied("inland","inland site rejected");
    p["controller"]="B";
    denied("shore","occupied site rejected");
    p["controller"]="A";
    c["inflation"]=43.;
    c["jp_tech_effects"]={{"building_cost_pct",-25.}};
    c["treasury"]=1999.99;
    denied("shore","one cent short");
    c["treasury"]=2000.;
    const auto receipt=wc::construction_start_ready(w,model,"shore",island,"A",1,clock);
    check(receipt.at("ok") && receipt.at("cost")==2000 && receipt.at("days")==720 && c.at("treasury")==0,
          "fixed two thousand gold despite inflation and research");
    c["treasury"]=5000.;
    c["inflation"]=0.;
    c.erase("jp_tech_effects");
    denied("shore","duplicate queued island rejected");
    const auto pending=restore(w,model);
    auto bad=pending;
    bad["building_projects"]["inland"]=bad["building_projects"]["shore"];
    invalid(bad,model,"queued inland island");
    bad=pending;
    bad["provinces"]["shore"]["buildings"][island]=1;
    invalid(bad,model,"built and queued island in the same province");
    auto captured=pending;
    captured["provinces"]["shore"]["owner"]="B";
    const auto cancel=wc::construction_advance(captured,model,2);
    check(cancel.size()==1 && cancel.at(0).at("type")=="cancelled" && captured.at("building_projects").empty(),
          "cession cancels pending work");
    p["controller"]="B";
    wc::construction_advance(w,model,2);
    const auto& job=w.at("building_projects").at("shore").at(island);
    check(job.at("progress")==0,"occupation pauses construction");
    p["controller"]="A";
    for(int day=3;day<=721;++day)wc::construction_advance(w,model,day);
    check(job.at("progress")==719 && !p.at("buildings").contains(island),"no early delivery");
    const auto event=wc::construction_advance(w,model,722);
    w["day"]=722;
    check(event.size()==1 && event.at(0).at("type")=="completed" && p.at("buildings").at(island)==1,
          "island complete after 720 days of work");
    check(!p.at("buildings").contains("Harbor"),"no Harbor was created implicitly");
    denied("shore","one island per province");
    check(wc::construction_check(w,model,"second",island,"A",clock).at("ok"),"another coast remains available");
    bad=w;bad["provinces"]["shore"]["buildings"][island]=2;
    invalid(bad,model,"island level two");
    bad=w;bad["provinces"]["inland"]["buildings"][island]=1;
    invalid(bad,model,"inland island");
    bad=w;bad["id"]="world_1400";
    invalid(bad,model,"island in another scenario");
    return restore(w,model);
}

void receipts(json w,const json& model){
    auto baseline=w;
    const auto balance=baseline.at("countries").at("A").at("treasury");
    check(wc::construction_remove_level(baseline,"shore",island,"A").at("ok") &&
          baseline.at("countries").at("A").at("treasury")==balance,"removal does not refund construction");
    const auto base=wc::economy_snapshot(baseline,model);
    const auto market=wc::economy_snapshot(w,model);
    const auto& owner=market.at("owners").at("A");
    check(market.at("forecast").at("routes").empty(),"test has no trade routes");
    near(owner.at("trade_exact"),12.,"Dutch income accrues without routes");
    near(owner.at("trade"),12.,"forecast trade");
    near(ed::num(owner,"upkeep")-ed::num(base.at("owners").at("A"),"upkeep"),2.,"one upkeep charge");
    near(ed::num(owner,"net")-ed::num(base.at("owners").at("A"),"net"),10.,"forecast net");
    near(base.at("owners").at("A").at("trade"),0.,"no receipts after removal");
    near(market.at("owners").at("B").at("trade"),0.,"no foreign share");
    auto occupied=w;
    occupied["provinces"]["shore"]["controller"]="B";
    const auto closed=wc::economy_snapshot(occupied,model);
    for(const auto owner_tag:{"A","B"})near(closed.at("owners").at(owner_tag).at("trade"),0.,"occupation closes Dutch trade");
    occupied["provinces"]["shore"]["owner"]="B";
    const auto transferred=wc::economy_snapshot(occupied,model);
    near(transferred.at("owners").at("A").at("trade"),0.,"former owner no longer receives trade");
    near(transferred.at("owners").at("B").at("trade"),12.,"new owner receives trade once");
    auto two=w;
    two["provinces"]["second"]["buildings"][island]=1;
    near(wc::economy_snapshot(two,model).at("owners").at("A").at("trade"),24.,"different islands contribute independently");

    wc::freeze_economy_ready(w,model,25);
    auto paid=restore(w,model);
    check(wc::construction_remove_level(paid,"shore",island,"A").at("ok"),"remove after monthly freeze");
    const auto control=wc::collect_economy_country_ready(baseline,model,"A",25);
    const auto income=wc::collect_economy_country_ready(paid,model,"A",25);
    near(income.at("trade"),12.,"freeze survives removal and reload");
    near(ed::num(income,"net")-ed::num(control,"net"),10.,"one island pays net ten at neutral tax");
    near(ed::num(paid.at("countries").at("A"),"treasury")-ed::num(baseline.at("countries").at("A"),"treasury"),10.,
         "treasury receives the actual settlement");
    auto replay=restore(paid,model);
    check(!wc::collect_economy_country_ready(replay,model,"A",25).at("ok") && replay==paid,
          "reloaded settlement cannot pay twice");
    near(wc::collect_economy_country_ready(replay,model,"A",26).at("trade"),0.,"next month reflects removal");
}
void settlement(json w,const json& model,int deals){
    namespace dutch=wc::dutch;
    auto& p=w["provinces"]["shore"];
    auto& c=w["countries"]["A"];
    c["treasury"]=3000.;
    p["demographics"]["cultures"]={{"Japanese",100.}};
    p["demographics"]["religions"]={{"Zen",100.}};
    w["events"]["pending"]=json::array();
    auto& pending=w["events"]["pending"];
    auto census=[&](int month){wc::jp_population::advance(w,model,month);};
    census(2);
    check(p["dutch_settlement"]["months"]==0,"completion day does not count");
    w["day"]=725;
    p["controller"]="B";
    census(3);
    check(p["dutch_settlement"]["months"]==0,"occupied month excluded");
    p["controller"]="A";
    int cost=0,extra=0;
    for(int elapsed=1;elapsed<=12;++elapsed){
        w["day"]=725+elapsed*30;
        const int before=ed::integer(p,"urban")+ed::integer(p,"rural");
        census(3+elapsed);
        const auto once=w;
        census(3+elapsed);
        check(w==once,"same census does not repeat");
        check(dutch::founded(p)==(elapsed==12),"settlement date");
        if(elapsed==12){
            const auto& report=p.at("jp_population");
            check(report.at("dutch_arrivals")==600+extra*6 && report.at("incoming")==600+extra*6,"immigrants counted once");
            check(ed::integer(p,"urban")+ed::integer(p,"rural")==before+ed::integer(report,"natural")+600+extra*6,"population accounting");
            near(p.at("demographics").at("cultures").at("Dutch"),(600+extra*6)*100./(ed::integer(p,"urban")+ed::integer(p,"rural")),"Dutch share");
            check(pending.size()==1 && pending.front().at("settled")==true,"arrival notification");
        }else if(elapsed%3==0){
            const int index=elapsed/3-1;
            check(pending.size()==1 && pending.front().at("offer")==index,"offer at correct month");
            auto retry=restore(w,model);
            retry["countries"]["A"]["treasury"]=0;
            check(!dutch::preview(retry,pending.front()).at("options")[1].at("enabled"),"no overspending");
            const auto unchanged=retry;
            check(!dutch::answer(retry,1).at("ok") && unchanged==retry,"insufficient funds atomic");
            check(dutch::answer(retry,0).at("ok") && retry["events"]["pending"].empty(),"free fallback");
            const int choice=(deals>>index)&1;
            check(!dutch::answer(w,3).at("ok") && w==once,"invalid choice atomic");
            check(dutch::answer(w,choice).at("ok") && pending.empty(),"choice consumed");
            cost+=choice*std::array<int,3>{300,500,800}[index];
            extra+=choice*std::array<int,3>{20,30,50}[index];
            near(c.at("treasury"),3000.-cost,"exact price");
            near(wc::economy_snapshot(w,model).at("owners").at("A").at("trade"),12.,"no trade bonus before arrival");
        }else check(pending.empty(),"no extra merchant prompts");
    }
    const auto loaded=restore(w,model);
    check(dutch::merchants(p)==60+extra && dutch::settlers(p)==600+extra*6,"merchant subset of urban arrivals");
    check(dutch::tier(p)==(extra>=60?3:extra?2:1),"map tier");
    near(wc::economy_snapshot(loaded,model).at("owners").at("A").at("trade"),12.+extra/10,"additional monthly income");
    for(int month=16;month<=30;++month)census(month);
    check(pending.size()==1 && !p.at("jp_population").contains("dutch_arrivals"),"no second landing");
    auto forged=w;
    forged["provinces"]["shore"]["dutch_settlement"]["months"]=5;
    invalid(forged,model,"premature settlement");
    forged=w;
    forged["provinces"]["shore"]["dutch_settlement"]["deals"]=8;
    invalid(forged,model,"unknown subsidy");
    c["recruitment_queue"]=json::array({{{"unit","dutch_musketeers"},{"province","shore"},{"remaining",1}}});
    check(!wc::construction_remove_level(w,"shore",island,"A").at("ok"),"finish orders before demolition");
    c["recruitment_queue"].clear();
    const auto urban=p.at("urban");
    check(wc::construction_remove_level(w,"shore",island,"A").at("ok") &&
          !dutch::founded(p) && p.at("urban")==urban,"demolition preserves population");
    near(wc::economy_snapshot(w,model).at("owners").at("A").at("trade"),0.,"town bonuses end");
    restore(w,model);
}
} // namespace

int main()try{
    const auto raw=read("data/content/trade_type_1.json");
    const auto clock=read("data/content/construction.json");
    check(!raw.at("buildings").contains(island),"base catalogue untouched");
    auto model=raw;
    wc::economy_japan_buildings(model);
    for(const auto id:{"shore","second","foreign"})model["_harbor_sites"][id]=true;
    for(const auto scenario:{"world_1400","north_america"}){
        auto w=fixture(raw);
        w["id"]=scenario;
        const auto& p=w.at("provinces").at("shore");
        check(!wc::construction_previews(w,raw,p,"shore","A",clock).contains(island),"non-Japan preview unchanged");
        check(!wc::construction_check(w,model,"shore",island,"A",clock).at("ok"),"foreign maps reject even an imported island spec");
        near(wc::economy_snapshot(w,raw).at("owners").at("A").at("trade"),0.,"foreign map has no Dutch trade");
    }
    const auto ready=build(model,clock);
    receipts(ready,model);
    for(int mask=0;mask<8;++mask)settlement(ready,model,mask);
    std::cout<<"PASS "<<checks<<" Japanese artificial island checks\n";
}catch(const std::exception& e){
    std::cerr<<"FAIL after "<<checks<<" checks: "<<e.what()<<'\n';return 1;
}
