#pragma once
#include <algorithm>
#include <array>
#include <atomic>
#include <condition_variable>
#include <cstddef>
#include <exception>
#include <functional>
#include <memory>
#include <mutex>
#include <thread>
#include <utility>
#include <vector>

// The advance thread takes lane 0. No Godot API, RNG or shared state mutations
// in jobs. Callers prepare independent ranges and merge them in index order.
namespace wc::sim_jobs {
struct Topology {
    unsigned physical = 0, logical = 0;
};
inline unsigned tier(unsigned cores) {
    return cores >= 8 ? 8 : cores >= 6 ? 6 : cores >= 4 ? 4 : cores >= 2 ? 2 : 1;
}
inline Topology cpu;
class Pool {
    // Each lane owns a contiguous range of tiles. After draining its own
    // queue a worker steals from the others, one tile at a time. Queue bounds
    // are immutable between the generation and completion barriers.
    struct alignas(64) Lane {
        std::atomic<size_t> head{0};
        size_t end = 0;
        size_t tiles = 0, steals = 0;
    };
    std::array<Lane,8> queues{};
    std::mutex gate, submission;
    std::condition_variable wake, complete;
    bool stopping = false;
    size_t generation = 0, pending = 0, count = 0, grain = 1;
    unsigned width;
    std::exception_ptr failure;
    std::function<void(size_t,size_t)> work;
    std::vector<std::thread> helpers;
    static inline thread_local bool inside = false;

    void run(unsigned id) noexcept {
        inside = true;
        try {
            for (unsigned offset=0; offset<width; ++offset) {
                auto& q = queues[(id+offset)%width];
                for (;;) {
                    const size_t tile = q.head.fetch_add(1,std::memory_order_relaxed);
                    if (tile >= q.end) break;
                    const size_t first = tile*grain;
                    work(first, first+std::min(count-first,grain));
                    ++queues[id].tiles;
                    if(offset) ++queues[id].steals;
                }
            }
        } catch (...) {
            std::lock_guard lock(gate);
            if(!failure) failure=std::current_exception();
        }
        inside = false;
    }
    void worker(unsigned id) {
        size_t seen=0;
        std::unique_lock lock(gate);
        for (;;) {
            wake.wait(lock,[&]{return stopping || generation!=seen;});
            if(stopping) return;
            seen=generation;
            lock.unlock();
            run(id);
            lock.lock();
            if(--pending==0) complete.notify_one();
        }
    }
    void stop() {
        { std::lock_guard lock(gate); stopping=true; }
        wake.notify_all();
        for(auto& t:helpers) if(t.joinable()) t.join();
    }
public:
    explicit Pool(unsigned lanes):width(tier(lanes)) {
        try {
            helpers.reserve(width-1);
            for(unsigned id=1; id<width; ++id) helpers.emplace_back([this,id]{worker(id);});
        } catch (...) {stop();throw;}
    }
    ~Pool(){stop();}
    unsigned size() const {return width;}
    // Counters are read only while idle, after the last completion barrier.
    std::pair<size_t,size_t> totals() const {
        size_t tasks=0,stolen=0;
        for(const auto& lane:queues){tasks+=lane.tiles;stolen+=lane.steals;}
        return {tasks,stolen};
    }
    template<class F> void each(size_t n,size_t chunk,F&& fn) {
        if(width==1 || n<=chunk || inside){
            for(size_t i=0;i<n;){const auto end=i+std::min(chunk,n-i);fn(i,end);i=end;}
            return;
        }
        std::lock_guard submit(submission);
        const size_t tiles=1+(n-1)/chunk;
        {
            std::lock_guard lock(gate);
            work=[&fn](size_t a,size_t b){fn(a,b);};
            grain=chunk; count=n; pending=helpers.size(); failure=nullptr;
            for(unsigned i=0;i<width;++i) {
                queues[i].head.store(tiles*i/width,std::memory_order_relaxed);
                queues[i].end=tiles*(i+1)/width;
            }
            ++generation;
        }
        wake.notify_all();
        run(0);
        std::unique_lock lock(gate);
        complete.wait(lock,[&]{return pending==0;});
        work=nullptr;
        if(failure) std::rethrow_exception(failure);
    }
};
// Startup and teardown are both outside any active advance. No background
// workers are started in standalone tools unless explicitly requested.
inline std::unique_ptr<Pool> pool;
inline unsigned lanes(){return pool?pool->size():1;}
inline void start(Topology detected,unsigned requested=0) {
    cpu=detected;
    const unsigned limit=detected.physical?detected.physical:detected.logical;
    unsigned n=tier(requested?std::min(requested,limit):limit);
    pool.reset();
    while(n>1){
        try {pool=std::make_unique<Pool>(n);return;}
        catch (const std::system_error&) {n=tier(n-1);}
    }
}
inline void shutdown(){pool.reset();}
template<class F> inline void parallel_for(size_t count,size_t grain,F&& f) {
    if(!count)return;
    grain=std::max<size_t>(1,grain);
    if(pool)pool->each(count,grain,std::forward<F>(f));
    else for(size_t i=0;i<count;){const auto end=i+std::min(count-i,grain);f(i,end);i=end;}
}
} // namespace wc::sim_jobs
