#include "native_test_support.hpp"
namespace fs=wc::frontier_settlement;
int main() try {
    wc::Simulation sim;
    auto input=rules();
    input["map"]=read("data/scenarios/japan_1400/campaign_frontier.json");
    input["trade_roads"]=read("data/content/trade_road_routes.json");
    input["japan_technologies_json"]=read("data/content/japan_technologies.json").dump();
    input["japan_events_json"]=read("data/events/japan_events_1400_1600.json").dump();
    input["frontier_events_json"]=read("data/events/frontier_events.json").dump();
    input["event_rules"]=read("data/events/events.json");
    input["country"]="PCAG";
    input["command"]="start";
    check(sim.request(input).value("ok",false),"campaign start");
    auto saved=json::parse(sim.save_text());
    auto& w=saved.at("state");
    w["countries"]["PCAG"]["treasury"]=10000.;
    w["developer"]["reveal_map"]=true;
    const auto restore=[&](){
        input["command"]="load";
        input["save_json"]=saved.dump();
        auto out=sim.request(input);
        if(!out.value("ok",false))throw std::runtime_error(out.dump().substr(0,200));
    };
    restore();
    auto call=[&](std::string op,std::string id=""){
        return sim.request({{"command","settlement_"+op},{"province",id}});
    };
    const std::string land="JPN-007247", sea="JPN-007235";
    auto offers=call("quote");
    check(offers.at("sites").size()<=12 && !offers.at("sites").empty(),"bounded menu");
    auto a=call("quote",land).at("quote"), b=call("quote",sea).at("quote");
    std::cout<<a.dump()<<"\n"<<b.dump()<<std::endl;
    check(a.at("available") && a.at("via")=="land","land quote");
    check(b.at("available") && b.at("via")=="sea","sea quote");
    auto choices=call("quote").at("sites");
    std::set<std::string> access;
    for(const auto& option:choices)access.emplace(option.at("via").get<std::string>());
    check(choices.size()<=12 && access.size()==2,"Land and sea menu");
    for(const auto* invalid:{"JPN-007224","JPN-000695","JPN-000001","bogus","JPN-006097"})
        check(!call("start",invalid).value("ok",false),"blocked target");
    check(call("start",land).at("ok").get<bool>(),"launch by land");
    check(!call("start",land).at("ok").get<bool>(),"no double launch");
    check(call("start",sea).at("ok").get<bool>(),"launch by sea");
    check(!call("start","JPN-007248").at("ok").get<bool>(),"expedition cap");
    const auto gold=call("quote").at("treasury").get<double>();
    check(gold==10000.-a.at("cost").get<double>()-b.at("cost").get<double>(),"launch price");
    auto both=json::parse(sim.save_text());
    auto& st=both.at("state");
    const std::string port=b.at("source");
    st["provinces"][port]["controller"]="Neutral";
    fs::advance(st,2);
    check(st[fs::key][sea]["progress"]==0 && st[fs::key][land]["progress"]==1,"lost harbor pauses");
    st["provinces"][port]["controller"]="PCAG";
    st["countries"]["PCAG"]["treasury"]=0;
    fs::advance(st,3);
    check(st[fs::key][sea]["progress"]==0 && st[fs::key][land]["progress"]==1,"no free progress");
    st["countries"]["PCAG"]["treasury"]=10000.;
    fs::advance(st,4);
    fs::advance(st,4);
    check(st[fs::key][sea]["progress"]==1 && st[fs::key][land]["progress"]==2,"resume once per month");
    st["provinces"][sea]["owner"]="TSIR";
    fs::advance(st,5);
    check(!st[fs::key].contains(sea)&&st["provinces"][sea]["owner"]=="TSIR","no annexation of a third party");
    const auto local=st["provinces"][land];
    for(int month=6;month<=18;month++)fs::advance(st,month);
    check(!st.contains(fs::key) && st["provinces"][land]["owner"]=="PCAG","full natural timeline");
    check(st["provinces"][land]["demographics"]["cultures"]==local["demographics"]["cultures"] &&
          st["provinces"][land]["demographics"]["religions"]==local["demographics"]["religions"],"exact local shares before migration");
    check(st["provinces"][land]["rural"].get<int>()==local["rural"].get<int>()+
        (a.at("months").get<int>()-3)*a.at("growth").get<int>(),"residents per paid month");
    check(call("cancel",sea).at("ok").get<bool>() && call("quote").at("treasury")==gold,"cancel without refund");
    saved=json::parse(sim.save_text());
    restore();
    const auto active=call("quote").at("active");
    check(active.size()==1 && active.at(0).at("province")==land,"save/load");
    check(sim.request({{"command","snapshot"}}).at(fs::key)==active,"snapshot");
    auto& state=saved.at("state");
    auto& job=state[fs::key][land];
    job["progress"]=a.at("months").get<int>()-1;
    const auto before=state["provinces"][land];
    restore();
    for(int i=0;i<32;++i){
        auto snap=sim.request({{"command","advance"},{"days",31},{"compact_snapshot",true}});
        if(!snap.contains(fs::key))break;
        if(!snap.at("events").empty())sim.request({{"command","event"},{"option",0}});
    }
    const auto done=json::parse(sim.save_text()).at("state");
    check(!done.contains(fs::key),"completed expedition");
    const auto& p=done.at("provinces").at(land);
    check(p.at("owner")=="PCAG" && p.at("controller")=="PCAG","compact transfers control");
    check(!p.at("cores").contains("PCAG"),"no free core");
    // The full month also admits ordinary migration into the new territory.
    for(const auto& [culture,share]:before.at("demographics").at("cultures").items())
        check(p.at("demographics").at("cultures").value(culture,0.)>=.95*share.get<double>(),"inhabitants retained after migration");
    check(p.at("rural").get<int>()+p.at("urban").get<int>()>before.at("rural").get<int>()+before.at("urban").get<int>(),"growth");
    check(done.at("countries").at("PCAG").at("governed_territories")>state.at("countries").at("PCAG").at("governed_territories"),"territory cache");
    std::cout<<"PASS "<<checks<<" frontier settlement checks\n";
    return 0;
} catch(const std::exception& e){std::cerr<<"FAIL after "<<checks<<" checks: "<<e.what()<<"\n";return 1;}
