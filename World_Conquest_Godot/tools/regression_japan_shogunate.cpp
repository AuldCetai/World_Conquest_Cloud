// Standalone C++20, run in the game directory.
#include "native_test_support.hpp"
#include <cmath>

namespace md=wc::military_detail;
namespace jp=wc::jp_shogunate;
using std::string;

static bool close_amount(double a,double b){return std::abs(a-b)<1.e-7;}

static void opening(const json& w,const json& cfg) {
    std::map<string,int> holdings;
    for(const auto& p:w.at("provinces"))if(p.at("habitable"))++holdings[wc::province_owner(p)];
    std::map<int,int> sizes;
    for(const auto& [tag,n]:holdings) {
        if(tag=="Neutral")continue;
        const int expected=tag=="JASH"?2400:n>=30?1000:n>=16?800:n>=7?600:400;
        const auto men=md::national_men(w,tag);
        check(men==expected,"starting force matches the clan holdings");
        const int capacity=md::force_capacity(w,tag);
        check(capacity>=men+200 && capacity==w.at("countries").at(tag).at("army_capacity"),
              "every clan has room to order troops");
        check(capacity==wc::economy_army_capacity(w,cfg,tag),"force limit agrees with economic model");
        ++sizes[men];
    }
    check(sizes.size()==5 && sizes[2400]==1,"four levy tiers plus one guard");
    check(wc::military_monthly_upkeep(w,"JASH")==12.,"guard pays for all twelve real regiments");
    check(md::force_capacity(w,"JASH")==2600,"Shogunate has actual extra capacity");
    for(const auto& [size,count]:sizes)std::cout << size << " x " << count << " clans, ";
    std::cout << '\n';
}

static void test_settlement(json w,const json& cfg) {
    const int month=w["economy"]["month"].get<int>()+1;
    wc::freeze_economy_ready(w,cfg,month);
    w=json::parse(w.dump());
    wc::validate_economy_state(w,cfg);
    const auto frozen=w.at("economy").at("frozen");
    double total=0.;
    int contributors=0;
    for(const auto& [tag,row]:frozen.items()) {
        if(tag=="Neutral")continue;
        const double signed_fee=row.at("shogun_tariff");
        if(tag!="JASH"){
            // The levy rounds a half copper up, independently of other
            // accounting amounts, which use ties-to-even.
            const auto cents=std::llround(std::max(0.,row.at("income").get<double>())*2.);
            check(close_amount(-signed_fee,cents/100.),"small gross tariff");
            if(signed_fee<0)++contributors;
        }
        total+=signed_fee;
        auto& country=w["countries"][tag];
        const double before=country.at("treasury");
        auto untaxed=row;
        untaxed.erase("shogun_tag");
        const auto baseline=wc::economy_totals(w,cfg,tag,untaxed);
        const auto posted=wc::collect_economy_country_ready(w,cfg,tag,month);
        const double net=posted.at("net");
        check(close_amount(net,baseline.at("net").get<double>()+signed_fee),"no double taxation or fee multipliers");
        check(close_amount(country.at("treasury").get<double>()-before,net),"net credited once");
        check(country.at("last_economy_report").at("shogun_tariff")==signed_fee,"ledger exposes payment");
        check(!wc::collect_economy_country_ready(w,cfg,tag,month).at("ok").get<bool>(),"no second posting");
    }
    check(close_amount(total,0.) && contributors==33,"all paying clans balance to the last cent");
    check(frozen.at("JASH").at("shogun_payers")==contributors,"payer count");
    auto bad=w;
    bad["economy"]["frozen"]["JASH"]["shogun_tariff"]=5000.;
    bool rejected=false;
    try{wc::validate_economy_state(bad,cfg);}catch(const std::invalid_argument&){rejected=true;}
    check(rejected,"edited receipt cannot inflate the shogunate balance");

    // A campaign with a court requires investiture even after conquest.
    auto& seat=w["provinces"][jp::kyoto];
    seat["controller"]="JHOS";
    check(jp::holder(w)=="JASH","occupation alone does not usurp the title");
    const int before=md::force_capacity(w,"JHOS");
    seat["owner"]="JHOS";
    check(jp::holder(w)=="JASH","conquest alone does not appoint a shogun");
    w["ronin_court"]["court"]["support"]["JHOS"]=90.;
    w["countries"]["JHOS"]["prestige"]=60.;
    check(wc::jp_service::court_order(w,"JHOS","petition").at("ok"),"imperial investiture");
    check(jp::holder(w)=="JHOS" && md::force_capacity(w,"JHOS")>=before+1800,"capacity transfers with title");
    wc::validate_economy_state(w,cfg);
    const int old_size=md::national_men(w,"JHOS");
    wc::military_initialize(w);
    check(md::national_men(w,"JHOS")==old_size,"no army printed by changing office");
    wc::freeze_economy_ready(w,cfg,month);
    check(w.at("economy").at("frozen")==frozen,"current receipts stay locked");
    wc::freeze_economy_ready(w,cfg,month+1);
    check(w.at("economy").at("frozen").at("JHOS").at("shogun_tariff")>0. &&
          w.at("economy").at("frozen").at("JASH").at("shogun_tariff")<0.,"next month uses new shogun");
    // Disappearing between assessment and national payday cannot void a fee.
    const string lost="JROK";
    for(auto& p:w["provinces"])if(wc::province_owner(p)==lost)p["owner"]="JHOS";
    const auto& treasury=w["countries"][lost]["treasury"];
    const auto expected=treasury.get<double>()+w["economy"]["frozen"][lost]["shogun_tariff"].get<double>();
    wc::military_cleanup_eliminated(w,{lost});
    wc::military_cleanup_eliminated(w,{lost});
    check(close_amount(treasury.get<double>(),expected),"estate settled only once");
    check(!wc::collect_economy_country_ready(w,cfg,lost,month+1).at("ok").get<bool>(),"no later overpayment");
    seat["owner"]="Neutral";
    check(jp::holder(w)=="JHOS","court title survives losing Kyoto");
    // Before the imperial court model, the office followed Kyoto itself.
    w["ronin_court"]["court"].erase("title_holder");
    const auto vacant=wc::economy_snapshot(w,cfg);
    check(jp::holder(w).empty() && !vacant.at("owners").at("JHOS").contains("shogun_tariff"),"vacant office");
    seat["owner"]="JASH"; w["id"]="world_1400";
    check(jp::holder(w).empty() && md::force_capacity(w,"JASH")==600,"outside Japan has no shogun bonus");
}

int main() try {
    auto input=rules();
    input["command"]="start";
    wc::Simulation game;
    check(game.request(input).at("ok"),"Japan starts");
    const auto preview=game.request({{"command","finance"}}).at("finance");
    std::cout << preview.dump() << '\n';
    check(preview.at("shogun_tag")=="JASH" && preview.at("shogun_tariff")>35.,"finance reflects guard revenue");
    auto saved=game.request({{"command","save"}});
    auto& w=saved.at("state");
    auto cfg=input.at("economy_rules");
    for (const auto& id:cfg.at("japan_coast"))cfg["_harbor_sites"][id.get<std::string>()]=true;
    wc::economy_japan_buildings(cfg);
    opening(w,cfg);
    test_settlement(w,cfg);
    input["command"]="load";
    input["save"]=json::parse(saved.dump());
    check(game.request(input).at("ok"),"save reload");
    auto restored=game.request({{"command","save"}}).at("state");
    check(restored.at("military").at("armies")==w.at("military").at("armies") &&
          restored.at("economy").at("frozen")==w.at("economy").at("frozen"),"no duplicate guard or tariff on load");
    for(auto& row:w["economy"]["frozen"])for(const auto key:{"shogun_tag","shogun_tariff","shogun_payers"})row.erase(key);
    input["save"]=saved;
    check(game.request(input).at("ok"),"legacy frozen accounts remain valid");
    input["command"]="start";input["country"]="JHOS";input.erase("save");
    check(game.request(input).at("ok"),"non-shogun player start");
    auto result=game.request({{"command","finance"}}).at("finance");
    check(result.at("shogun_tariff")<0. && result.at("shogun_force_bonus")==0,"ordinary clan has outgoing tariff");
    auto ai=game.request({{"command","save"}}).at("state");
    check(md::national_men(ai,"JASH")==2400,"AI shogun receives same force");
    wc::military_tick(ai,2);
    check(ai.at("countries").at("JASH").at("army_capacity")==2600,"daily capacity remains in sync");
    std::cout << "PASS " << checks << " shogunate checks\n";
} catch(const std::exception& e) {
    std::cerr << "FAIL after " << checks << ": " << e.what() << '\n';return 1;
}
