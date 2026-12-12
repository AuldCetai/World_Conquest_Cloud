#include "../native/society.hpp"
#include "../native/economy.hpp"
#include "../native/state_finance.hpp"
#include "../native/trade_merchants.hpp"
#include <iostream>
#include <stdexcept>

using wc::json;
static int checks = 0;
static void check(bool passed, const char* message) {
    if (!passed) throw std::runtime_error(message);
    ++checks;
}
static bool near(double a, double b) { return std::abs(a-b) < 1e-8; }
static json province(int residents, int dev, const std::string& culture) {
    return {{"owner","A"},{"habitable",true},{"urban",residents/5},{"rural",residents-residents/5},
            {"development",{{"Agriculture",dev},{"Commerce",0},{"Infrastructure",0}}},
            {"demographics",{{"cultures",{{culture,100.}}},{"religions",{{"Local faith",100.}}}}}};
}
int main() try {
    json world = {{"countries",{{"A",json::object()},{"B",json::object()}}},
                  {"provinces",{{"1",province(100000,1,"Coastal")},{"2",province(50000,9,"Upland")}}}};
    auto shares = wc::society_shares(world,"A","cultures");
    check(near(shares["Coastal"],200./3.) && near(shares["Upland"],100./3.),"Population weighted national shares");
    world["provinces"]["1"]["development"]["Agriculture"]=0;
    check(near(wc::society_shares(world,"A","cultures")["Coastal"],200./3.),"Inhabited settlements with zero development counted");
    auto& p = world["provinces"]["2"];
    auto& parts = p["demographics"]["cultures"];
    parts={{"A",34.55},{"B",65.55},{"C",-.1}};
    wc::refresh_social_status(p);
    check(parts["C"]==0 && near(parts["A"].get<double>()+parts["B"].get<double>(),100.),"Legacy negative shares corrected");
    long long residents=0;
    for (const auto& n : p["demographics"]["social_counts"]) residents+=n.get<long long>();
    check(residents==50000,"Exclusive groups conserve population");
    auto& c=world["countries"]["A"];
    c["budget"]={{"cultural",0},{"development",0}}; c["primary_culture"]="A";
    auto before=parts["A"].get<double>();
    wc::monthly_society(world,"A");
    check(near(parts["A"],before+.03),"Sub-tenth monthly assimilation accumulates");
    wc::state_finance::refresh_if_needed(world);
    check(c["merchant_population"]==150000 && wc::trade_merchants::capacity(c)==2,"150000 residents provide the second slot");
    p["urban"]=p.at("urban").get<int>()-1;
    wc::state_finance::refresh_if_needed(world);
    check(c["merchant_population"]==149999 && wc::trade_merchants::capacity(c)==1,"Threshold updates on population loss");
    p["owner"]="B";
    wc::state_finance::refresh_if_needed(world);
    check(c["merchant_population"]==100000 && world["countries"]["B"]["merchant_population"]==49999,"Ownership transfer counts each resident once");
    c["agent_capacity"]={{"merchant",2}};
    check(wc::trade_merchants::capacity(c)==2,"Corps decision remains additive");
    world["actors"]["tasks"]={{"task-1",{{"role","merchant"},{"owner","A"}}},{"task-2",{{"role","priest"},{"owner","A"}}}};
    check(wc::trade_merchants::route_capacity(world,"A")==1,"One merchant task reserves exactly one slot");
    c["trade_routes_used"]=1;
    wc::trade_merchants::update_summary(c,1);
    check(c["agent_summary"]["merchant"]["available"]==0 && c["agent_summary"]["merchant"]["routes"]==1,"Route and assignment share the same pool");
    check(c["agent_summary"]["merchant"]["next_population"]==150000,"Next population threshold is visible");
    world["provinces"]["1"]["owner"]="Neutral";
    wc::state_finance::refresh_if_needed(world);
    check(wc::trade_merchants::capacity(c)==0,"Landless country has zero slots even with corps decision");
    // Cash is displayed in cents. Ten monthly gains or losses below one cent
    // must reach the treasury, including across a save/load and a repeated payday.
    for (double profit : {.004,-.004}) {
        json cash={{"day",1},{"provinces",json::object()},{"countries",{{"A",{{"treasury",100.},{"budget",{{"taxation",45}}}}}}}};
        double posted=0.;
        auto control=cash;
        for(int month=1;month<=10;++month) {
            for(auto* sample : {&cash,&control}) {
                (*sample)["economy"]={{"month",month},{"paid",json::array()},{"frozen",{{"A",{
                    {"gross",0.},{"upkeep",0.},{"net",0.},{"income",0.},{"cost",0.},{"trade",0.},
                    {"trade_exact", sample==&cash?profit:0.}}}}}};
            }
            const auto report=wc::collect_economy_country_ready(cash,json::object(),"A",month);
            wc::collect_economy_country_ready(control,json::object(),"A",month);
            posted+=report.at("trade").get<double>();
            const auto receipt=cash;
            check(!wc::collect_economy_country_ready(cash,json::object(),"A",month).value("ok",true) && cash==receipt,
                  "A repeated settlement cannot spend the fractional balance twice");
            if(month==5) cash=json::parse(cash.dump());
        }
        check(near(posted,10*profit),"Sub-cent signed trade survives round-trip and accumulates");
        check(near(cash["countries"]["A"]["treasury"].get<double>()-control["countries"]["A"]["treasury"].get<double>(),10*profit),
              "Sub-cent profit or loss eventually changes the real treasury");
    }
    std::cout << "PASS " << checks << " population and merchant checks\n";
} catch(const std::exception& e) {std::cerr << "FAIL " << e.what() << '\n';return 1;}
