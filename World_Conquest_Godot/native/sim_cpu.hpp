#pragma once
#include "sim_jobs.hpp"
#include <bit>
#if defined(_WIN32)
#ifndef NOMINMAX
#define NOMINMAX
#endif
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#include <windows.h>
#endif

namespace wc::sim_jobs {
inline Topology detect() {
    Topology result{0,std::max(1u,std::thread::hardware_concurrency())};
#if defined(_WIN32)
    // Count physical cores available to this process, not SMT siblings.
    // The automatic budget never needs more than one processor group.
    DWORD_PTR allowed=0,system=0;
    WORD group=0;
    GROUP_AFFINITY affinity{};
    if(GetThreadGroupAffinity(GetCurrentThread(),&affinity))group=affinity.Group;
    if(!GetProcessAffinityMask(GetCurrentProcess(),&allowed,&system)||!allowed)
        allowed=affinity.Mask;
    if(allowed) result.logical=static_cast<unsigned>(std::popcount(allowed));
    DWORD bytes=0;
    GetLogicalProcessorInformationEx(RelationProcessorCore,nullptr,&bytes);
    if(bytes) {
        std::vector<unsigned char> data(bytes);
        auto records=reinterpret_cast<PSYSTEM_LOGICAL_PROCESSOR_INFORMATION_EX>(data.data());
        if(GetLogicalProcessorInformationEx(RelationProcessorCore,records,&bytes)) {
            for(DWORD off=0;off<bytes;) {
                const auto* row=reinterpret_cast<const SYSTEM_LOGICAL_PROCESSOR_INFORMATION_EX*>(data.data()+off);
                if(!row->Size || row->Size>bytes-off)break;
                if(row->Relationship==RelationProcessorCore) {
                    const auto& cores=row->Processor;
                    for(WORD j=0;j<cores.GroupCount;++j) {
                        auto mask=cores.GroupMask[j];
                        if(mask.Group==group && (!allowed || (mask.Mask&allowed))) {
                            ++result.physical;
                            break;
                        }
                    }
                }
                off+=row->Size;
            }
        }
    }
#endif
    return result;
}
} // namespace wc::sim_jobs
