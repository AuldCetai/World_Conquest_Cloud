#pragma once
#include <nlohmann/json.hpp>
#include <array>
#include <cstring>
#include <cstdint>
#include <string_view>
#include <vector>
#include <stdexcept>

// In-memory only. Values travel with their province, including staged peace
// offers / rollback copies. No pointers into a second world, no static cache.
// JSON input cannot create a binary value. Nonstandard records stay readable.
namespace wc::province_ram {
using json=nlohmann::json;
inline constexpr char marker[]="_wc_local";
inline bool packed(const json& p) {
    auto it=p.find(marker);
    return it!=p.end() && it->is_binary();
}
inline void encode(json& value) {
    auto bytes=json::to_msgpack(value);
    bytes.shrink_to_fit();
    value=json::binary(std::move(bytes));
}
inline void decode(json& value) {
    if(value.is_binary()) value=json::from_msgpack(value.get_binary());
}
inline void unpack_field(json& p,const char* key) {
    if(auto it=p.find(key);it!=p.end())decode(*it);
}
inline void pack_report(json& report) {
    if(report.is_object())encode(report);
}
inline double population_carry(const json& p) {
    auto it=p.find("jp_population");
    if(it==p.end())return 0.;
    const auto read=[](const json& report){
        auto v=report.find("carry");
        return v!=report.end()&&v->is_number()?v->get<double>():0.;
    };
    return it->is_binary()?read(json::from_msgpack(it->get_binary())):read(*it);
}

// Fixed layouts for numeric detail panels. Only use this form for exact
// schemas made entirely of doubles. Preserve modded keys and integer types.
inline constexpr std::array weather_keys={"attrition","battle","movement","production","supply"};
inline constexpr std::array authority_keys={"base","distance","corruption","occupation","religious_unity","local","temporary"};
inline constexpr std::array progress_keys={"Agriculture","Commerce","Infrastructure"};
template<size_t N> inline void pack_numbers(json& v,const std::array<const char*,N>& keys) {
    if(!v.is_object()||v.size()!=N)return;
    std::array<double,N> values;
    for(size_t i=0;i<N;++i){
        auto it=v.find(keys[i]);
        if(it==v.end()||!it->is_number_float())return;
        values[i]=it->template get<double>();
    }
    const auto* begin=reinterpret_cast<const uint8_t*>(values.data());
    v=json::binary(std::vector<uint8_t>(begin,begin+N*sizeof(double)));
}
inline double number(const json& v,size_t i) {
    double x;
    const auto& b=v.get_binary();
    if(b.size()<(i+1)*sizeof(double))throw std::logic_error("Invalid province detail buffer");
    std::memcpy(&x,b.data()+i*sizeof(double),sizeof(double));
    return x;
}
template<size_t N> inline void unpack_numbers(json& v,const std::array<const char*,N>& keys) {
    if(!v.is_binary())return;
    json result=json::object();
    for(size_t i=0;i<N;++i)result[keys[i]]=number(v,i);
    v=std::move(result);
}
inline double baseline_weather(const json& p,std::string_view kind,double fallback=1.) {
    const auto it=p.find("weather_effects");
    if(it==p.end())return fallback;
    if(it->is_binary()){
        for(size_t i=0;i<weather_keys.size();++i) if(kind==weather_keys[i])return number(*it,i);
        return fallback;
    }
    auto v=it->find(kind);
    return v!=it->end()&&v->is_number()?v->get<double>():fallback;
}
inline double weather(const json& p,std::string_view kind,double fallback=1.) {
    const double normal=baseline_weather(p,kind,fallback);
    auto hit=p.find("storm_damage");
    if(hit==p.end())return normal;
    const double loss=hit->get<double>()*.01;
    if(kind=="production")return normal*(1.-loss);
    if(kind=="supply")return normal*(1.-.6*loss);
    if(kind=="movement")return normal*(1.+.5*loss);
    return normal;
}
inline json weather_view(const json& p) {
    auto v=p.at("weather_effects");
    unpack_numbers(v,weather_keys);
    if(p.contains("storm_damage"))for(const auto key:{"production","supply","movement"})v[key]=weather(p,key);
    return v;
}
// Preserve the last recorded social partition. It may date from before a
// recent levy, so recomputing it on save could silently alter a campaign.
inline void pack_social(json& d) {
    auto a=d.find("social_counts"),b=d.find("social_groups");
    if(a==d.end()||b==d.end()||!a->is_object()||!b->is_object())return;
    json pair=json::array();
    pair.push_back(std::move(*a));pair.push_back(std::move(*b));
    encode(pair);
    *a=std::move(pair);d.erase(b);
}
inline void unpack_social(json& d) {
    auto it=d.find("social_counts");
    if(it==d.end()||!it->is_binary())return;
    auto pair=json::from_msgpack(it->get_binary());
    *it=std::move(pair.at(0));d["social_groups"]=std::move(pair.at(1));
}
inline bool initial_core(const json& v) {
    auto start=v.find("since_day");
    return v.is_object() && v.size()==2 && start!=v.end() && start->is_number_integer()
        && *start==1 && v.contains("expires_day") && v.at("expires_day").is_null();
}
inline void pack(json& p) {
    if(!p.is_object()||p.contains(marker))return;
    json meta=json::object();
    auto take=[&](const char* key){
        auto it=p.find(key);
        if(it!=p.end()){meta[key]=std::move(*it);p.erase(it);}
    };
    for(auto key:{"area_color","region_color","properties","sea_id"})take(key);
    // Keep defaults in metadata. An explicit local edit always wins.
    if(auto v=p.find("base_authority");v!=p.end()&&*v==100.)take("base_authority");
    if(auto v=p.find("authority_local_modifier");v!=p.end()&&*v==0.)take("authority_local_modifier");
    if(auto v=p.find("authority_modifiers");v!=p.end()&&v->is_array()&&v->empty())take("authority_modifiers");
    if(auto v=p.find("claims");v!=p.end()&&v->is_object()&&v->empty())take("claims");
    if(auto v=p.find("development_focus");v!=p.end()&&*v=="Agriculture")take("development_focus");
    if(auto d=p.find("demographics");d!=p.end()&&d->is_object()){
        pack_social(*d);
        if(auto rule=d->find("rule");rule!=d->end()){
            meta["rule"]=std::move(*rule);d->erase(rule);
        }
    }
    if(auto cores=p.find("cores");cores!=p.end()&&cores->is_object())
        for(auto& title:*cores)if(initial_core(title))title=json::binary({});
    if(auto v=p.find("authority_breakdown");v!=p.end())pack_numbers(*v,authority_keys);
    if(auto v=p.find("weather_effects");v!=p.end())pack_numbers(*v,weather_keys);
    if(auto v=p.find("development_progress");v!=p.end())pack_numbers(*v,progress_keys);
    if(auto v=p.find("jp_population");v!=p.end())pack_report(*v);
    encode(meta);p[marker]=std::move(meta);
}
inline void unpack(json& p) {
    auto index=p.find(marker);
    if(index==p.end()||!index->is_binary())return;
    auto meta=json::from_msgpack(index->get_binary());
    p.erase(index);
    for(auto& [key,v]:meta.items()){
        if(key=="rule")p["demographics"]["rule"]=std::move(v);
        else if(!p.contains(key))p[key]=std::move(v);
    }
    if(auto d=p.find("demographics");d!=p.end())unpack_social(*d);
    if(auto cores=p.find("cores");cores!=p.end()&&cores->is_object())
        for(auto& title:*cores)if(title.is_binary())title={{"since_day",1},{"expires_day",nullptr}};
    if(auto v=p.find("authority_breakdown");v!=p.end())unpack_numbers(*v,authority_keys);
    if(auto v=p.find("weather_effects");v!=p.end())unpack_numbers(*v,weather_keys);
    if(auto v=p.find("development_progress");v!=p.end())unpack_numbers(*v,progress_keys);
    unpack_field(p,"jp_population");
}
inline void enable(json& world) {
    if(world.at("id")=="japan_1400") for(auto& p:world.at("provinces"))pack(p);
}
} // namespace wc::province_ram
