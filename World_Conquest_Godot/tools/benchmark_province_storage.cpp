// Isolated Windows memory probe. Run once per size with a disposable state.json
// from benchmark_korea_counties.cpp and a count of additional province rows.
// Clones real populated records, without generating a playable map or new hubs.
#define NOMINMAX
#define WIN32_LEAN_AND_MEAN
#include "native_test_support.hpp"
#include <windows.h>
#include <psapi.h>
#include <chrono>
#pragma comment(lib,"Psapi.lib")

static long long committed(){
    PROCESS_MEMORY_COUNTERS_EX c{};
    if(!GetProcessMemoryInfo(GetCurrentProcess(),reinterpret_cast<PROCESS_MEMORY_COUNTERS*>(&c),sizeof(c)))
        throw std::runtime_error("GetProcessMemoryInfo");
    return static_cast<long long>(c.PrivateUsage);
}
template<class F>static double median_ms(F operation) {
    std::vector<double> samples;
    for(int i=0;i<7;++i) {
        auto start=std::chrono::steady_clock::now();
        operation();
        samples.push_back(std::chrono::duration<double,std::milli>(std::chrono::steady_clock::now()-start).count());
    }
    std::sort(samples.begin(),samples.end());
    return samples[3];
}
int main(int argc,char** argv)try{
    if(argc<3||argc>4||(argc==4&&std::string(argv[3])!="--packed"))
        throw std::runtime_error("Arguments: state.json extra_rows [--packed]");
    const bool packed=argc==4;
    const int count=std::stoi(argv[2]);
    if(count<0||count>50000)throw std::runtime_error("Use 0..50000 extra records per run");
    auto world=read(argv[1]).at("state");
    auto config=read("data/content/trade_type_1.json");
    wc::economy_japan_buildings(config);
    auto& rows=world.at("provinces");
    std::vector<const json*> original;
    if(packed)wc::province_ram::enable(world);
    for(const auto& row:rows)if(row.value("habitable",false))original.push_back(&row);
    const auto prior=committed();
    for(int i=0;i<count;++i)rows["TEST-"+std::to_string(100000+i)]=*original[i%original.size()];
    const auto stored=committed();
    wc::CountyAccounts accounts;
    auto warm=wc::economy_snapshot(world,config,false,&accounts);
    long long with_book=committed();
    size_t checksum=warm.at("owners").size();
    auto refresh=median_ms([&]{auto result=wc::economy_snapshot(world,config,false,&accounts); checksum+=result.at("owners").size();});
    auto index=median_ms([&]{wc::ProvinceOwners owners(rows);checksum+=owners.owned("JJOS").size();});
    std::string serialized;
    auto encode=median_ms([&]{
        if(!packed){serialized=rows.dump();return;}
        serialized.clear();
        serialized.push_back('{');
        for(const auto& [id,province]:rows.items()){
            if(serialized.size()>1)serialized.push_back(',');
            serialized+=json(id).dump();serialized.push_back(':');
            auto full=province;
            wc::province_ram::unpack(full);
            serialized+=full.dump();
        }
        serialized.push_back('}');
    });
    std::cout<<json{{"rows",rows.size()},{"extra",count},{"added_private_bytes",stored-prior},
        {"packed",packed},{"warm_snapshot_commit_delta",with_book-stored},{"province_json_bytes",serialized.size()},
        {"warm_finance_ms",refresh},{"repriced",accounts.work.priced},{"owner_index_ms",index},
        {"encode_ms",encode},{"checksum",checksum}}.dump()<<'\n';
    return 0;
}catch(const std::exception& e){std::cerr<<e.what()<<'\n';return 1;}
