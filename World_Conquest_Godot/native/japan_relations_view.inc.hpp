#pragma once
// Included by simulation.hpp once actors, diplomacy and claims are available.
// One read-only response for the open panel, without serialising the court,
// unrelated decisions, construction data or the contents of a foreign province.
namespace wc::jp_relations_view {
using systems::obj;
using systems::text;
using systems::num;
using systems::json;

inline json mission(const json& world, const std::string& player, const std::string& kind,
                    const std::string& destination) {
    for (const auto& task : obj(obj(world,"actors"),"tasks").items()) {
        const auto& t = task.value();
        if (text(t,"owner")==player && text(t,"type")==kind && text(t,"target")==destination)
            return {{"id",task.key()},{"days",std::max(0.,num(t,"end_day")-num(world,"day"))}};
    }
    const auto& spec = obj(obj(actors::rules(world),"tasks"),kind);
    const auto role = text(spec,"role");
    const auto& agents = obj(obj(obj(world,"countries"),player),"agent_summary");
    auto why = actors::block(world,player,kind,destination);
    if (why.empty() && num(obj(agents,role),"available")<=0) why="No available "+role+".";
    return {{"reason",why},{"days",num(spec,"days")},{"role",role},
            {"gold",state_finance::price(world,player,num(spec,"gold"))}};
}

inline void actions(json& view, const json& world, const json& rules, const std::string& player,
                    const std::string& target, const std::string& province) {
    const bool war = military_detail::war(world,player,target);
    const int day = static_cast<int>(num(world,"day"));
    if (!war) {
        view["envoy"] = mission(world,player,"improve_relations",target);
        view["marriage"] = people::royal_marriage_block(world,player,target);
        view["subject_price"] = systems::diplomatic_cost(world,"subject");
        const auto& subjects = obj(obj(world,"nation"),"subjects");
        for (const auto* kind : {"tributary","vassal"}) {
            auto& reason = view["subject_reasons"][kind];
            if (subjects.contains(player) || subjects.contains(target))
                reason = "Both clans must be independent.";
            else if (num(view["their_opinion"],"score")<50)
                reason = "Their opinion must reach +50.";
            else {
                const auto check = nation_subject_eligibility(world,player,target,kind,day);
                reason = check.value("ok",false) ? "" : text(check,"message","Offer unavailable.");
            }
        }
    }
    if (province.empty() || !obj(world,"provinces").contains(province) ||
        !intelligence_explored(world,province,player)) return;
    const auto& memory = intelligence_detail::state(world,player);
    const auto& location = world.at("provinces").at(province);
    const auto owner = text(location,"owner");
    const auto seen = intelligence_detail::developer_reveal(world,player) ? owner :
        text(obj(memory,"seen_owners"),province,owner);
    if (seen!=target) return;
    view["claim"] = nation_project_availability(world,rules,player,province,"claim",day);
    view["upgrade"] = mission(world,player,"improve_claim",province);
    if (war) view["fort"] = mission(world,player,"undermine_fort",province);
}
}
