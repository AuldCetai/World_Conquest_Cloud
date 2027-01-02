#pragma once

#include <atomic>
#include <chrono>
#include <random>
#include <set>
#include <stdexcept>
#include <string>
#include "sim_jobs.hpp"
#include "economy.hpp"
#include "military.hpp"
#include "society.hpp"
#include "nation.hpp"
#include "nation_ai.hpp"
#include "ai_capabilities.hpp"
#include "events.hpp"
#include "peace.hpp"
#include "intelligence.hpp"
#include "presentation.hpp"
#include "developer.hpp"
#include "country_systems.hpp"
#include "actors.hpp"
#include "hud_monthly.hpp"
#include "japan_infrastructure.hpp"
#include "battle_simulator.hpp"
#include "japan_research.hpp"
#include "japan_events.hpp"
#include "japan_maritime.hpp"
#include "japan_relations_view.inc.hpp"
#include "modifier_view.hpp"
#include "mobilization.hpp"
#include "frontier_settlement.hpp"
#include "frontier_storms.hpp"
#include "ming.hpp"
#include "expansion_governance.hpp"
#include "starting_institution_charts.hpp"
#include "siege_report.hpp"
#include "japan_timeline.hpp"
#include "bluewater.hpp"
#include "southern.hpp"
#include "army_supplies.hpp"
#include "army_supply_report.hpp"
#include "local_production.hpp"
#include "national_ideas.hpp"
#include "campaign_notifications.hpp"

namespace wc {
class Simulation {
public:
    // The engine needs JSON text. Serialize a single expanded province at
    // a time instead of cloning an entire campaign for every autosave.
    std::string save_text() const {
        if(state.empty())return fail("Start or load a campaign first.").dump();
        std::string text=R"({"format":"world-conquest-godot-1","ok":true,"state":{)";
        bool first=true;
        auto key=[&](const std::string& k){
            if(!first)text+=',';
            first=false;
            text+=json(k).dump();
            text+=':';
        };
        for(const auto& [name,value]:state.items()){
            key(name);
            if(name!="provinces"){text+=value.dump();continue;}
            text+='{'; first=true;
            for(const auto& [id,row]:value.items()){
                key(id);
                auto p=row;
                province_ram::unpack(p);
                text+=p.dump();
            }
            text+='}'; first=false;
        }
        text+="}}";
        return text;
    }

    json request(const json& in, const std::atomic_bool* cancel = nullptr) {
        const auto command = in.at("command").get<std::string>();
        // An open inspector queries the same campaign after every day. These
        // read-only requests cannot change borders or vision sources.
        if(command!="advance" && command!="inspect" && command!="map_layer" &&
           command!="snapshot" && command!="settlement_quote" && command!="estate_quests" && command!="siege_report" && command!="ping")sight_inputs_.clear();
        if(command!="inspect" && command!="snapshot" && command!="map_layer" && command!="ping")
            player_land_.reset();
        if (command == "ping") return {{"ok", true}, {"source_version", 235}, {"port_revision", 303}, {"native", true},
            {"sim_lanes",sim_jobs::lanes()},{"physical_cores",sim_jobs::cpu.physical},{"logical_cpus",sim_jobs::cpu.logical}};
        const jp_effects::Scope jp_scope(economy_rules,japanese_research);
        if(command=="clan_origins"){
            json entries=json::object();
            for(const auto& tag:in.at("tags")){
                const auto& id=tag.get_ref<const std::string&>();
                const auto origin=in.value("starter_ideas",json::object()).value(id,people::house::origin(id));
                entries[id]={{"origin",origin},{"benefit",people::house::origin_effect(origin)}};
            }
            return {{"ok",true},{"entries",entries}};
        }
        if (command == "battle_simulator_catalog") {
            json units=json::array();for(const auto& u:japan_units::all)units.push_back({{"id",u.id},{"name",u.name},{"group",u.group}});
            return {{"ok",true},{"units",units}};
        }
        if (command == "battle_simulate") {if(!state.empty()&&state.value("campaign_options",json::object()).value("ironman",false))return fail("Developer tools are disabled in Ironman mode.");return battle_simulator::run(in);}
        if (command == "start") return start(in);
        if (command == "load") return restore(in);
        if(command=="historical_timeline")return historical_timeline.view(state);
        if (state.empty()) return fail("Start or load a campaign first.");
        const auto player = state.at("player_tag").get<std::string>();
        const auto id = in.value("province", std::string{});
        if (command == "snapshot") return snapshot();
        if(command=="open_diplomatic_message")return record(campaign_notifications::open(state));
        if(command=="national_ideas")return national_ideas::view(state,player);
        if(command=="choose_national_idea")return record(national_ideas::choose(state,player,in.value("idea",std::string{})));
        if(command=="army_supplies")return {{"ok",true},{"country",state["countries"][player]},{"supply",army_supplies::report(state,economy_rules,player)}};
        if(command=="weapon_policy"){const int quality=in.value("quality",1);if(quality<0||quality>2)return fail("Unknown weapon quality.");state["countries"][player]["weapon_quality_target"]=quality;return good("Weapon production priority changed.");}
        if(command=="ruler_general"){
            auto& c=state["countries"][player];const auto who=systems::text(systems::obj(c,"household_people"),"ruler");auto& persons=state["people"]["records"];
            if(!persons.contains(who)||!persons[who].value("alive",true))return fail("A living ruler is required.");auto& p=persons[who];
            if(people::age(state,p)<16)return fail("Ruler must be at least sixteen.");
            const auto key="ruler-"+who;if(state["nation"]["leaders"].contains(key)&&!state["nation"]["leaders"][key].value("retired",false))return fail("Ruler is already a general.");
            if(systems::num(p,"legitimacy",100)<5)return fail("Requires 5 ruler legitimacy.");p["legitimacy"]=systems::num(p,"legitimacy",100)-5;
            const auto& skill=systems::obj(p,"skills");const int mil=int(systems::num(skill,"military"));
            state["nation"]["leaders"][key]={{"owner",player},{"name",p["name"]},{"person_id",who},{"skills",{{"fire",std::min(6,mil/2+int(systems::num(skill,"administrative"))/3)},{"shock",mil},{"maneuver",std::min(6,int(systems::num(skill,"diplomatic"))/2+mil/3)},{"siege",mil/3}}},{"hired_day",state["day"]},{"until_day",int(state["day"])+36500},{"retired",false}};
            p["leader_id"]=key;people::add(p["roles"],"general");people::general_details(state,key);military_detail::japan_command::init(state,key);return good("Ruler commissioned as a general; the same tracked person now risks death in battle.");
        }
        if (command == "settlement_quote") return frontier_settlement::view(state,economy_rules,player,id);
        if (command == "settlement_start") return record(frontier_settlement::launch(state,economy_rules,player,id,month_index()));
        if (command == "settlement_cancel") return record(frontier_settlement::cancel(state,player,id));
        if(state.value("campaign_options",json::object()).value("ironman",false) && (command.rfind("developer",0)==0||command=="battle_simulate"))return fail("Developer tools are disabled in Ironman mode.");
        if (command == "developer_option") {
            const auto option=in.value("option",std::string{});
            if(option!="reveal_map"&&option!="accept_player_peace"&&option!="reveal_information"&&option!="show_person_chances")return fail("Unknown developer option.");
            if(!in.contains("enabled")||!in.at("enabled").is_boolean())return fail("Developer option requires a boolean.");
            state["developer"][option]=in.at("enabled");
            return good("Developer testing option updated.");
        }
        if (command == "developer_neighbour_wars") return record(developer_neighbour_wars(state));
        if (command == "save") {
            json result={{"ok",true},{"format","world-conquest-godot-1"}};
            auto& saved=result["state"];
            saved=state;
            for(auto& p:saved.at("provinces"))province_ram::unpack(p);
            return result;
        }
        if (command == "advance") {
            const int count = std::clamp(in.value("days", 1), 1, 120);
            for (int i = 0; i < count && state["events"]["pending"].empty() && !state.value("game_over", false); ++i) {
                if (cancel && cancel->load(std::memory_order_relaxed)) break;
                advance_day();
            }
            if (cancel && cancel->load(std::memory_order_relaxed)) return {{"ok", true}, {"cancelled", true}};
            auto result = snapshot(in.value("compact_snapshot", false));
            if (const auto mode = in.value("map_overlay", std::string{}); !mode.empty()) {
                auto layer = map_layer(mode, &result);
                auto& overlay = result["map_overlay"];
                overlay["mode"] = mode;
                overlay["colors"] = std::move(layer.at("colors"));
            }
            return result;
        }
        if (command == "event" && !state["events"]["pending"].empty() && state["events"]["pending"][0].value("type",std::string{})=="ai_diplomacy") {
            auto outcome=ai_diplomatic_answer(state,in.value("option",0));
            if(outcome.value("ok",false)){record(outcome);intelligence_update(state);return snapshot(in.value("compact_snapshot", false));}return outcome;
        }
        if(command=="event" && !state.at("events").at("pending").empty() &&
            state.at("events").at("pending").front().value("type","")=="dutch_offer"){
            const auto response=dutch::answer(state,in.value("option",-1));
            if(!response.value("ok",false))return response;
            record(response,true);
            return snapshot(in.value("compact_snapshot", false));
        }
        if (command=="event" && !state.at("events").at("pending").empty() &&
            state.at("events").at("pending").front().value("type","")=="jp_choice") {
            auto result=japanese_events.answer(state,in.value("option",-1),month_index());
            if(!result.value("ok",false))return result;
            systems::refresh_if_needed(state);
            record(result,true);
            return snapshot(in.value("compact_snapshot", false));
        }
        if (command == "event") {
            auto result = campaign_events::acknowledge(state, in.value("option", -1), prices);
            systems::refresh_if_needed(state);
            return result.at("ok") ? snapshot(in.value("compact_snapshot", false)) : result;
        }
        if (command == "inspect") return inspect(id,in.value("building_previews",false));
        if (command == "map_layer") return map_layer(in.value("mode", std::string{}));
        if (command == "finance") {
            auto* accounts=in.value("compact",false)?live_accounts():nullptr;
            auto market = economy_snapshot(state, economy_rules, true,accounts);
            auto finance = economy_totals(state, economy_rules, player, economy_detail::object(market.at("owners"), player),-1.,nullptr,true);
            finance["revolt_tax_cap"]=economy_detail::num(state["countries"][player],"revolt_tax_cap_until")>economy_detail::num(state,"day")?economy_detail::num(state["countries"][player],"revolt_tax_cap",50.):100.;
            if (in.value("compact", false)) {
                if(accounts){
                    auto counties=accounts->view(player);
                    if(!counties.empty())finance["counties"]=std::move(counties);
                }
                using economy_detail::object;
                auto names = json::object();
                auto policies = json::object();
                const auto& definitions = object(state, "market_centres");
                const auto& provinces = object(state, "provinces");
                const auto& preferences = economy_detail::prefs(state);
                for (const auto& [hub, region] : object(market.at("model"), "regions").items()) {
                    names[hub] = region.value("name", hub);
                    if (!definitions.contains(hub)) continue;
                    const auto centre = region.at("centre").get<std::string>();
                    if (economy_detail::owner(object(provinces, centre)) != player) continue;
                    const auto& saved = object(preferences, hub);
                    const bool current = saved.value("owner", std::string{}) == player;
                    policies[hub] = {{"manual", current && economy_detail::flag(saved, "manual")},
                                     {"shares", current ? object(saved, "shares") : json::object()}};
                }
                auto model = json::object();
                if (market.at("model").is_object()) model["routes"] = std::move(market["model"]["routes"]);
                market["model"] = std::move(model);
                market["names"] = std::move(names);
                market["policies"] = std::move(policies);
                market["forecast"].erase("regions");
                market["forecast"].erase("income");
                market.erase("owners");
            }
            return {{"ok", true}, {"finance", std::move(finance)}, {"market", std::move(market)}};
        }
        if (command == "estate_quests")return estate_quests::view(state,nation_rules,event_rules,player);
        if (command == "estate_action"){
            if(in.at("action")=="diet")return record(estate_quests::accept(state,nation_rules,player,in.value("quest",std::string{})));
            return record(systems::estate_action(state,player,in.value("estate",std::string{}),in.at("action")));
        }
        if (command == "religious_policy")return record(systems::religious_policy(state,player,in.at("policy")));
        if(command=="take_loan")return record(state_finance::borrow(state,player));
        if(command=="repay_loan")return record(state_finance::repay(state,player,in.value("loan",std::string{})));
        if(command=="bankruptcy")return record(state_finance::bankrupt(state,player));
        if(command=="actors")return actors::view(state,player,in.value("target",id));
        if(command=="advisor")return record(actors::advisor(state,player,in.value("action",std::string{}),in.value("person",std::string{}),in.value("specialty",std::string{})));
        if(command=="agent_task")return record(in.value("action",std::string("start"))=="cancel"?actors::cancel(state,player,in.value("task",std::string{})):actors::start(state,player,in.value("type",std::string{}),in.value("target",id)));
        if(command=="decision"){auto change=actors::decision(state,content_rules,player,in.value("decision",std::string{}));if(change.value("ok",false))jp_service::court_review(state);return record(change);}
        if(command=="clan")return people::house::view(state,player);
        if(command=="clan_order")return record(people::house::order(state,player,in),true);
        if(command=="maritime")return jp_maritime::view(state,player,economy_rules,construction_rules);
        if(command=="maritime_order")return record(jp_maritime::order(state,player,economy_rules,in));
        if(command=="hire_person" && state.at("id")=="japan_1400" && in.value("role",std::string{})=="admiral")return record(jp_maritime::hire(state,player,economy_rules));
        if(command=="character")return modifier_view::person(state,in.value("person",std::string{}));
        if(command=="modifiers")return {{"ok",true},{"modifiers",modifier_view::rows(state,in.value("scope",std::string("country")),in.value("id",player))}};
        if(command=="fishing_expedition")return record(expansion::fish(state,player,id));
        if(command=="imperial_call")return record(expansion::imperial_call(state,player,in.value("type","")));
        if(command=="ming_commission")return record(expansion::commission(state,player,in.value("country",""),in.value("order","")));
        if(command=="mandate_status"){auto v=expansion::mandate_view(state,player);if(!v.empty()){
            const military_detail::MilitaryPlanningIndex command_index(state);
            v["reserves"]=expansion::imperial_reserves(state,player);
            v["provincial_book"]=expansion::provincial_book(state,player);const auto projection=expansion::mandate_projection(state);for(const auto key:{"monthly_gain","breakdown","unheld_wall_keys"})v[key]=projection[key];}return {{"ok",true},{"mandate",v}};}
        if(command=="mandate_reform")return record(expansion::reform(state,player,in.value("tier",0)),true);
        if(command=="imperial_court")return jp_service::court_view(state,player);
        if(command=="imperial_order")return record(jp_service::court_order(state,player,in.value("action",std::string{})),true);
        if(command=="peasant_levy")return record(mobilization::raise(state,player,in.at("province"),in.value("impress",false),economy_rules));
        if(command=="levy_options"){const auto province=in.value("province",std::string{});auto quote=mobilization::impress_plan(state,player,province);return {{"ok",true},{"levy",mobilization::block(state,player,province,false)},{"impress",quote["reason"]},{"details",quote}};}
        if(command=="army_contracts")return jp_service::army_contracts(state,player,in.value("army",std::string{}));
        if(command=="ronin_targets")return jp_service::restoration_targets(state,player,in.value("army",std::string{}),in.value("company",std::string{}));
        if(command=="ronins")return jp_service::view(state,player);
        if(command=="hire_ronin")return record(jp_service::hire(state,player,in.value("company",std::string{}),in.value("contract",std::string{})),true);
        if(command=="persons")return people::court_view(state,in.value("country",player));
        if(command=="dynasty")return people::dynasty_view(state,in.value("dynasty",economy_detail::str(state["countries"][player],"dynasty","")));
        if(command=="royal_marriage")return record(people::royal_marriage(state,player,in.value("country",std::string{})),people::house::japan(state));
        if(command=="reform"){auto change=country_reform(state,player,in.value("tier",0),in.value("reform",std::string{}));if(change.value("ok",false))jp_service::court_review(state);return record(change);}
        if(command=="reform_options"){json options=json::object();const auto type=systems::text(state["countries"][player],"government_type");for(const auto& tier:systems::obj(systems::obj(country_rules,"government_reforms"),type).items())for(const auto& item:tier.value().items())options[item.key()]={{"tier",std::stoi(tier.key())},{"reason",country_reform_block(state,player,std::stoi(tier.key()),item.key())}};return {{"ok",true},{"options",options}};}
        if(command=="marriage_options")return {{"ok",true},{"reason",people::royal_marriage_block(state,player,in.value("country",std::string{}))}};
        if(command=="hire_person")return record(people::hire(state,player,in.value("role",std::string{})));
        if (command == "country"){
            return {{"ok",true},{"country",state["countries"][player]},{"rules",country_rules}};
        }
        if (command == "enact_law")return record(country_enact_law(state,player,in.at("category"),in.at("law")));
        if (command == "road_quote"){
            if(!intelligence_explored(state,id,player))return fail("Explore this road first.");
            return japan_roads::quote(state,player,id);
        }
        if (command == "upgrade_road")return record(japan_roads::purchase(state,player,id,in.value("level",0)),true);
        if (command == "battle_report")return battle_report(state,player,id);
        if(command=="siege_report")return siege_report(state,player,id);
        if(command=="map_purchase_options")return map_trade::options(state,player,in.value("country",std::string{}));
        if(command=="purchase_maps")return record(map_trade::purchase(state,player,in.value("country",std::string{}),in.value("region",std::string{})));
        if (command == "society") return {{"ok", true}, {"cultures", society_shares(state, player, "cultures")},
                                           {"religions", society_shares(state, player, "religions")},
                                           {"nation", nation_summary(state, nation_rules, player)}};
        if (command == "focus") {
            auto& p = state.at("provinces").at(id);
            const auto focus = in.at("focus").get<std::string>();
            if (p.at("owner") != player || !p.at("development").contains(focus)) return fail("Choose an owned location and a development focus.");
            p["development_focus"] = focus;
            return good("Development focus changed.");
        }
        if(command=="revolt_concede"){auto change=revolt::concede(state,nation_rules,player,id,int(state["day"]));if(change.value("ok",false))accounts_={};return record(change,true);}
        if (command == "budget") {
            auto& budget = state["countries"][player]["budget"];
            const auto name = in.at("kind").get<std::string>();
            if (!budget.contains(name)) return fail("Unknown budget category.");
            const int cap=name=="taxation"&&economy_detail::num(state["countries"][player],"revolt_tax_cap_until")>economy_detail::num(state,"day")?int(economy_detail::num(state["countries"][player],"revolt_tax_cap",50.)):100;
            budget[name] = std::clamp(in.at("value").get<int>(), 0, cap);
            return good("Budget changed.");
        }
        if (command == "build") return record(construction_start(state, economy_rules, id,
            in.at("building"), player, state.at("day"), construction_rules, in.value("convert_farm",false)));
        if (command == "remove_building") return record(construction_remove_level(state, id, in.at("building"), player),true);
        if (command == "trade_policy") return record(economy_set_trade_preferences(state, in.at("market"), player,
            in.value("manual", true), in.value("shares", json::object()), economy_rules));
        if (command == "recruit") return record(military_queue_recruit(state, player, id, in.at("unit"), in.value("quantity", 1)));
        if (command == "recruit_for_army") return record(military_queue_army_recruits(state, player, in.at("army"), in.at("quantities")));
        if (command == "cancel_recruit") return record(military_cancel_recruitment(state, player));
        if (command == "move") return record(military_order_move(state, player, in.at("army"), id));
        if (command == "army_group") {
            const auto action=in.value("action",std::string{});
            if(action!="move"&&action!="stop")return fail("Unknown group order.");
            if(!in.contains("armies")||!in.at("armies").is_array()||in.at("armies").empty())return fail("Select armies first.");
            std::set<std::string> ids;
            const auto& armies=economy_detail::object(economy_detail::object(state,"military"),"armies");
            for(const auto& value:in.at("armies")) {
                if(!value.is_string())return fail("Invalid selected army.");
                auto key=value.get<std::string>();
                if(!ids.insert(key).second||!armies.contains(key)||armies.at(key).value("owner",std::string{})!=player)
                    return fail("Select unique armies belonging to the player.");
            }
            // Validate and apply on a staged world: a locked or inaccessible
            // member cannot leave half the selected group with changed orders.
            auto staged=state;
            for(const auto& key:ids) {
                auto result=action=="move"?military_order_move(staged,player,key,id):stop_move(staged,player,key);
                if(!result.value("ok",false))return result;
            }
            state=std::move(staged);
            return record(good("Group order applied to "+std::to_string(ids.size())+" armies."));
        }
        if (command == "stop_move") return record(stop_move(state,player, in.at("army")));
        if (command == "replenish") return record(military_replenish(state, player, in.at("army")));
        if (command == "retreat") return record(military_retreat(state, player, in.at("army")));
        if (command == "formation") return record(military_set_formation(state, player, in.at("army"), in.at("formation")));
        if (command == "merge_armies") return record(jp_service::merge(state, player, in.at("armies").get<std::vector<std::string>>()));
        if (command == "split_army") return record(jp_service::split(state, player, in.at("army"), in.at("composition")));
        if (command == "war_options") return {{"ok", true}, {"options", military_war_options(state, player, in.at("country"))}};
        if (command == "war_preview") return military_war_preview(state,player,in.at("country"),in.value("casus_belli",std::string{}),in.value("goal",json()),in.value("allies",json::array()));
        if (command == "diplomacy") {
            const auto target = in.at("country").get<std::string>();
            const ProvinceOwners realms(state.at("provinces"));
            const ContactScope contacts(state,realms.entries());
            auto view = diplomacy_view(state,player,target);
            if(view.value("ok",false))view["liberty_desire"]=nation_liberty_desire(state,target);
            if (in.value("with_actions",false) && view.contains("clans") && player != target)
                jp_relations_view::actions(view,state,nation_rules,player,target,id);
            return view;
        }
        if (command == "war_report") return war_report(state,player,in.at("declaration"));
        if (command == "declare_war") return record(military_declare_war(state, player, in.at("country"),
            in.value("casus_belli", std::string("no_cb")), in.value("goal", json()), in.value("allies", json::array())));
        if (command == "white_peace") {
            const auto target = in.at("country").get<std::string>();
            return record(peace_commit(state, peace_empty_offer(player, target), month_index(), peace_unconditional(state, player, target),
                economy_detail::flag(economy_detail::object(state,"developer"),"accept_player_peace")));
        }
        if (command == "peace_offer") {
            const auto target = in.at("country").get<std::string>();
            if(!peace_detail::known(state,target)||target==player||!military_detail::war(state,player,target))return fail("Choose a country currently at war with you.");
            return {{"ok", true}, {"offer", peace_empty_offer(player, target)},
                {"unconditional", peace_unconditional(state, player, target)},
                {"limits", peace_financial_limits(state, economy_rules, player, target, nation_rules)},
                {"subjects",{{player,peace_subject_candidates(state,player)},{target,peace_subject_candidates(state,target)}}},
                {"player_cores", peace_core_candidates(state, player)}, {"opponent_cores", peace_core_candidates(state, target)}};
        }
        if (command == "peace_preview" || command == "peace_commit") {
            const auto& offer = in.at("offer");
            if (offer.at("parties").at(0) != player) return fail("Peace terms must include the player as proposer.");
            const bool unconditional = peace_unconditional(state, player, offer.at("parties").at(1));
            const bool force_accept=economy_detail::flag(economy_detail::object(state,"developer"),"accept_player_peace");
            for (const auto& terms : offer.at("concessions").items()) {
                if (terms.value().value("reparations", 0.) > 0.) {
                    const auto limits = peace_financial_limits(state, economy_rules, player, offer.at("parties").at(1), nation_rules);
                    if (terms.value().value("reparations", 0.) > limits.at(terms.key()).at("max_reparations").get<double>())
                        return fail("Monthly payment exceeds the payer's available monthly income.");
                }
            }
            if (command == "peace_preview") return peace_preview(state, offer, unconditional,force_accept);
            auto result = peace_commit(state, offer, month_index(), unconditional,force_accept);
            if(result.value("ok",false))mobilization::daily(state);
            if (result.value("ok", false)) {
                check_victory();
                intelligence_update(state);
            }
            return record(result);
        }
        if (command == "treaty") { auto outcome=military_treaty(state, player, in.at("country"), in.at("action")); if(outcome.value("ok",false))intelligence_update(state); return record(outcome); }
        if (command == "project") return record(nation_start_project(state, nation_rules, player, id, in.at("kind"), state.at("day"),in.value("advisor",std::string("auto"))));
        if (command == "culture_status") return record(nation_change_acceptance(state, nation_rules, player, in.at("culture"), in.at("direction"), state.at("day")));
        if (command == "foreign_estate") return record(nation_accept_foreign_estate(state, nation_rules, player, in.at("culture"), in.at("kind")));
        if (command == "privilege") return record(nation_toggle_privilege(state, nation_rules, player, in.at("estate"), in.at("privilege")));
        if (command == "subject") return record(nation_offer_subject(state, nation_rules, player, in.at("country"), in.at("kind"), state.at("day")));
        if (command == "hire_general") return record(nation_hire_general(state, nation_rules, player, state.at("day")));
        if (command == "assign_general") return record(jp_service::assign(state, nation_rules, player, in.at("army"), in.at("leader")));
        if (command == "state_religion")return record(country_set_religion(state,player,in.at("religion")));

        if (command == "japan_research") return japanese_research.info(state,content_rules,in.value("tag",player));
        if (command == "research") {
            if(japanese_research.enabled())return record(japanese_research.select(state,player,
                in.at("technology"),in.value("sponsor",std::string{"court"})));
            return record(research(player, in.at("technology")));
        }
        if (command == "government"){auto change=actors::decision(state,content_rules,player,"government_"+in.at("government").get<std::string>());if(change.value("ok",false))jp_service::court_review(state);return record(change);}
        return fail("Unknown campaign command.");
    }

private:
    json state = json::object();
    CountyAccounts accounts_;
    intelligence_detail::SightInputs sight_inputs_;
    // Reuse the end-of-day finance pass for the next player views only.
    // Contains IDs, never pointers into a replaceable save.
    std::optional<ProvinceIds> player_land_;
    CountyAccounts* live_accounts() {
        return state.at("id")=="japan_1400"?&accounts_:nullptr;
    }
    japan_tech::Catalog japanese_research;
    jp_events::Catalog japanese_events;
    japan_timeline::Catalog historical_timeline;
    json weapons_rules_,idea_rules_,goods_rules_;
    json economy_rules, construction_rules, content_rules, nation_rules, war_rules, event_rules, prices, systems_rules, battle_rules, country_rules;
    static json good(const std::string& message) { return {{"ok", true}, {"message", message}}; }
    static json fail(const std::string& message) { return {{"ok", false}, {"message", message}}; }

    void log(const std::string& text) {
        auto& history = state["log"];
        history.push_back(text);
        while (history.size() > 150) history.erase(history.begin());
    }

    json record(json change,bool trade_dirty=false) {
        if(change.value("ok",false)){
            if(!economy_detail::object(economy_detail::object(state,"nation"),"rebellions").empty()){auto outcomes=revolt::resolve(state,nation_rules,int(state["day"]),economy_rules);if(!outcomes.empty()){accounts_={};player_land_.reset();sight_inputs_.clear();}}
            estate_quests::advance(state);
        }
        if(change.value("ok",false)&&state.contains("governance_finance")){state_finance::refresh_if_needed(state);if(state.contains("people")){people::ensure_active(state);actors::refresh(state);economy_refresh_trade_route_usage(state,economy_rules,trade_dirty,live_accounts());}}
        if (change.contains("message")) {
            const auto& history=state.at("log");
            if(!people::house::japan(state)||history.empty()||history.back()!=change["message"])log(change["message"]);
        }
        else if (change.contains("reason")) log(change["reason"]);
        return change;
    }

    static json exact_input(const json& in, const std::string& field) {
        const auto text_key = field + "_json";
        return in.contains(text_key) ? json::parse(in.at(text_key).get_ref<const std::string&>()) : in.at(field);
    }

    void assign_rules(const json& in,bool japan) {
        systems_rules = exact_input(in,"world_systems_rules");
        battle_rules=exact_input(in,"battle_rules");country_rules=exact_input(in,"country_rules");
        accounts_={}; // New campaign or restore, including a change of catalogue.
        economy_rules = exact_input(in, "economy_rules");
        economy_rules["_trade_roads"]=in.contains("trade_roads_json")&&!in.at("trade_roads_json").get<std::string>().empty()?json::parse(in.at("trade_roads_json").get<std::string>()):in.value("trade_roads",json::object());
        construction_rules = exact_input(in, "construction_rules");
        content_rules = exact_input(in, "content_rules");
        if(japan && in.contains("japan_technologies_json")){
            auto graph=exact_input(in,"japan_technologies");
            content_rules["japan_technologies"]=std::move(graph.at("entries"));
            content_rules["japan_land_borders"]=std::move(graph.at("land_borders"));
        }
        economy_rules["_technology_names"]=json::object();
        for(const auto& entry:content_rules.value("japan_technologies",json::array()))
            economy_rules["_technology_names"][entry.at("id").get<std::string>()]=entry.value("name_en",std::string{});
        if(in.contains("fishery_sites"))for(const auto& id:in.at("fishery_sites"))economy_rules["_fishery_sites"][id.get<std::string>()]=true;
        japanese_research.configure(content_rules,japan);
        if(japan && economy_rules.contains("japan_academy"))
            economy_rules["buildings"]["Academy"]=economy_rules.at("japan_academy");
        nation_rules = exact_input(in, "nation_rules");
        weapons_rules_=in.value("army_supplies",json::object());idea_rules_=in.value("national_ideas",json::object());
        event_rules = exact_input(in, "event_rules");
        const auto history_book=in.contains("japan_history_json")?exact_input(in,"japan_history"):in.value("japan_history",json::object());
        historical_timeline.configure(history_book);
        event_rules["historical_regions"]=history_book.value("events",json::array()).empty()?json::array():history_book.value("capital_regions",json::array());
        japanese_events.configure(japan && in.contains("japan_events_json") ? exact_input(in,"japan_events") : json(),
                                  japan && in.contains("frontier_events_json") ? exact_input(in,"frontier_events") : json());
        if(japanese_events.enabled())event_rules["japan_catalog_active"]=true;
        goods_rules_=exact_input(in,"goods_rules");prices=goods_rules_.at("prices");
        if(japan && economy_rules.contains("japan_harbor")){
            auto spec=economy_rules.at("japan_harbor");
            double output=0.;
            for(const auto& item:spec.at("goods").items())output+=item.value().get<double>()*prices.at(item.key()).get<double>();
            spec["output"]=economy_money(output);
            economy_rules["buildings"]["Harbor"]=std::move(spec);
            for(const auto& id:economy_rules.at("japan_coast"))economy_rules["_harbor_sites"][id.get<std::string>()]=true;
        }
        if(japan){economy_japan_buildings(economy_rules);const auto coasts=in.value("coastal_ports",json::array());if(!coasts.empty()){economy_rules["_harbor_sites"]=json::object();economy_rules["_physical_coasts"]=true;for(const auto& id:coasts)economy_rules["_harbor_sites"][id.get<std::string>()]=true;}}
        if (in.contains("war_rules_json") && in.at("war_rules_json") != "") war_rules = exact_input(in, "war_rules");
    }

    void set_date() {
        using namespace std::chrono;
        const auto start = sys_days{year{state.at("start_year").get<int>()}/January/1};
        const year_month_day date{start + days{state.at("day").get<int>() - 1}};
        state["date"] = {{"year", int(date.year())}, {"month", unsigned(date.month())}, {"day", unsigned(date.day())}};
        state["month_of_year"] = unsigned(date.month());
    }

    int month_index() const {
        const auto& date = state.at("date");
        return (date.at("year").get<int>() - state.at("start_year").get<int>()) * 12 + date.at("month").get<int>();
    }

    // Site limits come from the installed river plans. Never accept a saved
    // province's own capacity as authority, even when upgrading older saves.
    static void bind_irrigation(json& world, const json& in) {
        if(world.at("id")!="japan_1400")return;
        const auto& sites=economy_detail::object(in,"japan_irrigation");
        for(auto& [key,province]:world.at("provinces").items()){
            province.erase("jp_irrigation_limit");
            const auto slot=sites.find(key);
            if(slot==sites.end() || !province.value("habitable",false) || province.value("water",false))continue;
            if(!slot->is_number_integer() || *slot<1 || *slot>64)
                throw std::invalid_argument("Invalid irrigation capacity at "+key);
            province["jp_irrigation_limit"]=*slot;
        }
    }

    void bind_region_ports(const json& chart) {
        if(chart.at("id")!="japan_1400" || !chart.contains("region_modules")) return;
        // Use the installed chart on both start and load. A save cannot
        // supply routes or extend the set of eligible coastal provinces.
        auto& trade=economy_rules["_trade_roads"];
        if(chart.contains("regional_trade_roads") && trade.contains("maps") && trade.at("maps").contains("japan_1400")) {
            auto& base=trade["maps"]["japan_1400"];
            const auto& regional=chart.at("regional_trade_roads");
            base["market_centres"].update(regional.at("market_centres"));
            base["routes"].update(regional.at("routes"));
        }
        if(economy_rules.value("_physical_coasts",false))return;
        const auto& provinces=chart.at("provinces");
        for(const auto& [id,p]:provinces.items()) {
            if(expansion::coastal(chart,p))economy_rules["_harbor_sites"][id]=true;
            if(!p.contains("region_pack")) continue;
            const auto zone=economy_detail::str(p,"sea_id","");
            if(zone.empty() || !p.value("habitable",false) || !provinces.contains(zone) ||
               !provinces.at(zone).value("water",false)) continue;
            const auto& adjacent=p.at("neighbors");
            if(std::find(adjacent.begin(),adjacent.end(),zone)!=adjacent.end())
                economy_rules["_harbor_sites"][id]=true;
        }
    }

    json start(const json& in) {
        json incoming = exact_input(in, "map");
        const auto player = in.at("country").get<std::string>();
        const auto& countries = incoming.at("countries");
        if (military_detail::neutral(player) || !countries.contains(player) ||
            !countries.at(player).value("playable", true) || !campaign_events::owns_land(incoming, player))
            return fail("Choose a playable country.");
        assign_rules(in,incoming.at("id")=="japan_1400");
        bind_region_ports(incoming);
        bind_irrigation(incoming,in);
        incoming.erase("render_edges");
        incoming["player_tag"] = player;
        incoming["player_country"] = player;
        incoming["map_id"] = incoming.at("id");
        incoming["map_path"] = in.value("map_path", std::string{});
        incoming["day"] = 1;
        const auto difficulty=in.value("difficulty",std::string{"Normal"});
        if(difficulty!="Easy"&&difficulty!="Normal"&&difficulty!="Hard")return fail("Unknown difficulty.");
        incoming["difficulty"]=difficulty;
        incoming["campaign_options"]=campaign_options::normalize(in.value("campaign_options",json::object()));
        incoming.erase("developer");
        if(in.value("campaign_options",json::object()).value("ironman",false))incoming["ironman_id"]="ironman-"+std::to_string(std::chrono::system_clock::now().time_since_epoch().count());
        incoming["economy_mode"] = "trade_type_1";
        incoming["log"] = json::array();
        int country_index = 0;
        incoming["countries"][player]["index"] = country_index++;
        for (const auto& tag : incoming.value("country_order", json::array())) {
            if (tag != player && incoming["countries"].contains(tag.get<std::string>()))
                incoming["countries"][tag.get<std::string>()]["index"] = country_index++;
        }
        for (auto& country : incoming["countries"]) if (!country.contains("index")) country["index"] = country_index++;
        const auto campaign_seed = in.value("seed", 235u);
        incoming["person_seed"]=campaign_seed;
        if (incoming.at("id") == "japan_1400") incoming["settlement_layout_seed"] = campaign_seed;
        std::mt19937 random(campaign_seed);
        std::uniform_int_distribution<int> kind_index(0, 2);
        std::uniform_int_distribution<int> location_income(4, 7);
        for (auto& p : incoming["provinces"]) {
            // Ming and frontier districts have authored development.
            if (p.at("habitable") && !frontier::external(p))
                p["development"][development_types[kind_index(random)]] = 1;
            p["base_income"] = bluewater::member(p) ? 0 : location_income(random) + ((p.at("continent") == "Europe" || p.at("continent") == "Asia") && p.at("resource") == "spices" ? 1 : 0);
            p["development_focus"] = "Agriculture";
            p["development_progress"] = json::object();
            p["unrest"] = 0.;
        }
        for (auto& country : incoming["countries"]) {
            country["budget"] = {{"taxation", 50}, {"army_maintenance", 75}, {"diplomatic", 25}, {"cultural", 25}, {"development", 50}};
            country["governance"] = "tribal_council";
            for(const auto& government:content_rules.at("governments"))if(government.at("id")=="tribal_council")country["government"]=government;
            country["technologies"] = json::array();
        }
        seed_economy(incoming, economy_rules, true);
        validate_social_status(incoming);
        initialize_social_status(incoming);
        initialize_society_identities(incoming);
        military_reconcile_capitals(incoming);
        // Only a new start receives an opening levy and training sites.
        // Retain a free regiment slot even for the larger standing armies.
        std::map<std::string,int> opening_regiments;
        if(incoming.value("id",std::string{})=="japan_1400" && economy_rules.at("buildings").contains("Barracks")) {
            std::map<std::string,int> holdings;
            for(const auto& p:incoming.at("provinces"))if(military_detail::national_land(p))++holdings[province_owner(p)];
            const auto shogun=jp_shogunate::holder(incoming);
            // The Nanjing guard is backed by training sites in the five
            // largest other directly administered towns. Their upkeep and
            // loss on occupation use the regular provincial building ledger.
            if(ming::realm(incoming,ming::throne) && holdings[ming::throne]>=50){
                std::vector<std::pair<int,std::string>> towns;
                const auto seat=military_detail::capital(incoming,ming::throne);
                for(const auto& [id,p]:incoming.at("provinces").items())
                    if(id!=seat && province_owner(p)==ming::throne && military_detail::national_land(p)
                        && military_detail::number(p,"urban")>0)
                        towns.emplace_back(-military_detail::number(p,"urban"),id);
                std::sort(towns.begin(),towns.end());
                for(size_t i=0;i<std::min<size_t>(towns.size(),5);++i){
                    auto& town=incoming["provinces"][towns[i].second];
                    if(military_detail::level(town,"Barracks")>0)continue;
                    town["buildings"]["Barracks"]=1;
                    town["building_order"].push_back("Barracks");
                }
            }
            for(const auto& [tag,c]:incoming.at("countries").items()) {
                if(military_detail::neutral(tag))continue;
                const auto site=military_detail::capital(incoming,tag);
                if(site.empty())continue;
                auto& p=incoming["provinces"][site];
                const bool district=ming::member(c) && holdings[tag]>=50;
                const int size=district?commissions::companies(tag):jp_shogunate::opening_regiments(holdings[tag],tag==shogun);
                opening_regiments[tag]=size;
                const int current=military_detail::level(p,"Barracks");
                const int needed=district ? 3 : tag==shogun ? 1 : std::max(1,size-2);
                if(current>=needed)continue;
                p["buildings"]["Barracks"]=needed;
                if(!current)p["building_order"].push_back("Barracks");
            }
        }
        // Respect altered starts in the editor even if they have fewer posts.
        if(ming::realm(incoming,ming::throne)){
            const military_detail::CapitalScope districts(incoming);
            for(auto& [tag,n]:opening_regiments)if(ming::realm(incoming,tag))
                n=std::min(n,std::max(1,military_detail::force_capacity(incoming,tag)/200-1));
        }
        military_initialize(incoming,&opening_regiments);
        if (!war_rules.empty()) military_configure_war(incoming, war_rules);
        nation_initialize(incoming, nation_rules);revolt::upgrade(incoming,nation_rules);
        // Chinese regional commands begin as tributaries of the Ming Emperor.
        // Opening setup only; existing diplomatic contracts survive save/load.
        if (incoming.at("id") == "japan_1400" && ming::realm(incoming,ming::throne)) {
            for (const auto& [tag,country] : incoming.at("countries").items()) {
                if (!ming::member(country) || tag == ming::throne) continue;
                auto result = nation_establish_subject_ready(incoming,ming::throne,tag,"tributary",1);
                if (!result.value("ok",false)) return fail("Invalid Ming subject: " + tag);
            }
        }
        nation_normalize_unrest(incoming);
        systems::initialize(incoming,systems_rules);incoming["battle_rules"]=battle_rules;incoming["military"]["combat_model_version"]=2;incoming["military"]["daily_battle_model"]=1;country_initialize(incoming,country_rules);state_finance::initialize(incoming,true);state_finance::refresh_if_needed(incoming);people::initialize(incoming);actors::initialize(incoming);jp_service::initialize(incoming,true);
        // Frontier courts bring a single commissioned officer with their
        // founding levy. Use ordinary service and retirement rules. No levy,
        // officer or appointment is recreated when loading a saved campaign.
        if (incoming.at("id") == "japan_1400") {
            std::set<std::string> commissioned;
            for (const auto& [army_id,army] : incoming.at("military").at("armies").items()) {
                const auto tag=military_detail::str(army,"owner");
                if (military_detail::neutral(tag) || !frontier::realm(incoming,tag) ||
                    !commissioned.insert(tag).second || !military_detail::str(army,"general_id").empty()) continue;
                const auto officer=nation_hire_general_ready(incoming,nation_rules,tag,1,json(),true);
                if (!officer.value("ok",false) || !nation_assign_general_ready(incoming,tag,army_id,
                        officer.at("general").get<std::string>()).value("ok",false))
                    return fail("Cannot appoint the opening commander of "+tag+".");
            }
        }
        expansion::seed(incoming,economy_rules);
        peace_initialize(incoming);
        state = std::move(incoming);
        army_supplies::initialize(state,weapons_rules_,true);frontier_goods::initialize(state,goods_rules_);army_supplies::monthly(state,economy_rules);
        national_ideas::initialize(state,idea_rules_);national_ideas::daily(state);
        set_date();
        systems::weather_month(state,month_index(),1,true);
        systems::refresh_religion(state);
        campaign_events::initialize(state, event_rules, in.value("seed", 235u));
        japan_timeline::initialize(state,true);
        historical_timeline.advance(state);
        hud_monthly::initialize(state, "campaign");
        japanese_research.initialize(state);
        monthly_maintenance();
        starting_institution_charts(state);
        military_ai_step(state, player, true);
        campaign_events::advance(state, event_rules, prices);
        campaign_notifications::collect(state);
        systems::refresh_if_needed(state);
        state_finance::daily_and_refresh(state);
        // Regional holdings can be far from court. Province authority is
        // only known after the first finance pass, well after the levy seed.
        // Cap that seed before play, without granting recruits or touching saves.
        if (state.at("id") == "japan_1400") {
            const ProvinceOwners owners(state.at("provinces"));
            for (auto& [tag,crown] : state["countries"].items()) {
                if(tag=="Neutral")continue;
                const auto [capacity, recovery] = military_detail::limits(state, tag, &owners.owned(tag));
                crown["manpower_capacity"] = capacity;
                crown["manpower_daily"] = recovery;
                crown["manpower"] = capacity;
            }
        }
        intelligence_update(state);
        remember_active_countries(state);
        economy_refresh_trade_route_usage(state,economy_rules,false,live_accounts());actors::refresh(state);military_initialize(state);
        log("Campaign started: " + state.at("countries").at(player).at("name").get<std::string>() + ".");
        apply_map_default(in);
        province_ram::enable(state);
        return snapshot();
    }

    // The Japan client can request a clear map for testing. A saved choice
    // takes priority. The normal observer history continues to update.
    void apply_map_default(const json& in) {
        if (state.at("id") == "japan_1400" && in.value("default_reveal_map", false)
                && !state.value("campaign_options",json::object()).value("ironman",false)
                && !economy_detail::object(state, "developer").contains("reveal_map"))
            state["developer"]["reveal_map"] = true;
    }

    // A previous 991-location save may have a road across every border.
    // Keep ownership, investments, damage, and the timing of the current
    // march. Only future legs that depended on a retired road need rerouting.
    static void restore_transport(json& world,const json& chart) {
        if(chart.at("id")!="japan_1400" || !chart.contains("region_modules"))return;
        using namespace military_detail;
        auto& provinces=world.at("provinces");
        bool revised=false;
        for(const auto& [id,installed]:chart.at("provinces").items()){
            auto& saved=provinces.at(id);
            // Old Japanese island saves predate a few bidirectional sailings.
            // Copy only missing authored ferry links, keeping live ports, troops,
            // ownership and the arrival date of any ongoing movement untouched.
            if(!installed.contains("region_pack") && installed.contains("ferry_neighbors")){
                for(const auto& [dest,leg]:installed.at("ferry_neighbors").items()){
                    if(!saved.contains("ferry_neighbors") || !saved.at("ferry_neighbors").contains(dest)){
                        saved["ferry_neighbors"][dest]=leg;
                        auto& adjacent=saved.at("neighbors");
                        if(std::find(adjacent.begin(),adjacent.end(),dest)==adjacent.end())adjacent.push_back(dest);
                        revised=true;
                    }
                }
            }
            if(!installed.contains("travel_neighbors")){
                saved.erase("travel_neighbors");
                continue;
            }
            const auto& roads=installed.at("travel_neighbors");
            if(!saved.contains("travel_neighbors") || saved.at("travel_neighbors")!=roads){
                saved["travel_neighbors"]=roads;
                revised=true;
            }
        }
        if(!revised)return;
        world["region_modules"]=chart.at("region_modules");
        if(chart.contains("regional_trade_roads"))world["regional_trade_roads"]=chart.at("regional_trade_roads");
        for(auto& army:world.at("military").at("armies")){
            if(!army.contains("movement") || str(army,"status")=="returning")continue;
            auto& move=army.at("movement");
            const auto& rest=array(move,"route");
            if(rest.empty() || !rest.back().is_string())continue;
            std::string here=str(move,"target");
            for(const auto& next:rest){
                if(!next.is_string() || !provinces.contains(here))break;
                const auto& from=provinces.at(here);
                const auto& links=travel_neighbors(from);
                if(from.contains("travel_neighbors") && std::find(links.begin(),links.end(),next)==links.end()){
                    const auto path=route(world,str(move,"target"),rest.back().get<std::string>(),str(army,"owner"));
                    json planned=json::array();
                    for(std::size_t k=1;k<path.size();++k)planned.push_back(path[k]);
                    move["route"]=std::move(planned);
                    break;
                }
                here=next.get<std::string>();
            }
        }
    }

    json restore(const json& in) {
        auto save = exact_input(in, "save");
        if (save.value("format", std::string{}) != "world-conquest-godot-1") return fail("This save uses a different campaign format.");
        auto restored = std::move(save.at("state"));
        japan_timeline::initialize(restored,false);
        const bool legacy_options=!restored.contains("campaign_options");
        restored["campaign_options"]=campaign_options::normalize(restored.value("campaign_options",json::object()));
        if(legacy_options)restored["log"].push_back("Campaign options initialized: Random World Events; Plausible formables.");
        if(restored.value("campaign_options",json::object()).value("ironman",false)){
            const auto slot=restored.value("ironman_id",std::string{});if(slot.rfind("ironman-",0)!=0||slot.size()>64||slot.size()<=8||!std::all_of(slot.begin()+8,slot.end(),[](unsigned char ch){return ch>='0'&&ch<='9';}))return fail("Invalid Ironman slot identifier.");restored.erase("developer");
        }
        if(restored.contains("developer")) {
            if(!restored.at("developer").is_object())return fail("Invalid saved developer settings.");
            for(const auto& item:restored.at("developer").items())
                if((item.key()!="reveal_map"&&item.key()!="accept_player_peace"&&item.key()!="reveal_information"&&item.key()!="show_person_chances")||!item.value().is_boolean())
                    return fail("Invalid saved developer setting.");
        }
        const auto map = exact_input(in, "map");
        if (restored.value("administrative_setup_revision", 0) != map.value("administrative_setup_revision", 0))
            return fail("This save uses a different Regions/Areas setup. Start a new campaign for the installed geography; the saved campaign has not been modified.");
        bool offshore_added=false;
        if (!hud_monthly::valid(restored)) return fail("Invalid saved monthly HUD accounting.");
        southern::Arrivals arriving;
        if(const auto error=southern::restore(restored,map,offshore_added,arriving))return fail(error);
        if (restored.at("id") != map.at("id") || restored.at("provinces").size() != map.at("provinces").size() ||
            !restored.at("countries").contains(restored.at("player_tag").get<std::string>())) return fail("Saved scenario does not match the map.");
        for (auto it = map.at("provinces").begin(); it != map.at("provinces").end(); ++it) {
            if (!restored.at("provinces").contains(it.key())) return fail("Saved province identifiers do not match the map.");
            // These are fixed map features. Fort buildings, sabotage timers,
            // occupations and troops still come from the campaign save.
            if(ming::member(it.value())){
                auto& saved_province=restored.at("provinces").at(it.key());
                for(const auto field:{"ming_wall","ming_crossings"}){
                    const auto feature=it.value().find(field);
                    if(feature==it.value().end())saved_province.erase(field);
                    else saved_province[field]=*feature;
                }
            }
        }
        if(restored.value("expansion_model_version",0)!=1)return fail("This save predates the population-reserve and settler model (v268). Start a new campaign; old saves have not been modified.");
        settlers::validate(restored);
        estate_quests::validate(restored);

        assign_rules(in,restored.at("id")=="japan_1400");
        bind_region_ports(map);
        bind_irrigation(restored,in);
        if(!arriving.countries.empty()){
            // Materialise only the new provinces with opening economy defaults.
            // Reusing a global new-game setup here would erase live investments.
            json newcomers={{"id","japan_1400"},{"countries",json::object()},{"provinces",json::object()}};
            for(const auto& id:arriving.provinces)newcomers["provinces"][id]=restored.at("provinces").at(id);
            for(const auto& tag:arriving.countries)newcomers["countries"][tag]=restored.at("countries").at(tag);
            seed_economy(newcomers,economy_rules,true);
            initialize_society_identities(newcomers);
            for(const auto& id:arriving.provinces){
                auto& p=newcomers["provinces"][id];
                p["coastal"]=(!economy_rules.value("_physical_coasts",false)&&expansion::coastal(restored,p))
                    ||economy_detail::object(economy_rules,"_harbor_sites").contains(id);
                // Keep the new chart's distinction between ports and empty landing sites.
                restored.at("provinces")[id]=std::move(p);
            }
            restored.at("countries").update(newcomers.at("countries"));
        }
        validate_economy_state(restored, economy_rules);
        military_detail::validate_dutch_units(restored);
        validate_social_status(restored);
        seed_economy(restored, economy_rules);
        // Explicit additive upgrade: preserve saved settlement counts and any
        // authored profile; legacy saves default to 1.5% elite / no owned nomads.
        const bool social_upgrade = !restored.contains("social_model_version");
        initialize_social_status(restored);
        if (social_upgrade) restored["log"].push_back("Social population model upgraded to version 1; total population preserved.");
        military_reconcile_capitals(restored);
        remember_active_countries(restored);
        military_cleanup_inactive_countries(restored);
        for(auto& country:restored["countries"])for(const auto& government:content_rules.at("governments"))
            if(government.at("id")==country.value("governance",std::string("tribal_council")))country["government"]=government;
        military_initialize(restored);
        std::map<std::string,std::string> arriving_armies;
        Holdings founding;
        for(const auto& id:arriving.provinces)
            founding[province_owner(restored.at("provinces").at(id))].push_back(id);
        for(const auto& tag:arriving.countries){
            auto& c=restored["countries"][tag];
            const auto capital=military_detail::capital(restored,tag);
            if(capital.empty())continue;
            const auto& holdings=founding[tag];
            const auto size=jp_shogunate::opening_regiments(static_cast<int>(holdings.size()),false);
            auto& seat=restored["provinces"][capital];
            const int needed=std::max(1,size-2);
            if(economy_rules.at("buildings").contains("Barracks") && military_detail::level(seat,"Barracks")<needed){
                seat["buildings"]["Barracks"]=needed;
                people::add(seat["building_order"],"Barracks");
            }
            const auto [cap,daily]=military_detail::limits(restored,tag,&holdings);
            c["manpower"]=cap;
            c["manpower_capacity"]=cap;
            c["manpower_daily"]=daily;
            c["army_capacity"]=military_detail::force_capacity(restored,tag,&holdings);
            arriving_armies[tag]=military_detail::create(restored,tag,capital,"infantry",size);
        }
        if (!war_rules.empty()) military_configure_war(restored, war_rules);
        nation_initialize(restored, nation_rules);revolt::upgrade(restored,nation_rules);revolt::maintain(restored,int(restored["day"]));
        nation_normalize_unrest(restored);
        const bool systems_upgrade=!restored.contains("world_systems");
        systems::initialize(restored,systems_rules);
        if(restored["military"].value("combat_model_version",0)>2)return fail("Unsupported battle formation version.");
        if(restored["military"].value("combat_model_version",0)!=2)restored["log"].push_back("Combat upgraded to formation v2; active battles deploy surviving regiments on next contact.");
        if(restored["military"].contains("daily_battle_model")&&restored["military"]["daily_battle_model"]!=1)return fail("Unsupported daily battle schedule model.");
        if(!restored["military"].contains("daily_battle_model"))restored["log"].push_back(restored.at("id")=="japan_1400"?"Battles resolve once per day, alternating Fire and Shock with a randomly selected time of day. Previous history retained.":"Battles now resolve once/day with a random time-of-day modifier; old history is retained.");restored["military"]["daily_battle_model"]=1;restored["military"]["combat_model_version"]=2;restored["battle_rules"]=battle_rules;military_detail::validate_battle_formations(restored);country_initialize(restored,country_rules);const bool finance_upgrade=!restored.contains("governance_finance");state_finance::initialize(restored);restored["governance_finance"].erase("authority_signature");state_finance::refresh_if_needed(restored);people::initialize(restored);actors::initialize(restored);jp_service::initialize(restored);jp_maritime::reconcile(restored,economy_rules);if(finance_upgrade)restored["log"].push_back("Governance/finance v1 initialized: Authority, capacity, corruption, inflation and debt; estate equilibrium base 50.");
        if(systems_upgrade)restored["log"].push_back("World systems upgraded to v1: prestige, infamy, estate accounts, climate, weather and religion initialized.");
        if (!restored.contains("events")) campaign_events::initialize(restored, event_rules, 235u);
        // Older Japan saves could name a rebel occupation as a peace partner.
        // Discard only that transient AI timer. Validate all other data normally.
        if(restored.at("id")=="japan_1400" && restored.contains("peace") &&
           restored.at("peace").contains("ai")){
            auto& ai=restored.at("peace").at("ai");
            for(const auto* field:{"defeated_since","surrenders"})if(ai.contains(field)&&ai.at(field).is_object()){
                auto& records=ai.at(field);
                for(auto it=records.begin();it!=records.end();){
                    if(military_detail::str(it.value(),"victor")=="Neutral" && peace_detail::known(restored,it.key()))
                        it=records.erase(it);
                    else ++it;
                }
            }
        }
        // Newly surveyed courts get the same one-time command as on a fresh
        // start, using this save's actual day and its next unused army ID.
        for(const auto& [tag,id]:arriving_armies){
            const auto hire=nation_hire_general_ready(restored,nation_rules,tag,restored.at("day"),json(),true);
            if(!hire.value("ok",false) || !nation_assign_general_ready(restored,tag,id,hire.at("general").get<std::string>()).value("ok",false))
                return fail("Cannot appoint the opening commander of "+tag+".");
        }
        mobilization::validate(restored);military_initialize(restored);
        restore_transport(restored,map);
        const auto peace_validation = peace_validate_state(restored);
        if (!peace_validation.value("ok", false)) return peace_validation;
        peace_initialize(restored);
        validate_intelligence_state(restored);
        if (!frontier_settlement::valid(restored,economy_rules)) return fail("Invalid frontier expedition in save.");
        if (!restored.contains("hud_monthly")) hud_monthly::initialize(restored, "load");
        else if(!arriving.countries.empty()){
            // Preserve every prior opening and close. New tags get a neutral
            // initial comparison, independent of the month of the old save.
            auto& ledger=restored.at("hud_monthly");
            const auto baseline=hud_monthly::values(restored);
            for(const auto& tag:arriving.countries){
                ledger["opening"][tag]=baseline.at(tag);
                auto& closed=ledger.at("last_closed");
                if(!closed.is_null()){
                    closed["opening"][tag]=baseline.at(tag);
                    closed["closing"][tag]=baseline.at(tag);
                }
            }
        }
        army_supplies::initialize(restored,weapons_rules_);frontier_goods::initialize(restored,goods_rules_);national_ideas::initialize(restored,idea_rules_);
        state = std::move(restored);
        set_date();
        japanese_research.initialize(state);
        if(japanese_events.enabled())jp_effects::expire(state,month_index());
        if(systems_upgrade)systems::weather_month(state,month_index(),state.at("month_of_year"),true);
        else if(offshore_added||!arriving.provinces.empty())
            systems::weather_month(state,month_index(),state.at("month_of_year"),true,offshore_added,!arriving.provinces.empty());
        systems::refresh_religion(state);
        intelligence_update(state);
        economy_refresh_trade_route_usage(state,economy_rules,true,live_accounts());actors::refresh(state);
        apply_map_default(in);
        province_ram::enable(state);
        return snapshot();
    }

    // Freeze the rota with the receipts. A conquest during the month must
    // never move a payday backwards or grant a second round of AI spending.
    // Old mid-month saves finish their existing schedule before switching.
    void plan_paydays(const std::string& player,int month) {
        auto& ledger=state.at("economy");
        if(ledger.value("payday_month",-1)==month)return;
        std::vector<std::pair<int,std::string>> roster;
        for(const auto& [tag,c]:state.at("countries").items()) {
            if(tag==player || tag=="Neutral" || tag.empty())continue;
            roster.emplace_back(-std::max(1,c.value("governed_territories",0)),tag);
        }
        // Place the biggest realms on different days, then fill lighter days
        // first. The whole tag breaks ties, independently of worker timing.
        std::sort(roster.begin(),roster.end());
        std::array<int,27> load{};
        json days=json::object();
        for(const auto& [weight,tag]:roster) {
            const size_t start=(ai_review_day(tag)+8)%load.size();
            auto slot=start;
            for(size_t offset=1;offset<load.size();++offset) {
                const auto k=(start+offset)%load.size();
                if(load[k]<load[slot])slot=k;
            }
            days[tag]=2+int(slot);
            load[slot]+=12-weight;
        }
        ledger["paydays"]=std::move(days);
        ledger["payday_month"]=month;
    }

    void monthly_maintenance() {
        const auto& date = state.at("date");
        const int calendar_day = date.at("day");
        std::set<std::string> settled;
        const auto player = state.at("player_tag").get<std::string>();
        const int month = month_index();
        if(calendar_day==1 && frontier_settlement::advance(state,month)){
            accounts_={};
            sight_inputs_.clear();
            systems::refresh_religion(state);
            state_finance::refresh_if_needed(state);
            economy_refresh_trade_route_usage(state,economy_rules,true,live_accounts());
        }
        if(calendar_day==1){jp_population::advance(state,economy_rules,month);expansion::growth_reserves(state,month,economy_rules);expansion::month(state,month);}
        if(calendar_day==1){systems::monthly(state,month,state.at("month_of_year"));state_finance::refresh_if_needed(state);state_finance::month(state,month);people::month(state,month);actors::refresh(state);}
        if(calendar_day==1){jp_service::court_month(state);jp_maritime::month(state,month,economy_rules);}
        if (calendar_day == 1) freeze_economy_ready(state, economy_rules, month,live_accounts());
        const auto& provinces=state.at("provinces");
        const bool japan=state.at("id")=="japan_1400";
        if(japan && calendar_day==1)plan_paydays(player,month);
        const auto& ledger=state.at("economy");
        const auto& schedule=economy_detail::object(ledger,"paydays");
        const bool distributed=japan && ledger.value("payday_month",-1)==month;
        auto payday_for=[&](const std::string& tag){
            if(tag==player)return 1;
            const int legacy=military_ai_pay_day(tag);
            return distributed?std::clamp(schedule.value(tag,legacy),2,28):legacy;
        };
        std::set<std::string> active;
        bool payday=false;
        // Schedule once per clan, then collect only its holdings. Japan has
        // many days with no payroll or AI review, and most reviews involve
        // just one clan. Keep stable country and province ordering.
        std::set<std::string> due;
        if(japan){
            for(const auto& item:state.at("countries").items()){
                const auto& tag=item.key();
                if(tag.empty()||tag=="Neutral")continue;
                const int pay=payday_for(tag);
                if(calendar_day==pay){payday=true;due.insert(tag);}
                else if(tag!=player && ai_review_day(tag)==calendar_day)due.insert(tag);
            }
            if(due.empty())return;
        }
        const bool review=japan && std::any_of(due.begin(),due.end(),[&](const auto& t){
            return t!=player && ai_review_day(t)==calendar_day;
        });
        ProvinceOwners ownership(provinces,japan?&due:nullptr,&active,review);
        if(active.empty())return;
        // All clan paydays in a single pass. Payroll does not change troops.
        const auto upkeep=japan && payday ? military_detail::upkeep_by_owner(state) : std::map<std::string,double>{};
        for (auto& [tag, country] : state["countries"].items()) {
            if (tag == "Neutral" || !active.count(tag)) continue;
            const int pay_day = payday_for(tag);
            if (pay_day != calendar_day) continue;
            const auto& owned = ownership.owned(tag);
            if(japan && ledger.at("month")==month && economy_detail::contains_tag(ledger.at("paid"),tag))continue;
            monthly_society(state, tag, &owned);
            settled.insert(tag);
            if(japan) {
                const auto amount=upkeep.find(tag);
                country["monthly_army_upkeep"]=amount==upkeep.end()?0.0:std::ceil(amount->second-1e-9);
            } else country["monthly_army_upkeep"] = military_monthly_upkeep(state, tag);
            const auto finances = collect_economy_country_ready(state, economy_rules, tag, month, &owned);
            if(finances.value("ok",false)){
                systems::settle_estates(state,tag,finances);
                if(tag==player)japanese_events.income(state,tag,month,finances.value("income",0.));
            }
            nation_monthly_ready(state, nation_rules, tag, month, finances.value("income", 0.0), &owned);
            state_finance::settle(state,tag);
            if (tag == player && finances.value("ok", false)) log("Monthly economy settled.");
            if (tag != player) {
                nation_ai_month_ready(state, nation_rules, tag, month, state.at("day"), &owned);
                economy_ai_build_ready(state, economy_rules, tag, state.at("day"), month, construction_rules, &owned);
                if(state.at("id")=="japan_1400" && month%3==0)japan_roads::plan(state,tag,owned);
            }
        }
        for(const auto& tag:active)if(tag!=player&&tag!="Neutral"&&ai_review_day(tag)==calendar_day)
            {
                {
                    const ContactScope before_reform(state,ownership.entries());
                    jp_service::court_ai(state,tag);
                    jp_service::ai(state,tag);
                }
                expansion::ai(state,tag);
                if(ownership.owned(tag).empty())continue;
                const ContactScope contacts(state,ownership.entries());
                ai_country_month(state,nation_rules,content_rules,economy_rules,tag,month,&ownership.owned(tag));country_ai_laws(state,tag);country_ai_reforms(state,tag);state_finance::ai(state,tag,0);people::ai(state,tag);actors::ai(state,content_rules,tag);mobilization::ai(state,tag,&ownership.owned(tag),economy_rules);
            }
        if(!settled.empty()){
            if(!japan)systems::refresh_religion(state);
            else {
                // A staggered payday must not turn a monthly world pass
                // into 28 world passes. Policies still have their own expiry.
                std::vector<json*> affected;
                for(const auto& tag:settled)for(const auto& id:ownership.owned(tag))
                    affected.push_back(&state.at("provinces").at(id));
                systems::refresh_religion(state,&settled,&affected);
            }
        }
    }

    bool market_refresh_due(const json& jobs) const {
        // The global market closes on day 1, after construction. A quiet
        // AI's local project can wait for that close. The signature still
        // checks seat control, merchant availability, treaties and routes
        // every day. Player projects always refresh immediately.
        if(!jobs.empty() && state.at("id")!="japan_1400")return true;
        for(const auto& job:jobs)if(job.at("type")=="completed"){
            const auto& tag=job.at("owner");
            if(tag==state.at("player_tag")){return true;}
            const auto& p=state.at("provinces").at(job.at("province").get_ref<const std::string&>());
            const auto& hub=economy_detail::object(state,"market_centres");
            const auto seat=hub.find(economy_detail::str(p,"market",""));
            if(seat!=hub.end()){
                const auto id=seat->is_string()?economy_detail::str(*seat):
                    economy_detail::str(*seat,"province",economy_detail::str(*seat,"centre",""));
                if(economy_detail::owner(economy_detail::object(state.at("provinces"),id))==state.at("player_tag").get_ref<const std::string&>()){
                    return true;
                }
            }
            for(const auto& war:state.at("military").at("wars"))if(war.value("active",false)&&
               (war.at("a")==tag || war.at("b")==tag)){return true;}
        }
        return false;
    }

    void advance_day() {
        const int next = state.at("day").get<int>() + 1;
        state["day"] = next;
        set_date();
        hud_monthly::begin_day(state);expansion::daily(state);
        if(state.at("id")=="japan_1400")frontier_storms::daily(state);
        if(japanese_events.enabled() && state.at("date").at("day")==1)jp_effects::expire(state,month_index());
        if(japanese_research.enabled() && state.at("date").at("day")==1)japanese_research.begin_month(state);
        const auto jobs = construction_advance(state, economy_rules, next);
        for (const auto& job : jobs) if (job.at("owner") == state.at("player_tag")) {
            log(job.at("building").get<std::string>() + " construction " + job.at("type").get<std::string>() + ".");
            if(job.at("building")=="Artificial Island" && job.at("type")=="completed" && state.at("id")=="japan_1400"){
                const auto id=job.at("province").get<std::string>();
                const auto& spec=economy_rules.at("buildings").at("Artificial Island");
                const auto dues=std::to_string(economy_detail::integer(spec,"dutch_trade"));
                const auto upkeep=std::to_string(economy_detail::integer(spec,"upkeep"));
                state["events"]["pending"].push_back({{"type","notice"},{"island_art",true},
                    {"heading","Artificial Island Project"},{"place",state.at("provinces").at(id).value("name",id)},
                    {"title","Very Trade Island"},
                    {"description","One bridge, one guardhouse and a sign the size of a house. We have recreated the natural habitat of the Dutch trader.\n\n"
                        "Passing merchants have spotted the sign. After "+std::to_string(dutch::wait_months)+" months under our control, the first families will settle here.\n\n"
                        "Dutch trade brings in "+dues+" gold per month while we control the coast. Monthly upkeep costs "+upkeep+" gold."}});
            }
        }
        for (const auto& event : nation_daily_ready(state, nation_rules, next)) {
            if (event.at("type") != "rebellion") continue;
            const auto province = event.at("province").get<std::string>();
            const auto army = military_detail::create(state, "Neutral", province, event.value("unit",std::string{"militia"}), event.at("regiments"));
            state["nation"]["rebellions"][province]["army_id"] = army;
            log("Rebellion in " + province + ".");
        }
        if(actors::daily(state,economy_rules)){
            accounts_={};
            sight_inputs_.clear();
            systems::refresh_religion(state);
            state_finance::refresh_if_needed(state);
            economy_refresh_trade_route_usage(state,economy_rules,true,live_accounts());
        }
        country_annual_reforms(state);
        national_ideas::daily(state);
        if(state.at("date").at("day")==1)army_supplies::monthly(state,economy_rules);
        monthly_maintenance();
        std::optional<std::set<std::string>> active_realms;
        {
            std::optional<military_detail::CapitalScope> observed;
            military_tick(state, next, state.at("date").at("day") == 1,state.at("id")=="japan_1400"?&observed:nullptr);
            military_ai_step(state, state.at("player_tag"), true);
            if(observed){
                const ContactScope contacts(state,observed->view().owned);
                ai_field_reviews(state,nation_rules,observed->view());
                active_realms=observed->view().active;
            }
        }
        ai_tactical_capabilities(state,state.at("player_tag"));
        const auto rebellion_results=nation_resolve_rebellions_ready(state, nation_rules, next,economy_rules);
        if(!rebellion_results.empty()){accounts_={};player_land_.reset();sight_inputs_.clear();}
        for(const auto& outcome:rebellion_results)if(outcome.value("type",std::string{})=="national_restoration") {
            active_realms.reset();
            military_reconcile_capitals(state);
            systems::refresh_religion(state);
            break;
        }
        const auto outcomes = peace_ai_step(state, state.at("player_tag"), month_index(),active_realms?&*active_realms:nullptr);
        for (const auto& surrender : outcomes.value("new_surrenders", json::array())) {
            if (surrender.value("requires_player_terms", false)) {
                state["events"]["pending"].push_back({{"type", "peace"}, {"heading", "Unconditional Surrender"},
                    {"title", state.at("countries").at(surrender.at("loser").get<std::string>()).at("name")},
                    {"description", "The defeated country has surrendered. Set your peace terms."}, {"target", surrender.at("loser")}});
            }
        }
        jp_service::daily(state);
        mobilization::daily(state);
        historical_timeline.advance(state);
        campaign_events::advance(state, event_rules, prices);
        campaign_notifications::collect(state);
        estate_quests::advance(state);
        japanese_events.monthly(state,month_index());
        systems::refresh_if_needed(state);
        // The finance census already visits every habitable territory after peace.
        std::set<std::string> alive;
        state_finance::daily_and_refresh(state,&alive,&player_land_.emplace());
        if(japanese_research.enabled() && japan_tech::last_day(state.at("date")))japanese_research.end_month(state);
        check_victory(alive);
        const bool market_changed=market_refresh_due(jobs);
        economy_refresh_trade_route_usage(state,economy_rules,market_changed,live_accounts());
        const bool fixed=state.at("id")=="japan_1400";
        if(!fixed || !sight_inputs_.unchanged(state)){intelligence_update(state,{},fixed);}
    }

    json stop_move(json& world,const std::string& tag,const std::string& id){return military_stop_move(world,tag,id);}

    static void remember_active_countries(json& world) {
        if (!world.contains("ever_active")) world["ever_active"] = json::object();
        for (const auto& province : world.at("provinces")) {
            const auto owner = province.at("owner").get<std::string>();
            if (military_detail::national_land(province) && owner != "Neutral") world["ever_active"][owner] = true;
        }
    }

    void check_victory() {
        std::set<std::string> alive;
        for (const auto& p : state.at("provinces")) {
            if (military_detail::national_land(p) && p.at("owner") != "Neutral") alive.insert(p.at("owner").get<std::string>());
        }
        check_victory(alive);
    }

    void check_victory(const std::set<std::string>& alive) {
        if (!state.contains("ever_active")) state["ever_active"] = json::object();
        for (const auto& tag : alive) {
            state["ever_active"][tag] = true;
            if (state["countries"][tag].value("eliminated", false)) state["countries"][tag]["eliminated"] = false;
        }
        std::set<std::string> eliminated;
        for (auto& [tag, active] : state["ever_active"].items()) {
            if (active == true && !alive.count(tag)) {
                active = false;
                // Peace has already removed these deployments transactionally.
                if (!state["countries"][tag].value("eliminated", false)) eliminated.insert(tag);
                log(state.at("countries").at(tag).at("name").get<std::string>() + " has been eliminated!");
            }
        }
        military_cleanup_eliminated(state, eliminated);
        if (state.value("game_over", false)) return;
        const auto player = state.at("player_tag").get<std::string>();
        const auto& date = state.at("date");
        std::string heading, description;
        if (!alive.count(player)) { heading = "Game Over"; description = "You have been defeated!"; }
        else if (alive.size() == 1) { heading = "Victory!"; description = "You conquered the entire world!"; }
        else if (japan_timeline::stamp(state)>="1603-03-24") {
            heading = "Campaign Complete"; description = "The historical campaign concludes.";
        }
        if (heading.empty()) return;
        state["game_over"] = true;
        log(description);
        state["events"]["pending"].push_back({{"type", "notice"}, {"heading", heading}, {"title", heading}, {"description", description}});
        if(heading=="Campaign Complete"){state["events"]["pending"].back()["timeline_art"]="res://Assets/backgrounds/japan_timeline/end_1603.png";state["events"]["pending"].back()["description"]="24 March1603. "+japan_timeline::ruler(state,player)+" of "+japan_timeline::name(state,player)+" closes this chronicle.";}
    }

    json inspect(const std::string& id,bool include_buildings=false) const {
        const auto player = state.at("player_tag").get<std::string>();
        if (!intelligence_explored(state, id, player)) return fail("This location has not been explored.");
        auto p = state.at("provinces").at(id);
        province_ram::unpack(p);
        const auto& memory = intelligence_detail::state(state, player);
        if(!intelligence_detail::developer_reveal(state,player)) {
            p["owner"] = intelligence_detail::object(memory, "seen_owners").value(id, p.at("owner"));
            p["controller"] = intelligence_detail::object(memory, "seen_controllers").value(id, p.at("controller"));
        }
        for(const auto role:{"cores","claims"}) {
            auto active=json::object();for(const auto& title:economy_detail::object(p,role).items())
                if(nation_detail::title(p,role,title.key(),state.at("day")))active[title.key()]=title.value();
            p[role]=std::move(active);
        }
        const auto& jobs = economy_detail::object(economy_detail::object(state, "building_projects"), id);
        auto projects=json::array();for(const auto& job:economy_detail::object(economy_detail::object(state,"nation"),"projects"))
            if(job.value("province",std::string{})==id&&job.value("owner",std::string{})==player)projects.push_back(job);
        refresh_social_status(p);
        json result={{"ok",true},{"province",p},{"economy",province_economy(p,economy_rules,economy_detail::tech_effects(state,economy_detail::owner(p)))},{"jobs",jobs},{"projects",projects}};
        if(p.contains("storm_damage") && state.contains("storm_recovery")){
            result["province"]["storm_days"]=state.at("storm_recovery").at(id).get<int>()-state.at("day").get<int>();
            result["province"]["weather_effects"]=province_ram::weather_view(p);
        }
        if(frontier_goods::land(p)&&economy_detail::owner(p)=="Neutral")result["colonization_goods"]=frontier_goods::chances(state,p);
        result["colonize"]=settlers::quote(state,player,id);
        result["fishing"]={{"reason",expansion::fishing_block(state,player,id)},{"active",systems::obj(systems::obj(state,"fishing_expeditions"),player)}};
        result["project_actions"]={{"core",nation_project_availability(state,nation_rules,player,id,"core",state.at("day"))},
                                   {"claim",nation_project_availability(state,nation_rules,player,id,"claim",state.at("day"))}};
        if(state.at("id")=="japan_1400"){
            if(military_detail::level(p,"River Dam")>0 && economy_detail::owner(p)==player){
                const auto& tech=economy_detail::tech_effects(state,player);
                const double food=economy_detail::controlled(p)?jp_irrigation::food(p):0.;
                result["irrigation"]={{"limit",economy_detail::integer(p,"jp_irrigation_limit")},
                    {"plots",military_detail::level(p,"Irrigated Rice")},{"food",food},
                    {"capacity",int(std::round(food*jp_irrigation::residents_per_food*
                        jp_irrigation::agriculture_factor(economy_detail::num(tech,"agriculture_output_pct"))))}};
            }
            if(military_detail::level(p,"Artificial Island")>0){
                const auto& spec=economy_rules.at("buildings").at("Artificial Island");
                const auto dues=economy_detail::num(spec,"dutch_trade")+(dutch::founded(p)?dutch::bonus(p):0);
                result["dutch_trade"]=economy_detail::controlled(p)?dues:0.;
                result["dutch_merchants"]=dutch::merchants(p);
                result["dutch_residents"]=dutch::settlers(p);
                result["island_upkeep"]=economy_detail::num(spec,"upkeep");
                result["island_wait"]=dutch::wait_months;
            }
            const int harbor=military_detail::level(p,"Harbor");
            if(harbor>0 && economy_rules["buildings"].contains("Harbor")){
                const auto& spec=economy_rules.at("buildings").at("Harbor");
                const double factor=economy_detail::controlled(p)?harbor*systems::effect(p,"production")*std::clamp(economy_detail::num(p,"authority",100.)/100.,0.,1.):0.;
                for(const auto& item:spec.at("goods").items())result["harbor_goods"][item.key()]=item.value().get<double>()*factor;
                result["harbor_net"]=economy_money(spec["output"].get<double>()*factor-spec["upkeep"].get<double>()*harbor);
            }
        }
        result["local_production"]=local_production::view(p,economy_rules,economy_detail::tech_effects(state,economy_detail::owner(p)));
        const auto labor=labor_used(p,economy_rules);const auto counts=economy_detail::object(economy_detail::object(p,"demographics"),"social_counts");
        for(const auto& kind:{std::string("Urban"),std::string("Rural"),std::string("Elite")}){const auto key=kind=="Urban"?"urban":kind=="Rural"?"rural":"elite";const double jobs=kind=="Elite"?economy_detail::num(labor,"elite"):economy_detail::num(labor,key);const double population=economy_detail::num(counts,kind);result["province"]["employment"][kind]={{"employed",std::min(jobs,population)},{"jobs",jobs}};}
        if(include_buildings)result["building_previews"]=construction_previews(state,economy_rules,p,id,player,construction_rules,player_land_?&*player_land_:nullptr);
        return result;
    }

    json map_layer(const std::string& mode, const json* frame=nullptr) const {
        json result = json::object();
        const auto player = state.at("player_tag").get<std::string>();
        if (mode == "Economy") {
            // Provinces are independent. Workers write one private colour
            // per row, then the caller publishes the sorted map once.
            struct Row { const json::object_t::value_type* source; const char* color; };
            const auto& provinces = state.at("provinces").get_ref<const json::object_t&>();
            std::vector<Row> rows;
            rows.reserve(provinces.size());
            for (const auto& entry : provinces)
                if (!entry.second.at("water").get<bool>()) rows.push_back({&entry, nullptr});
            sim_jobs::parallel_for(rows.size(), 64, [&](std::size_t begin, std::size_t end) {
                for (auto i=begin; i<end; ++i) {
                    const auto& p = rows[i].source->second;
                    if (p.value("impassable", false)) { rows[i].color="#50524e"; continue; }
                    const auto& tech = economy_detail::tech_effects(state,economy_detail::owner(p));
                    const double income = province_gross(p, economy_rules, tech);
                    rows[i].color = income >= 12 ? "#176b45" : income >= 8 ? "#3b9567" : income >= 5 ? "#a8a04b" : "#8a9099";
                }
            });
            json layer = {{"ok", true}};
            layer["colors"] = json::object();
            auto& colors = layer["colors"].get_ref<json::object_t&>();
            for (const auto& row : rows) colors.emplace_hint(colors.end(),row.source->first,row.color);
            return layer;
        }
        const bool uses_owner = mode == "Claims" || mode == "Relations" || mode == "Primary Culture";
        const auto& memory = intelligence_detail::state(state, player);
        const auto& seen_owners = intelligence_detail::object(memory, "seen_owners");
        const bool reveal = uses_owner && intelligence_detail::developer_reveal(state,player);
        // During advance the exact same observer-filtered frame already exists.
        json standalone;
        if (mode == "Army strength" && !frame) {
            standalone = intelligence_view(state, player, false);
            frame = &standalone;
        }
        std::map<std::string, std::size_t> regiments;
        std::set<std::string> unknown_strength;
        if (mode == "Army strength") for (const auto& army : frame->at("armies")) {
            if(army.value("known_strength",false))regiments[army.at("province").get<std::string>()] += army.at("regiments").size();
            else unknown_strength.insert(army.at("province").get<std::string>());
        }
        for (const auto& [id, p] : state.at("provinces").items()) {
            if (p.at("water")) continue;
            if (p.value("impassable", false)) { result[id] = "#50524e"; continue; }
            const auto owner = uses_owner ? (reveal?intelligence_detail::owner(p):intelligence_detail::str(seen_owners, id, intelligence_detail::owner(p))) : std::string{};
            if (mode == "Development") {
                int score = 0;
                for (const auto& level : p.at("development")) score += level.get<int>();
                result[id] = score >= 20 ? "#166534" : score >= 12 ? "#65a30d" : score >= 5 ? "#d4a72c" : "#a8b0ba";
            } else if (mode == "Infrastructure") {
                int level = p.at("development").at("Infrastructure");
                for (const auto& count : p.at("buildings")) if (count > 0) ++level;
                result[id] = level >= 5 ? "#1d4ed8" : level >= 3 ? "#60a5fa" : level >= 1 ? "#fbbf24" : "#9ca3af";
            } else if (mode == "Roads") {
                const int grade=japan_roads::level(p);
                result[id]=!japan_roads::connected(state,p)?"#596579":grade==2?"#a568d5":grade==1?"#e1ac36":japan_roads::paved(p)?"#63b5ce":"#977550";
            } else if (mode == "Authority") {
                const double a=p.value("authority",0.);result[id]=a>=80?"#15803d":a>=60?"#65a30d":a>=40?"#eab308":a>=20?"#f97316":"#b91c1c";
            } else if (mode == "Unrest") {
                const double unrest = p.value("unrest", 0.0);
                result[id] = unrest >= 75 ? "#991b1b" : unrest >= 55 ? "#dc2626" : unrest >= 35 ? "#eab308" : "#16a34a";
            } else if (mode == "Claims") {
                result[id] = military_detail::title(state, p, "cores", player) ? "#2563eb" :
                    military_detail::title(state, p, "claims", player) ? "#f97316" : owner == player ? "#64748b" : "#cbd5e1";
            } else if (mode == "Relations") {
                const auto& relation = military_detail::object(state.at("military").at("relations"), military_detail::pair(owner, player));
                result[id] = owner == "Neutral" ? "#596579" : owner == player ? "#38bdf8" :
                    military_detail::war(state, owner, player) ? "#f14d5d" : relation.value("status", std::string{}) == "alliance" ? "#35c979" : "#a6b2c1";
            } else if (mode == "Army strength") {
                const auto found = regiments.find(id);
                const auto n = found == regiments.end() ? 0u : found->second;
                result[id] = frame->at("visibility").at(id) != 2 || unknown_strength.count(id) ? "#596579" : n >= 15 ? "#8b1e1e" :
                    n >= 8 ? "#d97706" : n >= 4 ? "#e6c86e" : "#91a7b8";
            } else if (mode == "Primary Culture") {
                const auto& shares = economy_detail::object(p.at("demographics"),"cultures");
                if (owner != player || shares.empty()) result[id] = "#36434b";
                else {
                    static const json colors = {{"Primary", "#15803d"}, {"Integrated", "#65a30d"}, {"Accepted", "#a3c84a"},
                        {"Neutral", "#eab308"}, {"Discriminated", "#f97316"}, {"Hostile", "#dc2626"}};
                    result[id] = colors.at(nation_culture_status(state, player, std::max_element(shares.begin(), shares.end()).key()));
                }
            } else if (mode == "Local Culture" || mode == "Religion") {
                const auto& parts = economy_detail::object(p.at("demographics"),mode == "Religion" ? "religions" : "cultures");
                if (!parts.empty()) result[id] = std::max_element(parts.begin(), parts.end()).key();
            }
        }
        json layer = {{"ok", true}};
        layer["colors"] = std::move(result);
        return layer;
    }

    json snapshot(bool compact = false) const {
        const auto player = state.at("player_tag").get<std::string>();
        json types = {{"ok", true}, {"id", state.at("id")}, {"day", state.at("day")}, {"date", state.at("date")},
            {"player_tag", player}, {"log", state.at("log")}};
        const auto& countries = state.at("countries");
        if (compact) {
            auto& labels = types["countries"];
            for (const auto& [tag, country] : countries.items()) labels[tag] = {{"name", country.value("name", tag)}, {"capital", country.value("capital", std::string{})}};
            for(const auto& [tag,country]:countries.items())if(country.contains("formed_color")){
                labels[tag]["short_name"]=country.value("short_name",country.value("name",tag));
                for(const auto key:{"formed_nation","formed_color","color","flag_texture","government_type"})if(country.contains(key))labels[tag][key]=country.at(key);
            }
            labels[player] = countries.at(player);
        } else {
            types["countries"] = countries;
        }
        types["military"] = military_summary(state, player,player_land_?&*player_land_:nullptr);
        if(state.at("id")=="japan_1400"){
            const auto seat=jp_shogunate::holder(state);
            auto mandate=expansion::mandate_view(state,player);
            if (!mandate.empty()) types["mandate"]=std::move(mandate);
            if(!frontier::member(countries.at(player)))
                types["shogunate"]={{"tag",seat},{"rate",jp_shogunate::tariff_pct},
                                    {"force_bonus",seat==player?jp_shogunate::force_bonus:0}};
        }
        frontier_storms::snapshot(state,types);
        types["hud_monthly_change"] = hud_monthly::view(state, player);
        if(state.contains(frontier_settlement::key))
            types[frontier_settlement::key]=frontier_settlement::view(state,economy_rules,player,{},false).at("active");
        types["rebellion_watch"]=revolt::view(state,player,player_land_?&*player_land_:nullptr);
        types["war_banners"] = war_banners(state,player);
        types["developer"]=economy_detail::object(state,"developer");
        types["difficulty"]=state.value("difficulty",std::string{"Normal"});
        types["resource_overrides"]=state.value("weapon_resource_overrides",json::object());
        types["resource_overrides"].update(state.value("province_resource_overrides",json::object()));
        types["campaign_options"]=state.value("campaign_options",json::object());
        types["ironman_id"]=state.value("ironman_id",std::string{});
        types["events"] = state.at("events").at("pending");
        types["diplomatic_inbox_count"]=state.at("events").value("diplomatic_inbox",json::array()).size();
        for(auto& item:types["events"])if(item.value("type","")=="dutch_offer")
            item=dutch::preview(state,item);
        types["game_over"] = state.value("game_over", false);
        auto observed = intelligence_view(state, player, !compact);
        types["map_markers"] = tactical_markers(state,player,observed);
        for (auto& [key, value] : observed.items()) types[key] = std::move(value);
        return types;
    }

    json research(const std::string& tag,const std::string& technology){return country_research(state,content_rules,tag,technology);}
    json government(const std::string& tag,const std::string& id){auto result=country_government(state,content_rules,tag,id);if(result.value("ok",false)){country_law_effects(state,tag);systems::refresh_if_needed(state);}return result;}

};
} // namespace wc
