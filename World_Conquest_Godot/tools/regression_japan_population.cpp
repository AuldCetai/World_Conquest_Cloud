// Run from the game directory. Exercise the monthly engine independently of AI,
// assimilation and random campaign events, then exercise the event interface.
#include "native_test_support.hpp"
#include <cmath>

namespace {
using std::string;
using wc::jp_population::advance;
using Count = long long;

Count size_of(const json& p) { return p.at("urban").get<Count>() + p.at("rural").get<Count>(); }
const json& report(const json& p) { return p.at("jp_population"); }

json fixture() {
    json w={{"id","japan_1400"},{"start_year",1400},{"player_tag","A"},{"day",1},
            {"date",{{"year",1400},{"month",1},{"day",1}}},{"military",{{"wars",json::object()}}}};
    for(const string tag:{"A","B"})
        w["countries"][tag]={{"capital",tag=="A"?"port":"border"},{"stability",75.},{"war_exhaustion",0.},
            {"treasury",500.},{"budget",{{"taxation",50},{"development",50}}},{"technologies",json::array()}};
    auto& ps=w["provinces"];
    auto land=[&](string id,string name,string tag,int residents,json neighbors) {
        ps[id]={{"id",id},{"name",name},{"owner",tag},{"controller",tag},{"neighbors",neighbors},
            {"urban",residents/10},{"rural",residents-residents/10},{"habitable",true},{"water",false},
            {"resource","rice"},{"terrain","Plains"},{"unrest",0.},{"market","Kyoto"},
            {"development",{{"Agriculture",6},{"Commerce",6},{"Infrastructure",6}}},
            {"buildings",{{"Farm",4},{"Market",1}}},
            {"demographics",{{"cultures",{{"Coastal",100.}}},{"religions",{{"Zen",100.}}}}}};
    };
    land("hill","Hill Country","A",30000,json::array({"sea","border","port"}));
    land("port","River Port","A",10000,json::array({"hill"}));
    land("island","Distant Island","A",10000,json::array({"sea"}));
    land("border","Foreign Capital","B",10000,json::array({"hill"}));
    ps["sea"]={{"id","sea"},{"name","Open Sea"},{"owner","Neutral"},{"controller","Neutral"},
               {"habitable",false},{"water",true},{"urban",0},{"rural",0},{"neighbors",json::array({"hill","island"})}};
    auto& hill=ps["hill"];
    hill["terrain"]="Mountains";
    hill["demographics"]={{"cultures",{{"Hills",70.},{"Valley",30.}}},{"religions",{{"Shinto",100.}}}};
    wc::initialize_social_status(w);
    return w;
}

void date(json& w,int month) {
    w["day"]=1+30*(month-1);
    w["date"]={{"year",1400+(month-1)/12},{"month",1+(month-1)%12},{"day",1}};
    w["month_of_year"]=1+(month-1)%12;
}

void check_groups(const json& p) {
    const auto& d=p.at("demographics");
    for(const char* type:{"cultures","religions"}) {
        double sum=0.;
        for(const auto& part:d.at(type)){
            const auto v=part.get<double>();
            check(v>=0. && v<=100.+1e-8,"negative or oversized demographic share");
            sum+=v;
        }
        check(std::abs(sum-100.)<1e-6,"demographic shares do not sum to 100%");
    }
    Count residents=0;
    for(const auto& n:d.at("social_counts"))residents+=n.get<Count>();
    check(residents==size_of(p),"social groups must partition the new population");
}

// Reconcile each province and both countries independently. An incorrect movement
// across a border would cancel out if we compared only the total for Japan.
void movement(const json& cfg) {
    auto w=fixture();
    auto& ps=w.at("provinces");
    auto& hill=ps.at("hill");
    hill["controller"]="B";
    hill["unrest"]=85.;
    const auto before=ps;
    date(w,2);
    advance(w,cfg,2);
    const auto& from=report(hill);
    const auto& port=ps.at("port");
    const auto& to=report(port);
    const Count moved=from.at("outgoing");
    check(moved>0 && to.at("incoming")==moved,"occupation drives people to the adjacent safe home province");
    check(from.at("destination")==port.at("name"),"migration report names the actual destination");
    check(from.at("incoming")==0 && to.at("outgoing")==0,"no return migration into occupation");
    for(const string key:{"border","island"}){
        const auto& r=report(ps.at(key));
        check(r.at("incoming")==0 && r.at("outgoing")==0,"neither a foreign province nor a remote island may receive refugees");
    }
    check(size_of(ps.at("sea"))==0,"water remains uninhabited");
    for(const string tag:{"A","B"}){
        Count migration=0;
        for(const auto& [id,p]:ps.items()){
            if(p.at("owner")!=tag)continue;
            const auto& r=report(p);
            const auto net=r.at("incoming").get<Count>()-r.at("outgoing").get<Count>();
            migration+=net;
            check(size_of(p)==size_of(before.at(id))+r.at("natural").get<Count>()+net,
                  "only natural change and net migration may change a province total");
            check(r.at("event_delta")==0,"ordinary population changes must not be reported as event losses");
            check(p.at("urban")>=0 && p.at("rural")>=0,"neither population pool may go negative");
            check_groups(p);
        }
        check(!migration,"domestic migration must conserve national population");
    }
    const auto& cultures=port.at("demographics").at("cultures");
    const auto& religions=port.at("demographics").at("religions");
    const double arrivals=cultures.at("Hills").get<double>()+cultures.at("Valley").get<double>();
    check(arrivals>0 && std::abs(cultures.at("Hills").get<double>()/arrivals-.7)<1e-6,
          "the destination inherits the source culture mix");
    check(std::abs(arrivals-religions.at("Shinto").get<double>())<1e-6,
          "faith travels with the same migrants as culture");
    check(std::abs(arrivals*size_of(port)/100.-moved)<1.,"incoming shares must represent the people who actually arrived");
    const auto snapshot=w;
    advance(w,cfg,2);
    check(w==snapshot,"a second settlement in the same month must be a no-op");
}

void isolation(const json& cfg) {
    auto w=fixture();
    auto& ps=w.at("provinces");
    ps.at("hill")["controller"]="B";
    ps.at("hill")["neighbors"]=json::array({"border","sea"});
    ps.at("port")["neighbors"]=json::array();
    date(w,2);
    advance(w,cfg,2);
    check(report(ps.at("hill")).at("outgoing")==0,"no refugees may vanish without a valid destination");
    for(const auto* scenario:{"world_1400","north_america"}){
        auto other=fixture();
        other["id"]=scenario;
        const auto snapshot=other;
        advance(other,cfg,2);
        check(other==snapshot,"population model is exclusive to Japan");
    }
}

// A resident can change provinces only once in the same census. The intermediate
// village has its own culture, so a transfer chained in dictionary order is visible.
void one_hop(const json& cfg) {
    auto w=fixture();
    auto& ps=w.at("provinces");
    auto& hill=ps.at("hill");
    auto& village=ps.at("island");
    auto& port=ps.at("port");
    hill["controller"]="B";
    hill["neighbors"]=json::array({"island"});
    village["neighbors"]=json::array({"hill","port"});
    village["unrest"]=65.;
    village["demographics"]["cultures"]={{"Valley locals",100.}};
    port["neighbors"]=json::array({"island"});
    date(w,2);
    advance(w,cfg,2);
    check(report(village).at("incoming")>0 && report(village).at("outgoing")>0,"middle village both receives and sends migrants");
    check(village.at("demographics").at("cultures").at("Hills")>0,"first arrivals reach the village");
    const auto& cultures=port.at("demographics").at("cultures");
    check(cultures.at("Valley locals")>0 && cultures.value("Hills",0.)==0.,
          "new arrivals cannot travel a second edge in the same month");
    check_groups(village);
    check_groups(port);
}

void pressures(const json& cfg) {
    auto baseline=fixture();
    date(baseline,2);
    auto stressed=baseline;
    auto& c=stressed["countries"]["A"];
    c["budget"]["taxation"]=95;
    c["war_exhaustion"]=60.;
    c["stability"]=20.;
    stressed["military"]["wars"]["A|B"]={{"active",true},{"a","A"},{"b","B"}};
    auto& p=stressed["provinces"]["island"];
    p["weather_effects"]={{"production",.5}};
    p["unrest"]=60.;
    advance(baseline,cfg,2);
    advance(stressed,cfg,2);
    const auto& quiet=report(baseline.at("provinces").at("island"));
    const auto& hardship=report(p);
    check(quiet.at("natural")>0 && hardship.at("natural")<0,"war and bad harvest can reverse natural growth");
    check(quiet.at("annual_rate")>hardship.at("annual_rate") && quiet.at("pressures")!=hardship.at("pressures"),
          "the reported rate and pressures must track local conditions");
    auto tiny=fixture();
    auto& town=tiny["provinces"]["island"];
    town["urban"]=10;
    town["rural"]=90;
    town["buildings"]=json::object();
    for(int month=2;month<=25;++month){
        date(tiny,month);
        advance(tiny,cfg,month);
        if(month==2)check(size_of(town)==100,"a fraction of one resident must not round up monthly");
    }
    check(size_of(town)>100 && size_of(town)<110,"small settlements retain fractional growth between months");
    check_groups(town);
}

void event_reporting(const json& cfg) {
    auto w=fixture();
    date(w,2);
    advance(w,cfg,2);
    const auto& ps=w.at("provinces");
    const auto& hill=ps.at("hill");
    const auto& port=ps.at("port");
    const auto start=size_of(hill), port_start=size_of(port);
    const auto natural=report(hill).at("natural");
    const double followers=port.at("demographics").at("religions").value("Shinto",0.)*port_start/100.;
    wc::japan_tech::Catalog catalog;
    const wc::jp_effects::Scope scope(cfg,catalog);
    const json context={{"province","hill"},{"destination","port"}};
    auto grant=[&](const char* kind,double value){
        const auto effects=json::array({{{"kind",kind},{"value",value}}});
        check(wc::jp_effects::can_apply(w,"A",effects,context,20.),"population event has valid targets");
        wc::jp_effects::apply(w,"A",effects,context,20.,"TEST",2);
    };
    grant("population_transfer_pct",1.);
    const Count moved=start-size_of(hill);
    check(moved>0 && size_of(port)==port_start+moved,"event transfers conserve population");
    const double after=port.at("demographics").at("religions").value("Shinto",0.)*size_of(port)/100.;
    check(std::abs(after-followers-moved)<1e-6,"event transfers carry faith just like ordinary migration");
    check(report(hill).at("event_delta")==-moved && report(port).at("event_delta")==moved,
          "event migration is reported on both sides immediately");
    grant("population_pct",-1.);
    const Count total_loss=start-size_of(hill);
    check(total_loss>moved && report(hill).at("event_delta")==-total_loss,
          "event losses accumulate alongside transfers within a month");
    check(report(hill).at("natural")==natural,"events cannot overwrite ordinary births and deaths");
    const auto snapshot=w;
    advance(w,cfg,2);
    check(w==snapshot,"duplicate monthly step cannot consume the event ledger");
    date(w,3);
    advance(w,cfg,3);
    check(report(hill).at("event_delta")==0 && report(port).at("event_delta")==0,
          "event deltas expire at the next monthly step");
    check_groups(hill);
    check_groups(port);
}

void peace(const json& cfg) {
    auto w=fixture();
    auto& ps=w.at("provinces");
    ps.erase("hill");ps.erase("border");ps.erase("sea");ps.erase("island");
    auto& p=ps.at("port");
    p["neighbors"]=json::array();
    const auto initial=size_of(p);
    advance(w,cfg,1);
    check(size_of(p)==initial && p.at("urban")==1000,"the initial month must not grant free growth or urbanization");
    Count natural=0,urbanized=0;
    double expected=0.;
    json reloaded;
    for(int month=2;month<=2401;++month){
        date(w,month);
        const auto before=size_of(p);
        advance(w,cfg,month);
        const auto& r=report(p);
        expected+=before*r.at("annual_rate").get<double>()/1200.;
        natural+=r.at("natural").get<Count>();
        urbanized+=r.at("urbanized").get<Count>();
        if(size_of(p)!=initial+natural || p.at("urban")<0 || p.at("rural")<0)
            throw std::runtime_error("urbanization or rounding created or destroyed people at month "+std::to_string(month));
        if(month==2){
            const auto rate=r.at("annual_rate").get<double>();
            check(std::isfinite(rate) && rate>0 && rate<10,"a peaceful underpopulated province has a modest positive annual rate");
            check(r.at("capacity")>initial && r.contains("pressures"),"capacity and local pressures are available for the UI");
        }
        if(month==13){
            check(natural>0 && natural<initial/10,"peaceful development grows gradually in the first year");
            reloaded=json::parse(w.dump());
            const auto snapshot=reloaded;
            advance(reloaded,cfg,month);
            check(reloaded==snapshot,"save/load cannot reset the paid month");
        }else if(month>13 && month<=37){
            date(reloaded,month);
            advance(reloaded,cfg,month);
            if(w!=reloaded)throw std::runtime_error("reloaded population diverged at month "+std::to_string(month));
        }
    }
    check(std::abs(expected-natural)<1.,"annual percentage and monthly change reconcile over 200 years");
    check(urbanized>0,"developed markets attract rural workers");
    check(size_of(p)>initial && size_of(p)<=report(p).at("capacity").get<double>()*1.3,
          "200 years of growth must remain bounded by local capacity");
    check_groups(p);
}
} // namespace

int main() try {
    auto cfg=read("data/content/trade_type_1.json");
    wc::economy_japan_buildings(cfg);
    movement(cfg);
    isolation(cfg);
    one_hop(cfg);
    pressures(cfg);
    event_reporting(cfg);
    peace(cfg);
    std::cout<<"PASS "<<checks<<" Japan population checks\n";
} catch(const std::exception& e){std::cerr<<"FAIL "<<e.what()<<'\n';return 1;}
