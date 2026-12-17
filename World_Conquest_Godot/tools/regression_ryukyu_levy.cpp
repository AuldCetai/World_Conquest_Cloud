// C++20, run from the project directory with the extended Japan campaign.
#include "native_test_support.hpp"

int main() try {
    const std::string tag="JCHZ",enemy="JHOK",id="JPN-000665";
    auto in=rules();
    in["country"]=tag;
    in["map"]=read("data/scenarios/japan_1400/campaign.json");
    in["command"]="start";
    wc::Simulation sim;
    check(sim.request(in).value("ok",false),"Start Chuzan");
    auto save=sim.request({{"command","save"}});
    auto& w=save["state"];
    auto& p=w["provinces"][id];
    const auto& config=in["economy_rules"];
    const auto war=wc::military_detail::pair(tag,enemy);
    w["military"]["relations"][war]["status"]="war";
    w["military"]["wars"][war]={{"a",tag},{"b",enemy},{"active",true},{"score",0.}};
    const auto labor=wc::labor_used(p,config);
    const int initial=labor["rural"].get<int>()-50;
    p["rural"]=initial;
    wc::japan_record_vacancies(w,config,id);
    auto reload=[&](const char* label){
        wc::Simulation fresh;
        auto req=in;
        req["command"]="load";
        req["save"]=save;
        check(fresh.request(req).value("ok",false),label);
    };
    reload("Existing rural vacancy");
    auto levy=wc::mobilization::raise(w,tag,id,false);
    check(levy.value("ok",false) && p["rural"]==initial-200,"Raise 200 peasants");
    check(p["jp_vacancies"]["rural"]==250,"Shortage includes pre-existing vacancies");
    reload("Save immediately after levy");
    wc::japan_record_vacancies(w,config,id);
    check(p["jp_vacancies"]["rural"]==250,"Census counts absent workers once");
    auto invalid=p;
    invalid["rural"]=initial-201;
    check(!wc::valid_labor(invalid,labor,"rural",true),"No double vacancy allowance");
    auto& army=w["military"]["armies"][levy["army_id"].get<std::string>()];
    army["regiments"][0]["men"]=170;
    wc::military_detail::update(army);
    const auto peace=wc::peace_commit(w,wc::peace_empty_offer(tag,enemy),1,false,true);
    check(peace.value("ok",false),"Settle war");
    const auto& settled=w.at("provinces").at(id);
    check(settled.at("rural")==initial-30 && settled.at("jp_vacancies").at("rural")==80,
          "Survivors return and vacancies reflect losses");
    reload("Post-peace save with losses");
    std::cout<<"PASS "<<checks<<" Ryukyu levy checks\n";
    return 0;
} catch(const std::exception& e) {
    std::cerr<<"FAIL "<<e.what()<<" after "<<checks<<" checks\n";
    return 1;
}
