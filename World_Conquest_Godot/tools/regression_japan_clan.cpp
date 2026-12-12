#include "native_test_support.hpp"
namespace h=wc::people::house;
using std::string;
constexpr auto clan="JASH";
static bool ok(const json& result){return result.value("ok",false);}
int main()try{
    auto input=rules();input["command"]="start";
    input["japan_technologies_json"]=read("data/content/japan_technologies.json").dump();
    wc::Simulation sim;
    auto traits=sim.request({{"command","clan_origins"},{"tags",json::array({"JASH","JYAM","JOUC"})}});
    check(traits["entries"]["JASH"]["origin"]=="Stewards"&&traits["entries"]["JYAM"]["origin"]=="Scholars"&&traits["entries"]["JOUC"]["origin"]=="Mariners","Preview before campaign");
    check(ok(sim.request(input)),"Japan start");
    auto view=sim.request({{"command","clan"}});
    check(ok(view) && view["dynasty"]=="Ashikaga","Ashikaga registry");
    const string ruler=view["household"]["ruler"],heir=view["household"]["heir"];
    check(ruler=="yoshimochi" && view["clan"]["regent"]=="yoshimitsu","Historical regency");
    check(view["heirs"].size()>=2 && view["regents"].size()>1,"Line and adult court");
    auto act=[&](string a,string target="",string field=""){return sim.request({{"command","clan_order"},{"action",a},{"target",target},{"field",field}});};
    auto save=[&](){return sim.request({{"command","save"}});};
    auto restore=[&](const json& saved){
        auto load=input;load["command"]="load";load["save_json"]=saved.dump();
        auto result=sim.request(load);
        if(!ok(result))throw std::runtime_error(result.value("message","load failed"));
    };
    auto initial=save();
    {
        auto scenario=initial["state"];
        auto& govt=scenario["countries"][clan];
        auto& people=scenario["people"]["records"];
        auto approx=[](double a,double b){return std::abs(a-b)<1e-8;};
        auto equalize=[&](const string& id,int n){
            for(auto k:{"administrative","diplomatic","military"})people.at(id)["skills"][k]=n;
        };
        auto governor=h::advisor(scenario,clan);
        const auto offices=govt["employed_advisors"];
        govt["employed_advisors"]=json::array();
        equalize(heir,3);equalize(governor,3);equalize(ruler,6);
        auto effect=h::council(scenario,clan);
        check(effect.income==0&&effect.trade==0&&effect.decay==0&&effect.upkeep==0,"Minor never stacks with regent");
        equalize(governor,6);
        wc::actors::refresh(scenario,clan);
        check(approx(govt["advisor_income_multiplier"],1.045)&&approx(govt["advisor_army_upkeep_multiplier"],.955),"Maximum ADM and MIL reach national budget");
        check(approx(govt["advisor_infamy_decay"],.15)&&approx(govt["jp_court_trade_pp"],3.),"DIP translates into infamy and trade");
        auto model=wc::economy_model(scenario,input["economy_rules"]);
        auto rate=wc::economy_detail::trade_rate(model,clan);
        model["nations"][clan].erase("jp_court_trade_pp");
        check(approx(rate-wc::economy_detail::trade_rate(model,clan),.03),"Trade pricing includes diplomatic skill");
        equalize(governor,0);equalize(heir,6);
        effect=h::council(scenario,clan);
        check(approx(effect.income,-3.6)&&approx(effect.upkeep,3.6)&&approx(effect.decay,-.12),"Weak governor, strong heir at one fifth weight");
        auto partner=h::family_member(scenario,clan,"Test","consort",22,true);
        h::assign(scenario,clan,"consort",partner);equalize(partner,6);
        check(approx(h::council(scenario,clan).trade,-1.2),"Consort at two fifths");
        govt["employed_advisors"]=offices;
        check(!offices.empty(),"Council populated");
        const auto official=offices.at(0).get<string>();
        scenario["people"]["clans"][clan]["regent"]=official;
        auto detail=h::council_view(scenario,clan);
        int applied=0;
        for(const auto& row:detail["members"])if(row["person"]["id"]==official&&row["active"]==true)++applied;
        check(applied==1,"Serving regent only counted once");
        wc::actors::refresh(scenario,clan);
        auto again=govt;
        wc::actors::refresh(scenario,clan);
        check(again==govt,"Council cannot compound on refresh");
        check(approx(govt["advisor_income_multiplier"],1.+.01*double(detail["totals"]["income"])),"Visible and applied totals match");
    }
    for(const auto& action:{"educate","regent","designate","marry","adopt","abdicate","legacy","bad"}){
        check(!ok(act(action,"bad-id","bad")),"Invalid target blocked");
        auto after=save();after["state"]["log"]=initial["state"]["log"];
        check(initial==after,"Rejected order has no side effects");
    }
    const string officer=view["regents"][1];
    check(ok(act("regent",officer)),"Replace regent");
    check(ok(act("educate",ruler,"diplomatic")),"Tutoring");
    check(!ok(act("educate",ruler,"administrative")),"Cannot duplicate");
    check(ok(act("designate",heir)),"Confirm heir");
    check(!ok(act("designate",view["heirs"][1])),"Nomination cooldown");
    string partner;
    for(const auto& candidate:view["matches"])if(candidate["blocked"]==""){partner=candidate["tag"];break;}
    check(!partner.empty() && ok(act("marry",partner)),"Eligible clan wedding");
    check(!ok(act("marry",partner)),"No duplicate pact");
    auto checkpoint=save();
    restore(checkpoint);
    auto current=sim.request({{"command","clan"}});
    check(current["clan"]["regent"]==officer && current["clan"]["student"]==ruler && current["clan"]["designated"]==heir,"Save and reload court choices");
    check(current["people"][heir]["spouse_name"].is_string(),"Marriage restored");
    auto w=checkpoint["state"];
    {
        auto bad=w;
        bad["people"]["clans"][clan]["journal"]="corrupt";
        bool rejected=false;
        try{h::validate_clans(bad);}catch(const std::invalid_argument&){rejected=true;}
        check(rejected,"Reject broken chronicle");
        auto war=w;
        auto& rel=war["military"]["relations"][wc::military_detail::pair(clan,partner)];
        const auto before=wc::systems::num(h::clan(war,clan),"legitimacy");
        wc::military_detail::break_clan_pact(war,rel,clan,partner);
        wc::military_detail::break_clan_pact(war,rel,clan,partner);
        check(!rel.contains("jp_ties_until")&&wc::systems::num(h::clan(war,clan),"legitimacy")==before-5,"War breaks pact immediately and only once");
        auto isolated=initial["state"];
        for(auto& [tag,country]:isolated["countries"].items())if(tag!=clan)country["eliminated"]=true;
        check(ok(h::wed(isolated,clan,"local"))&&!isolated["countries"].contains("local"),"Local match after unification");
        auto alone=w;
        for(const auto& adult:h::regents(alone,clan))wc::people::kill(alone,adult);
        h::reconcile(alone,clan);
        check(h::lives(alone,h::advisor(alone,clan)),"A minor retains an adult caretaker");
    }
    auto& p=w["people"]["records"];
    auto& c=w["countries"][clan];
    auto& house=w["people"]["clans"][clan];
    w["date"]["year"]=1401;h::tick(w,13);
    check(p[ruler]["skills"]["diplomatic"]==4 && !house.contains("student"),"Education credited");
    w["date"]["year"]=1402;h::tick(w,25);
    check(!house.contains("regent"),"Regency ends");
    wc::people::kill(w,ruler);h::tick(w,26);
    check(c["household_people"]["ruler"]==heir && !c["household_people"]["consort"].empty(),"Designated heir succeeds");
    check(!w["events"]["pending"].empty(),"Succession notice");
    check(p[heir]["roles"].is_array() && !h::wears(p[heir],"heir"),"Clear former office");
    c["treasury"]=1500;
    w["date"]["year"]=1420;
    house["designated"]=h::role(w,clan,"heir");
    house["nomination_until"]=h::month(w)+12;
    check(!ok(h::order(w,clan,{{"action","adopt"}})),"Adoption respects nomination lock");
    house.erase("nomination_until");
    check(ok(h::order(w,clan,{{"action","adopt"}})),"Adopt child");
    auto ward=h::role(w,clan,"heir");
    check(p[ward]["adopted_by"]==heir && p[ward]["parents"].empty(),"Preserve biological parentage");
    check(!ok(h::order(w,clan,{{"action","adopt"}})),"Adopt once");
    check(!ok(h::order(w,clan,{{"action","abdicate"}})),"No minor abdication");
    w["date"]["year"]=1440;
    check(ok(h::order(w,clan,{{"action","abdicate"},{"target",ward}})),"Retirement");
    check(h::role(w,clan,"ruler")==ward && h::wears(p[heir],"retired_ruler"),"Former ruler becomes elder");
    house["renown"]=30;
    check(ok(h::order(w,clan,{{"action","legacy"},{"target","administrative"}})),"Fund legacy");
    check(!ok(h::order(w,clan,{{"action","legacy"},{"target","military"}})),"Single family legacy");
    check(h::benefits(w,clan)["gold"]>=20,"Legacy affects annual revenue");
    house["renown"]=50;c["stability"]=45;
    check(ok(h::order(w,clan,{{"action","elders"}}))&&c["stability"]==48&&house["renown"]==30,"Use renown after establishing legacy");
    check(!ok(h::order(w,clan,{{"action","elders"}})),"Elders cooldown");
    wc::people::validate(w);h::validate_clans(w);
    auto elsewhere=w;elsewhere["id"]="world_1400";
    check(!ok(h::order(elsewhere,clan,{{"action","festival"}})),"Outside Japan");
    check(!ok(h::view(elsewhere,clan)),"No Japanese panel outside Japan");
    std::cout<<"Clan simulation "<<checks<<" checks passed\n";
    return 0;
}catch(const std::exception& e){std::cerr<<"FAIL "<<checks<<" "<<e.what()<<"\n";return 1;}
