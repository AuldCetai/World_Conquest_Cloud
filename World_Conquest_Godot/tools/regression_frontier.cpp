// C++20 standalone test. Run from the game root. Uses production charts, real
// simulation commands and in-memory save files. Pass --quick for four starts.
#include "native_test_support.hpp"
#include <chrono>
#include <cmath>
#include <set>

namespace md = wc::military_detail;
using std::string;
using Clock = std::chrono::steady_clock;
static string phase;

static void require(bool test, const string& message) {
    if (!test) throw std::runtime_error(message);
    ++checks;
}

static json request(wc::Simulation& sim,const json& in) {
    auto answer = sim.request(in);
    require(answer.value("ok",false), in.at("command").get<string>() + " rejected: " +
            answer.value("message",answer.value("reason",string("unspecified"))));
    return answer;
}

static void advance(wc::Simulation& sim,int until) {
    auto s = request(sim,{{"command","snapshot"}});
    for (int tries=0; tries<200 && s.at("day").get<int>()<until; ++tries) {
        require(!s.at("game_over").get<bool>(), "Premature game over");
        if (!s.at("events").empty()) {
            const auto& event = s.at("events").front();
            require(event.value("type","")!="jp_choice" || event.contains("regional_art"), "Japanese event outside Japan");
            s = request(sim,{{"command","event"},{"option",event.contains("regional_art")?1:0},{"compact_snapshot",true}});
        } else {
            const int day = s.at("day");
            s = request(sim,{{"command","advance"},{"days",until-day},{"compact_snapshot",true}});
            require(s.at("day").get<int>()>day, "Clock stuck");
        }
    }
    require(s.at("day")==until, "Failed to reach target day");
}

static void check_world(const json& map,const json& w,const std::set<string>& roster) {
    const auto& ps = w.at("provinces");
    const auto& countries = w.at("countries");
    const auto& ledger = w.at("economy").at("frozen");
    const auto& records = w.at("people").at("records");
    const auto& leaders = w.at("nation").at("leaders");
    std::set<string> armies;
    for (const auto& [id,a] : w.at("military").at("armies").items()) {
        const auto owner = a.at("owner").get<string>();
        require(!md::neutral(owner), "Neutral army on opening day");
        if (!roster.count(owner)) continue;
        const auto general=a.value("general_id","");
        require(leaders.contains(general) && leaders.at(general).at("owner")==owner &&
                w.at("nation").at("assignments").at(id)==general, "Unassigned general "+owner);
        const auto& officer=records.at(leaders.at(general).at("person_id").get<string>());
        require(officer.at("country")==owner && !officer.at("name").get<string>().empty(),"Foreign officer "+owner);
        require(armies.insert(owner).second && md::men(a)>0 && a.at("province")==countries.at(owner).at("capital"),
                "Unexpected field army "+owner);
    }
    check(armies==roster,"Some new countries have no opening force");
    check(ledger.at("JASH").contains("shogun_tag"),"Japanese levy disappeared");
    int nomads=0;
    for (const auto& tag : roster) {
        const auto& c = countries.at(tag);
        const auto& original=map.at("countries").at(tag);
        require(!ledger.at(tag).contains("shogun_tariff") && !ledger.at(tag).contains("shogun_tag"),"Taxed by shogun "+tag);
        for(const auto field:{"primary_culture","primary_religion","capital","dynasty","local_style"})
            require(c.at(field)==original.at(field),tag+" differs from survey for "+field);
        require(c.at("treasury").is_number() && std::isfinite(c.at("treasury").get<double>()),"Treasury "+tag);
        require(ps.at(c.at("capital").get<string>()).at("owner")==tag,"Displaced capital "+tag);
        const auto& ruler=records.at(c.at("household_people").at("ruler").get<string>());
        require(ruler.at("name")==original.at("starting_ruler"),"Ruler changed "+tag);
        if(original.value("nomadic",false)) {
            require(c.at("government_type")=="tribal","Unexpected steppe government "+tag);
            ++nomads;
        }
    }
    check(nomads>0,"No nomadic groups");
    long long population=0;
    int districts=0,neutral=0,ferries=0,gateways=0;
    for(const auto& [id,source]:map.at("provinces").items()){
        if(!wc::frontier::member(source))continue;
        const auto& p=ps.at(id);
        for(const auto key:{"owner","controller","urban","rural","market","development"})
            require(p.at(key)==source.at(key),"Opening field changed "+id+" "+key);
        const auto& d=p.at("demographics");
        for(const auto key:{"cultures","religions"}){
            const auto& original=source.at("demographics").at(key);
            const auto& fresh=d.at(key);
            if(original==fresh)continue;
            // The player receives the first scheduled monthly settlement
            // immediately. At 25 cultural budget that transfers 0.055 points.
            require(source.at("owner")==w.at("player_tag") && original.size()==1 && fresh.size()==2,
                    "Altered demographics "+id+" "+fresh.dump());
            const auto& c=countries.at(source.at("owner").get<string>());
            const auto primary=c.at(string(key)=="cultures"?"primary_culture":"primary_religion").get<string>();
            require(std::abs(fresh.at(original.begin().key()).get<double>()-99.945)<1e-8 &&
                    std::abs(fresh.at(primary).get<double>()-.055)<1e-8,"Unexpected settlement change "+id);
        }
        const int people=p.at("urban").get<int>()+p.at("rural").get<int>();
        const auto& counts=d.at("social_counts");
        int total=0;
        for(const auto& n:counts)total+=n.get<int>();
        require(people>0 && total==people,"Invalid social partition "+id);
        if(p.at("owner")=="Neutral"){
            require(counts.at("Nomads")==std::llround(people*d.at("social_profile").at("nomad_share").get<double>()),
                    "Neutral district forced to nomadic "+id);
            ++neutral;
        }
        for(const auto& dest:md::travel_neighbors(p)){
            const auto target=dest.get<string>();
            const auto& to=ps.at(target);
            const auto& back=md::travel_neighbors(to);
            require(std::find(back.begin(),back.end(),id)!=back.end(),"One-way edge "+id+" > "+target);
            if(!wc::frontier::member(to))++gateways;
            if(md::object(p,"ferry_neighbors").contains(target)){
                require(to.at("ferry_neighbors").at(id)==p.at("ferry_neighbors").at(target),"Ferry mismatch "+id);
                ++ferries;
            }
        }
        population+=people;
        ++districts;
    }
    check(neutral && gateways && ferries,"Missing unclaimed districts or cross-border links");
    std::cout << "Opening census " << population << " in " << districts << " districts, "
              << neutral << " neutral, " << gateways << " gateways, " << ferries << " outbound ferry legs\n";
}

static void local_stories(const json& world) {
    phase="regional story draws and choices";
    wc::jp_events::Catalog table;
    auto jp=read("data/events/japan_events_1400_1600.json");
    const auto regional=read("data/events/frontier_events.json");
    jp["selection_rules"]["monthly_gate_pct"]["peace"]=100;
    table.configure(jp,regional);
    std::set<string> styles,drawn;
    for(const auto& [tag,c]:world.at("countries").items()) {
        const auto style=wc::frontier_events::style(world,tag);
        if(style.empty() || !styles.insert(style).second)continue;
        const string cap=c.at("capital");
        json w={{"countries",{{tag,c}}},{"id","japan_1400"},{"region_modules",world.at("region_modules")},
            {"provinces",{{cap,world.at("provinces").at(cap)}}},{"player_tag",tag},
            {"events",{{"pending",json::array()},{"seed",437}}},{"date",{{"day",1},{"year",1400}}}};
        auto& realm=w["countries"][tag];
        realm["manpower"]=0;
        realm["corruption"]=2.;
        realm["stability"]=60.;
        realm["prestige"]=5.;
        realm["treasury"]=1000.;
        std::set<string> found;
        for(int month=1;month<=480 && found.size()<6;++month){
            w["date"]["month"]=(month-1)%12+1;
            w["date"]["year"]=1400+(month-1)/12;
            // Rotate the guaranteed test draws through every season.
            if(month%13!=1)continue;
            table.income(w,tag,month,36.);
            table.monthly(w,month);
            auto& pending=w["events"]["pending"];
            if(pending.empty())continue;
            const auto card=pending.front();
            const string id=card.at("id");
            const auto& def=table.get(id);
            require(def.at("regional_style")==style && wc::frontier_events::in_season(def,w.at("date")),"Wrong season or realm "+id);
            found.insert(id);
            drawn.insert(id);
            require(card.at("options")[0].at("enabled") && card.at("options")[1].at("enabled"),"Choice missing "+id);
            auto poor=w;
            poor["countries"][tag]["treasury"]=0;
            table.answer(poor,0,month);
            require(!poor.at("events").at("pending").empty() && !poor.at("events").at("pending")[0].at("options")[0].at("enabled").get<bool>(),"Unfunded action "+id);
            table.answer(poor,1,month);
            require(poor.at("events").at("pending").empty() && poor.at("events").at("jp").at(tag).at("choices").at(id)=="B","Free action "+id);
            auto funded=w;
            table.answer(funded,0,month);
            require(funded.at("events").at("pending").empty() && funded.at("countries").at(tag).at("treasury")<realm.at("treasury"),"Payment "+id);
            if(id.ends_with("_trade")){
                auto& nation=funded.at("countries").at(tag);
                require(nation.at("jp_event_trade_pp")==9,"Trade reward");
                wc::jp_effects::expire(funded,month+24);
                require(!nation.contains("jp_event_trade_pp"),"Trade reward expiry");
            }
            table.answer(w,1,month);
        }
        require(found.size()==6,"Did not draw all stories "+tag);
    }
    require(styles.size()==12 && drawn.size()==72,"Incomplete regional stories");
    std::cout << "Regional stories 12 groups, 72 events, both choices and expiry tested\n";
}

static void voyage(wc::Simulation& sim,json& input,const std::set<string>& roster) {
    phase="opening census";
    const auto save=json::parse(sim.save_text());
    const auto& w=save.at("state");
    check_world(input.at("map"),w,roster);
    local_stories(w);
    const auto court=request(sim,{{"command","imperial_court"}});
    for(const auto& row:court.at("standings"))
        require(!roster.count(row.at("tag").get<string>()),"Frontier clan listed at Japanese court");
    phase="ferry";
    const auto home=w.at("countries").at("PSUG").at("capital").get<string>();
    const auto& ps=w.at("provinces");
    string army,target;
    for(const auto& [id,a]:w.at("military").at("armies").items())if(a.at("owner")=="PSUG")army=id;
    for(const auto& [id,d]:ps.at(home).at("ferry_neighbors").items())if(ps.at(id).at("owner")=="PSUG")target=id;
    check(!army.empty()&&!target.empty(),"Missing Sugbo army or ferry");
    auto moved=request(sim,{{"command","move"},{"army",army},{"province",target}});
    check(moved.at("route")==json::array({home,target}),"Unexpected detour");
    const int days=moved.at("travel_days");
    require(days>0 && days==md::travel_days(w,w.at("military").at("armies").at(army),home,target),"Broken crossing ETA");
    phase="regional trade";
    auto finance=request(sim,{{"command","finance"},{"compact",true}});
    const auto& market=finance.at("market");
    require(market.at("names").size()==31 && !finance.at("finance").contains("shogun_tag"),"Market or levy mismatch");
    for(const auto& [hub,c]:w.at("market_centres").items()){
        require(market.at("names").contains(hub) && ps.at(c.at("province").get<string>()).at("owner")!="Neutral",
                "Missing or neutral hub "+hub);
    }
    string dest;
    for(const auto& candidate:market.at("candidates"))
        if(candidate.at("source")=="sugbo" && !candidate.value("blocked",false) &&
           std::isfinite(candidate.at("forecast_profit").get<double>())){dest=candidate.at("target");break;}
    check(!dest.empty(),"No trade partner");
    request(sim,{{"command","trade_policy"},{"market","sugbo"},{"manual",true},{"shares",{{dest,100}}}});
    auto manual=request(sim,{{"command","finance"},{"compact",true}});
    check(manual.at("market").at("policies").at("sugbo").at("shares").at(dest)==100,"Missing manual share");
    phase="run through arrival";
    advance(sim,days+1);
    auto landing=json::parse(sim.save_text());
    const auto& arrived=landing.at("state").at("military").at("armies").at(army);
    check(arrived.at("province")==target && arrived.at("status")=="stationed","Army failed to disembark");
    std::cout << "Ferry " << ps.at(home).at("name") << " to " << ps.at(target).at("name")
              << " in " << days << " days, 31 markets, manual Sugbo to " << dest << "\n";
    phase="first four monthly settlements";
    advance(sim,103);
    phase="frontier load";
    input["command"]="load";
    input["save_json"]=sim.save_text();
    const auto before=request(sim,{{"command","snapshot"}});
    wc::Simulation restored;
    const auto after=request(restored,input);
    require(before.at("day")==after.at("day") && after.at("player_tag")=="PSUG" &&
            before.at("countries").at("PSUG").at("treasury")==after.at("countries").at("PSUG").at("treasury"),
            "Campaign day, treasury or player changed after load");
    const auto report=request(restored,{{"command","finance"},{"compact",true}});
    check(report.at("market").at("policies").at("sugbo").at("manual"),"Manual route forgotten");
    request(restored,{{"command","trade_policy"},{"market","sugbo"},{"manual",false}});
    advance(restored,126);
    input.erase("save_json");
    std::cout << "Frontier restored on day 103 and advanced to day 126\n";
}

static void old_chart(json& input) {
    phase="original Ming chart";
    input["map"]=read("data/scenarios/japan_1400/campaign_ming.json");
    input["country"]="JMNG";
    input["command"]="start";
    wc::Simulation old;
    const auto before=request(old,input);
    input["command"]="load";
    input["save_json"]=old.save_text();
    wc::Simulation restored;
    const auto after=request(restored,input);
    check(before.at("mandate")==after.at("mandate") && after.at("mandate").at("vassals").size()==16,
          "Ming mandate changed during load");
    check(!after.at("countries").contains("PSUG"),"Frontier leaked into legacy chart");
    check(request(restored,{{"command","finance"},{"compact",true}}).at("market").at("names").size()==13,
          "Legacy market count changed");
    advance(restored,3);
    std::cout << "Original 6062-province Ming chart loaded with 13 markets and 16 vassals, day 3\n";
}

int main(int argc,char** argv) {
    try {
        std::cout << std::unitbuf;
        const auto start=Clock::now();
        const bool quick=argc>1 && string(argv[1])=="--quick";
        phase="read chart";
        auto input=rules();
        input["map"]=read("data/scenarios/japan_1400/campaign_frontier.json");
        input["trade_roads"]=read("data/content/trade_road_routes.json");
        input["japan_technologies_json"]=read("data/content/japan_technologies.json").dump();
        input["japan_events_json"]=read("data/events/japan_events_1400_1600.json").dump();
        input["frontier_events_json"]=read("data/events/frontier_events.json").dump();
        input["event_rules"]=read("data/events/events.json");
        const auto plans=read("data/scenarios/japan_1400/irrigation.json");
        for(const auto& [id,plan]:plans.at("sites").items())input["japan_irrigation"][id]=plan.at("capacity");
        std::set<string> roster;
        for(const auto& [id,c]:input.at("map").at("countries").items())if(wc::frontier::member(c))roster.insert(id);
        check(roster.size()==44,"Expected 44 new countries");
        std::vector<string> tags={"PSUG","XNYU","VDAI","TSIR"};
        if(!quick)for(const auto& t:roster)if(std::find(tags.begin(),tags.end(),t)==tags.end())tags.push_back(t);
        for(const auto& tag:tags){
            phase="start "+tag;
            input["country"]=tag;input["command"]="start";
            wc::Simulation sim;
            auto opening=request(sim,input);
            check(opening.at("player_tag")==tag && opening.at("military").at("men")>0 &&
                  !opening.contains("shogunate") && !opening.at("game_over").get<bool>(),"Invalid frontier opening");
            check(!sim.request({{"command","imperial_order"},{"action","influence"}}).at("ok").get<bool>(),
                  "Foreign audience granted");
            const auto companies=request(sim,{{"command","ronins"}});
            check(!companies.at("ronin_available").get<bool>() && companies.at("mercenary_available").get<bool>(),"Foreign realm sees mercenaries, not the Ronin tab");
            std::cout << "Started " << tag << " with " << opening.at("military").at("men") << " soldiers\n";
            if(tag=="PSUG")voyage(sim,input,roster);
        }
        old_chart(input);
        std::cout << "PASS " << checks << " checks, " << tags.size() << " frontier starts, "
                  << std::chrono::duration<double>(Clock::now()-start).count() << " seconds\n";
        return 0;
    }catch(const std::exception& e){
        std::cerr << "FAIL during " << phase << " after " << checks << " checks: " << e.what() << "\n";
        return 1;
    }
}
