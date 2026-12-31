// Standalone C++20. --campaign additionally runs the installed campaign in memory.
#include "native_test_support.hpp"
#include <cmath>

namespace court=wc::expansion;
namespace md=wc::military_detail;
using std::string;

namespace {
bool ok(const json& result){return result.value("ok",false);}
bool near(double x,double y){return std::abs(x-y)<1.e-8;}

json fixture(){
    json w={{"id","japan_1400"},{"player_tag","JMNG"},{"day",100},{"date",{{"year",1405}}},
            {"mandate_state",{{"holder","JMNG"},{"value",50.}}}};
    for(const string tag:{"JMNG","JM02","JM05","JM06","JM13","JM15","Other"}){
        w["countries"][tag]={{"region_pack",tag=="Other"?"korea":"ming"},{"capital",tag},
            {"treasury",250.41},{"governed_territories",10},{"merchant_population",100000},
            {"manpower_capacity",2000},{"manpower",2000},{"governed_development",tag=="JMNG"?100:10}};
        w["provinces"][tag]={{"owner",tag},{"controller",tag},{"x",tag=="JM05"?2000.:0.},{"y",0.}};
        w["military"]["armies"][tag]={{"owner",tag},{"regiments",json::array({{{"men",200}}})}};
        if(tag!="JMNG")w["nation"]["subjects"][tag]={{"kind","tributary"},{"overlord","JMNG"},{"since_day",5}};
    }
    w["military"]["armies"]["JMNG"]["regiments"][0]["men"]=4000;
    w["military"]["armies"]["gone"]={{"owner","JM02"},{"status","disbanded"},{"regiments",json::array({{{"men",300}}})}};
    w["countries"]["JMNG"]["manpower"]=1983;
    w["countries"]["JMNG"]["treasury"]=99.12;
    w["countries"]["JM06"]["governed_development"]=200;
    w["provinces"]["JM13"]["controller"]="Other";
    w["military"]["relations"][md::pair("JM15","Other")]["status"]="war";
    return w;
}

json view(const json& w){return court::imperial_reserves(w,"JMNG");}
double balance(const json& w,const string& tag){return w.at("countries").at(tag).at("treasury").get<double>();}
int men(const json& w,const string& tag){return w.at("countries").at(tag).at("manpower").get<int>();}
bool charged(const json& w,const string& tag){
    return md::subject_liberty(w,tag).at("breakdown").value("Extraordinary requisition",0.)==4.;
}

void calls(){
    auto w=fixture();
    const auto base=w;
    const auto preview=view(w);
    const auto& total=preview.at("total");
    check(base==w && preview.at("districts")==5 && preview.at("cooperating")==2,"Two cooperative districts, pure preview");
    check(total.at("population")==600000 && total.at("troops")==5000 && total.at("manpower")==11983 &&
          near(total.at("gold").get<double>(),1351.17),"Totals exclude foreign tributary and disbanded troops");
    check(preview.at("crown").at("troops")==4000 && preview.at("crown").at("population")==100000,"Separate imperial figures");
    check(preview.at("silver").at("amount")==30.06 && preview.at("silver").at("contributors")==2,"Remoteness and cents");
    check(preview.at("reserves").at("amount")==17,"Imperial room caps the levy");
    check(!ok(court::imperial_call(w,"JM02","silver")) && !ok(court::imperial_call(w,"JMNG","invalid")) && base==w,
          "Unauthorized and invalid requests cannot mutate the world");
    const auto paid=court::imperial_call(w,"JMNG","silver");
    check(ok(paid) && paid.at("amount")==30.06 && near(balance(w,"JMNG"),129.18),"Quote matches credited silver");
    check(near(balance(w,"JM02"),230.37) && near(balance(w,"JM05"),240.39),"Each local debit matches distance");
    check(view(w).at("total")==total && w.at("mandate_state").at("value")==46.,"No resources created or lost");
    check(charged(w,"JM02") && charged(w,"JM05") && !charged(w,"JM06") && !charged(w,"JM13") &&
          !charged(w,"JM15"),"Exactly four liberty only for contributing districts");
    auto saved=json::parse(w.dump());
    check(view(saved).at("cooldown")==365 && !ok(court::imperial_call(saved,"JMNG","reserves")) && saved==w,
          "Shared annual limit survives serialization");
    saved["nation"]["subjects"]["JM02"]["since_day"]=200;
    check(!charged(saved,"JM02"),"A new contract removes the old charge");
    w["day"]=464;
    check(charged(w,"JM02") && view(w).at("cooldown")==1,"Last cooldown day");
    w["day"]=465;
    check(!charged(w,"JM02") && view(w).at("cooldown")==0,"Liberty charge expires exactly after a year");
    const auto transfer=court::imperial_call(w,"JMNG","reserves");
    check(ok(transfer) && transfer.at("amount")==17 && men(w,"JMNG")==2000 &&
          men(w,"JM02")+men(w,"JM05")==3983 && view(w).at("total")==total,"Proportional constrained levy conserves manpower");
    w=base;
    w["countries"]["JMNG"]["manpower"]=2000;
    const auto full=w;
    check(!ok(court::imperial_call(w,"JMNG","reserves")) && w==full,"Full imperial reserves cost nothing");
    w=base;
    w["mandate_state"]["value"]=3.99;
    const auto poor=w;
    check(!ok(court::imperial_call(w,"JMNG","silver")) && w==poor,"Mandate below four blocks orders");
    w["mandate_state"]["value"]=4.;
    check(view(w).at("silver").at("amount")<preview.at("silver").at("amount") &&
          ok(court::imperial_call(w,"JMNG","silver")) && w["mandate_state"]["value"]==0.,"Mandate scales access and four suffices");
    w=base;
    for(const auto* tag:{"JM02","JM05"}){
        w["countries"][tag]["manpower"]=1000;
        w["countries"][tag]["monthly_army_upkeep"]=100;
    }
    const auto protected_state=w;
    check(!ok(court::imperial_call(w,"JMNG","silver")) && !ok(court::imperial_call(w,"JMNG","reserves")) &&
          w==protected_state,"Protected local floors cannot be requisitioned");
    w=base;
    w["countries"]["JMNG"]["manpower"]=0;
    const auto player=w;
    court::reserve_ai(w,"JMNG");
    check(w==player,"AI leaves human throne untouched");
    w["player_tag"]="Other";
    court::reserve_ai(w,"JMNG");
    check(men(w,"JMNG")==150 && charged(w,"JM02") && w.at("mandate_state").at("value")==46.,"AI calls through same resolver");
    const auto cooling=w;
    court::reserve_ai(w,"JMNG");
    check(w==cooling,"AI obeys cooldown");
    w=base;
    w["player_tag"]="Other";
    w["countries"]["JMNG"]["treasury"]=1.;
    court::reserve_ai(w,"JMNG");
    check(near(balance(w,"JMNG"),31.06) && charged(w,"JM05"),"AI may call silver when cash is short");
}

void campaign(){
    auto input=rules();
    input["map"]=read("data/scenarios/japan_1400/campaign_frontier.json");
    input["army_supplies"]=read("data/content/army_supplies.json");
    input["national_ideas"]=read("data/content/national_ideas_experimental.json");
    input["japan_technologies_json"]=read("data/content/japan_technologies.json").dump();
    input["command"]="start";
    input["country"]="JMNG";
    wc::Simulation game;
    check(ok(game.request(input)),"Expanded Ming campaign starts");
    const auto report=[&](){return game.request({{"command","mandate_status"}}).at("mandate").at("reserves");};
    const auto starting=report();
    std::cout << "Opening reserves " << starting.dump() << '\n';
    check(starting.at("districts")==16 && starting.at("total").at("population")>starting.at("crown").at("population"),
          "All 16 internal districts count toward the imperial total");
    check(starting.at("crown").at("troops")==3200 && starting.at("total").at("troops")>25000,
          "The guard is powerful but most troops remain local");
    const auto request=json{{"command","imperial_call"},{"type","silver"}};
    const auto result=game.request(request);
    check(ok(result) && result.at("amount")==starting.at("silver").at("amount"),"Command charges exactly the preview");
    input["command"]="load";
    input["save_json"]=game.save_text();
    check(ok(game.request(input)) && report().at("cooldown")==365 && !ok(game.request(request)),
          "Cooldown persists through an actual save and load");
}
}

int main(int argc,char** argv)try{
    calls();
    if(argc>1 && string(argv[1])=="--campaign")campaign();
    std::cout << "MING_RESERVES checks=" << checks << " failures=0\n";
    return 0;
}catch(const std::exception& e){std::cerr<<"FAIL after "<<checks<<" checks: "<<e.what()<<'\n';return 1;}
