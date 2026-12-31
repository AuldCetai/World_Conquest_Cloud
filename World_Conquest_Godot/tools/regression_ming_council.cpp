// Standalone C++20. Run in the Godot directory. All states are disposable.
// --campaign additionally exercises command dispatch and save/load on the full map.
#include "native_test_support.hpp"
#include <cmath>

namespace council = wc::expansion;
namespace offices = wc::commissions;
namespace military = wc::military_detail;
namespace effects = wc::mandate_effects;
using std::string;

namespace {
bool near(double x, double y) { return std::abs(x-y)<1.e-8; }
bool ok(const json& r) { return r.value("ok",false); }
json fixture() {
    json w = {{"id","japan_1400"},{"day",100},{"date",{{"year",1400},{"month",4},{"day",10}}},
              {"player_tag","JMNG"},{"country_rules",read("data/content/country_governance.json")},
              {"mandate_state",{{"holder","JMNG"},{"value",50.},{"reforms",0},{"last_month",0}}}};
    for (const string tag : {"JMNG","JM01","JM02","JM06","JM10","JM15","FOREIGN"}) {
        const auto seat = "seat-"+tag;
        w["countries"][tag] = {{"name",tag},{"capital",seat},{"governed_territories",1},
            {"governed_development",tag=="JMNG"?100:20},{"treasury",100.},{"stability",70.},
            {"region_pack",tag=="FOREIGN"?"korea":"ming"}};
        w["provinces"][seat] = {{"habitable",true},{"owner",tag},{"controller",tag},{"authority",70.},
            {"water",false},{"rural",200},{"urban",100},{"region_pack",tag=="FOREIGN"?"korea":"ming"}};
    }
    for (const string tag : {"JM01","JM02","JM06","JM10","JM15","FOREIGN"}) {
        if (!ok(wc::nation_establish_subject_ready(w,"JMNG",tag,"tributary",1)))
            throw std::runtime_error("Bad test contract for "+tag);
    }
    w["nation"]["receipts"] = json::object();
    w["countries"]["JMNG"]["household_people"]["ruler"] = "holder";
    w["people"]["records"]["holder"] = {{"name","Test Emperor"},{"legitimacy",80}};
    return w;
}

json liberty(const json& w,const string& tag) { return military::subject_liberty(w,tag); }
double pressure(const json& w,const string& tag) { return liberty(w,tag).at("value").get<double>(); }
double tax(json& w,const string& tag,int month,double gross=100.) {
    return wc::nation_tribute_ready(w,{{"vassal_income_share",.1}},tag,month,gross);
}
double funds(const json& w,const string& tag) { return w.at("countries").at(tag).at("treasury").get<double>(); }
double mandate(const json& w) { return w.at("mandate_state").at("value").get<double>(); }

void offices_and_dues() {
    auto w=fixture();
    const auto before=w;
    const auto book=council::provincial_book(w,"JMNG");
    const auto& districts=book.at("districts");
    check(before==w && book.at("ruler")==true && book.at("orders").size()==3,"Read-only imperial council");
    check(districts.size()==5 && !districts.contains("FOREIGN") && !districts.contains("JMNG"),
          "Only Ming jurisdictions under the current Emperor appear");
    check(districts.at("JM01").at("title")=="Princely household" && districts.at("JM01").at("dues")==8,
          "Yan princely office");
    check(districts.at("JM02").at("dues")==6 && districts.at("JM06").at("dues")==10 &&
          districts.at("JM10").at("dues")==4 && districts.at("JM15").at("dues")==12,
          "Guard, civil, native and coastal dues");
    check(near(effects::hiring_multiplier(w,"JM02"),.88) && near(effects::hiring_multiplier(w,"JM10"),1.04)
          && near(effects::unrest(w,"JM10"),-2.), "Office effects reach recruitment and unrest");
    check(!liberty(w,"JM02").at("breakdown").contains("Tributary autonomy") &&
          liberty(w,"FOREIGN").at("breakdown").at("Tributary autonomy")==20, "Ordinary tributary autonomy preserved abroad");
    check(near(tax(w,"JM15",1),12.) && near(funds(w,"JM15"),88.) && near(funds(w,"JMNG"),112.),
          "Coastal dues paid once to the throne");
    check(near(tax(w,"JM15",1),0.) && near(funds(w,"JMNG"),112.),"Idempotent receipts");
    check(near(tax(w,"FOREIGN",1),12.5),"External tribute still follows national rules");
    w["countries"]["JM10"]["treasury"]=2.;
    check(near(tax(w,"JM10",1),2.) && near(funds(w,"JM10"),0.),"Dues capped by cash");
    w["nation"]["subjects"]["JM02"]["kind"]="vassal";
    check(!offices::internal(w,"JM02") && near(tax(w,"JM02",1),10.),"An ordinary vassal is not an internal commission");
    w["countries"]["JM06"]["eliminated"]=true;
    check(!offices::internal(w,"JM06"),"Eliminated administrations excluded");
}

void succession_and_mandate() {
    auto w=fixture();
    const auto before=w;
    const auto outlook=council::mandate_projection(w);
    const auto& parts=outlook.at("breakdown");
    check(w==before && parts.at("Jingnan succession struggle")==-.15,"Jingnan projection is read-only");
    check(near(pressure(w,"JM01"),47.) && near(effects::unrest(w,"JM01"),3.),"Yan starts with dynastic pressure and unrest");
    check(near(parts.at("Provincial cooperation").get<double>(),.155),"Four loyal and one uneasy internal district");
    w["countries"]["JM01"]["governed_development"]=30;
    check(near(pressure(w,"JM01"),50.) && near(tax(w,"JM01",1),8.),"Exactly 50 still pays dues");
    w["countries"]["JM01"]["governed_development"]=31;
    check(near(pressure(w,"JM01"),50.3) && near(tax(w,"JM01",2),0.),"Above 50 withholds dues");
    check(council::provincial_book(w,"JM01").at("districts").at("JM01").at("suspended")==true,
          "Court and settlement agree on suspension");
    w["provinces"]["seat-JM02"]["controller"]="FOREIGN";
    check(near(council::mandate_projection(w).at("breakdown").at("Withholding or occupied districts").get<double>(),-.07),
          "Occupied seat and withholding district each reduce Mandate");
    w["date"]["year"]=1402;
    check(offices::crisis(w,"JM01") && !offices::crisis(w,"JM02"),"Yan pressure through 1402 only");
    w["date"]["year"]=1403;
    check(near(pressure(w,"JM01"),18.3) && near(effects::unrest(w,"JM01"),0.) &&
          !council::mandate_projection(w).at("breakdown").contains("Jingnan succession struggle"),
          "Succession effects expire together in 1403");
    w["date"]["year"]=1400;
    w["mandate_state"]["holder"]="JM02";
    check(!offices::crisis(w,"JM01") && !offices::internal(w,"JM01"),"New sovereign does not inherit the original Yan crisis");
    w=before;
    w["mandate_state"]["value"]=20.;
    check(near(pressure(w,"JM01"),53.) && near(effects::unrest(w,"JM01"),4.5),"Low Mandate worsens provincial pressure");
    const auto gain=council::mandate_projection(w).at("monthly_gain").get<double>();
    council::month(w,4);
    check(near(mandate(w),20.+gain),"Monthly settlement uses the preview");
    const auto applied=w;
    council::month(w,4);
    check(w==applied,"Same month cannot credit Mandate twice");
}

void annual_orders() {
    auto w=fixture();
    const auto before=w;
    check(!ok(council::commission(w,"JMNG","JM02","bogus")) &&
          !ok(council::commission(w,"FOREIGN","JM02","muster")) &&
          !ok(council::commission(w,"JMNG","FOREIGN","audit")) && w==before,
          "Bad order, foreign actor and external target all leave state intact");
    w["military"]["relations"][military::pair("JM02","JMNG")]["status"]="war";
    check(!ok(council::commission(w,"JM02","JM02","muster")) && !ok(council::commission(w,"JMNG","JM02","muster")),
          "Rival courts may not issue charges to one another");
    w=before;
    w["countries"]["JM02"]["treasury"]=24.99;
    w["mandate_state"]["value"]=1.99;
    const auto poor=w;
    check(!ok(council::commission(w,"JM02","JM02","audit")) &&
          !ok(council::commission(w,"JMNG","JM02","relief")) && w==poor,"Strict cost checks before mutation");
    w["countries"]["JM02"]["treasury"]=25.;
    w["mandate_state"]["value"]=2.;
    check(ok(council::commission(w,"JM02","JM02","muster")) && near(funds(w,"JM02"),0.) && near(mandate(w),2.),
          "Governor pays exactly 25 gold without spending Mandate");
    check(ok(council::commission(w,"JMNG","JM10","relief")) && near(mandate(w),0.) && near(funds(w,"JM10"),100.),
          "Imperial order drains exactly two Mandate without charging local gold");
    check(near(offices::district(w,"JM10").dues(),0.) && near(tax(w,"JM10",5),0.),"Granaries can suspend native dues entirely");
    w=before;
    const auto recruit=[&](){return military::recruitment_price(w,w.at("countries").at("JM02"),"JM02","infantry",military::unit("infantry"));};
    const auto cost=recruit();
    check(ok(council::commission(w,"JM02","JM02","muster")) && recruit()<cost &&
          near(effects::hiring_multiplier(w,"JM02"),.73) && near(effects::unrest(w,"JM02"),1.) &&
          near(pressure(w,"JM02"),13.) && near(tax(w,"JM02",1),4.),"Muster affects recruitment, unrest, liberty and dues");
    const auto active=w;
    check(!ok(council::commission(w,"JMNG","JM02","audit")) && w==active,"Concurrent imperial order cannot replace a local charge");
    check(ok(council::commission(w,"JM06","JM06","audit")) && near(tax(w,"JM06",1),14.) &&
          near(effects::unrest(w,"JM06"),1.) && near(pressure(w,"JM06"),14.),"Audit raises dues and unrest");
    check(ok(council::commission(w,"JM01","JM01","relief")) && near(tax(w,"JM01",1),4.) &&
          near(pressure(w,"JM01"),38.) && near(effects::unrest(w,"JM01"),0.),"Relief eases Yan unrest and pressure");
    w=json::parse(active.dump());
    const auto local=council::provincial_book(w,"JM02");
    check(local.at("ruler")==false && local.at("districts").at("JM02").at("local")==true &&
          local.at("districts").at("JM02").at("days")==365,"Local view survives serialization");
    w["day"]=464;
    check(offices::district(w,"JM02").days==1 && !council::commission_block(w,"JM02","JM02").empty(),"Last active day");
    w["day"]=465;
    check(offices::district(w,"JM02").days==0 && near(recruit(),cost) && ok(council::commission(w,"JMNG","JM02","audit")),
          "Expiry restores base conditions and permits renewal on day 365");
    w=active;
    w["nation"]["subjects"]["JM02"]["since_day"]=101;
    check(!offices::district(w,"JM02").charge && council::commission_block(w,"JMNG","JM02").empty(),
          "Re-established subject contract cancels old orders");
    w["countries"]["JM02"]["governed_territories"]=0;
    check(!ok(council::commission(w,"JM02","JM02","audit")),"A landless administration cannot issue orders");
}

void ai_and_reform() {
    auto w=fixture();
    const auto before=w;
    council::ai(w,"JMNG");
    check(w==before,"AI never commands the human Emperor");
    w["player_tag"]="FOREIGN";
    w["mandate_state"]["value"]=44.;
    const auto scarce=w;
    council::commission_ai(w,"JMNG");
    check(w==scarce,"AI keeps a reserve of Mandate");
    w["mandate_state"]["value"]=50.;
    w["military"]["wars"]["frontier"]={{"active",true},{"a","JMNG"},{"b","OUT"}};
    w["military"]["relations"]["JMNG|OUT"]={{"status","war"}};
    council::commission_ai(w,"JMNG");
    check(w["mandate_state"]["commissions"]["JM01"]["order"]=="relief" && near(mandate(w),48.),
          "AI prioritizes relief in an uneasy province");
    w["day"]=189;
    council::commission_ai(w,"JMNG");
    check(w["mandate_state"]["commissions"].size()==1,"No repeat visit within 90 days");
    w["day"]=190;
    council::commission_ai(w,"JMNG");
    check(w["mandate_state"]["commissions"]["JM02"]["order"]=="muster" && near(mandate(w),46.),"Wartime muster after 90 days");
    w=before;
    w["player_tag"]="JM01";
    council::commission_ai(w,"JMNG");
    check(!w["mandate_state"]["commissions"].contains("JM01") &&
          w["mandate_state"]["commissions"]["JM02"]["order"]=="audit","AI preserves the human governor's choice and audits a stable district");
    w=before;
    w["mandate_state"]["reforms"]=6;
    w["mandate_state"]["value"]=75.;
    w["military"]["armies"]["Yan"]={{"owner","JM01"},{"province","seat-JM01"},{"regiments",json::array()}};
    wc::country_law_effects(w,"JMNG");
    const auto old=w;
    check(!ok(council::reform(w,"JM02",7)) && !ok(council::reform(w,"JMNG",6)) && w==old,
          "Only the Emperor may enact the next reform");
    check(ok(council::reform(w,"JMNG",7)) && near(mandate(w),0.) && w["mandate_state"]["reforms"]==7,
          "Final reform spends 75 Mandate");
    check(w.at("nation").at("subjects")==old.at("nation").at("subjects") &&
          w.at("military").at("armies")==old.at("military").at("armies"),"Reform retains every government and army");
    for (const auto& [id,p] : old.at("provinces").items())
        check(w.at("provinces").at(id).at("owner")==p.at("owner") && w.at("provinces").at(id).at("controller")==p.at("controller"),
              "Final reform leaves ownership and control unchanged");
    check(near(w.at("countries").at("JMNG").at("law_income_multiplier").get<double>(),
               1.05*old.at("countries").at("JMNG").at("law_income_multiplier").get<double>()),
          "Seventh law grants the configured five percent income bonus");
    check(liberty(w,"JM02").at("breakdown").at("Unified registers")==-6 &&
          !liberty(w,"FOREIGN").at("breakdown").contains("Unified registers"),
          "Unified registers reduce liberty only for internal administrations");
}

void campaign() {
    auto input=rules();
    input["command"]="start";
    input["country"]="JMNG";
    input["map"]=read("data/scenarios/japan_1400/campaign_frontier.json");
    input["army_supplies"]=read("data/content/army_supplies.json");
    input["national_ideas"]=read("data/content/national_ideas_experimental.json");
    input["japan_technologies_json"]=read("data/content/japan_technologies.json").dump();
    wc::Simulation game;
    const auto start=game.request(input);
    if (!ok(start)) throw std::runtime_error(start.value("message","Failed to start campaign"));
    auto book=[&](){return game.request({{"command","mandate_status"}}).at("mandate").at("provincial_book");};
    const auto opening=book();
    check(opening.at("ruler")==true && opening.at("districts").size()==16 &&
          opening.at("districts").at("JM01").at("crisis")==true,"All sixteen local governments open in the real campaign");
    const json command={{"command","ming_commission"},{"country","JM01"},{"order","relief"}};
    const auto order=game.request(command);
    if (!ok(order)) throw std::runtime_error(order.value("message","Real order failed"));
    check(book().at("districts").at("JM01").at("days")==365 && !ok(game.request(command)),
          "Command dispatch blocks a duplicate charge");
    input["command"]="load";
    input["save_json"]=game.save_text();
    const auto loaded=game.request(input);
    if (!ok(loaded)) throw std::runtime_error(loaded.value("message","Real load failed"));
    check(book().at("districts").at("JM01").at("days")==365,"Full campaign save/load retains the order");
}
}

int main(int argc,char** argv) try {
    offices_and_dues();
    succession_and_mandate();
    annual_orders();
    ai_and_reform();
    if (argc>1 && string(argv[1])=="--campaign") campaign();
    std::cout << "MING_COUNCIL checks=" << checks << " failures=0\n";
    return 0;
} catch(const std::exception& e) {
    std::cerr << "FAIL after " << checks << " checks: " << e.what() << '\n';
    return 1;
}
