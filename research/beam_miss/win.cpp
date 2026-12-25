// exact SHAPES HOLES LIMIT < lines of "id pieces holes found"
// Is there any play that digs the first HOLES holes in fewer locks than `found`? Whole boards, real
// moves, nothing merged: "no" proves `found` is the fewest. Boards over eleven rows are left out.
// Prints id,holes,found,fewest (0 if more than LIMIT boards were needed),most boards in one layer,seconds
#include "rules.hpp"
#include <chrono>
#include <array>
#include <omp.h>
struct Later {
    const std::vector<int>&u, &holes; int D, T;
    std::unordered_map<uint64_t, uint8_t> memo;
    static std::vector<uint32_t> shape[10][7];
    static void init() {
        for (int p = 0; p < 7; p++) for (int r = 0; r < 4; r++) {
            bool twin = false; for (int k = 0; k < r; k++) twin |= pose[p][k].m == pose[p][r].m;
            if (!twin) for (int x = 0; x + pose[p][r].right - pose[p][r].left < 10; x++) {
                U m = pose[p][r].m << x;
                if (__builtin_popcountll(uint64_t(m & FULL)) == 1) shape[__builtin_ctz(unsigned(m & FULL))][p].push_back(uint32_t(m >> 10));
            }
        }
    }
    int loose(int d, uint32_t s, int h, int t) {
        if (d >= D) return 0;
        if (t + D - d > T) return 255;
        uint64_t key = s | uint64_t(d) << 30 | uint64_t(h) << 37 | uint64_t(t) << 40;
        auto it = memo.find(key);
        if (it != memo.end()) return it->second;
        int best = 255;
        for (int k = 0; k < (h == u[t + 1] ? 1 : 2); k++) {
            int piece = k ? u[t + 1] : h, rest = k ? h : u[t + 1];
            for (uint32_t x : shape[holes[d]][piece]) if (!(x & s)) best = std::min(best, loose(d + 1, s | x, rest, t + 1));
            int v = loose(d, s, rest, t + 1);
            if (v < 255) best = std::min(best, std::max(0, v - 4));
        }
        if (best) for (int y = 0; y < 3; y++) if (s >> (10 * y)) {
            uint32_t low = (1u << (10 * y)) - 1, row = s >> (10 * y) & 1023;
            int v = loose(d, (s & low) | (s >> (10 * y + 10) << (10 * y)), h, t);
            if (v < 255) best = std::min(best, v + 10 - __builtin_popcount(row));
        }
        return memo[key] = std::min(best, 255);
    }
};
std::vector<uint32_t> Later::shape[10][7];
struct Node { uint64_t a, b; };  // board, with digs and Hold in the top bits of b
inline bool operator<(const Node& x, const Node& y) { return x.b != y.b ? x.b < y.b : x.a < y.a; }
inline bool operator==(const Node& x, const Node& y) { return x.a == y.a && x.b == y.b; }
std::vector<int> u, holes;
size_t most;
std::vector<std::vector<Node>> kept; bool keep = false;
bool prune = true;  // NOPRUNE=1 switches the three-row test off
// 1 if T locks are enough, 0 if not, -1 if it takes too many boards.
int within(int D, int T, size_t limit) {
    std::vector<std::vector<std::array<uint8_t, 7>>> need(T + 2, std::vector<std::array<uint8_t, 7>>(D + 1));
    for (int t = T + 1; t >= 0; t--) for (int n = 0; n <= D; n++) for (int h = 0; h < 7; h++) {
        int v = n ? 99 : 0;
        if (n && t <= T) v = 1 + std::min<int>(need[t + 1][std::max(0, n - (h != 3))][u[t + 1]], need[t + 1][std::max(0, n - (u[t + 1] != 3))][h]);
        need[t][n][h] = std::min(v, 99);
    }
    std::vector<Later> later(omp_get_max_threads(), Later{u, holes, D, T, {}});
    std::vector<Node> layer{{0, uint64_t(u[0]) << 56}};
    for (int t = 0; t < T; t++) {
        std::vector<Node> next;
        bool hit = false, full = false;
        #pragma omp parallel
        {
            std::vector<Node> mine;
            size_t cut = 1 << 20;
            Later& ask = later[omp_get_thread_num()];
            if (ask.memo.size() > 30000000) ask.memo.clear();
            auto tidy = [&] { std::sort(mine.begin(), mine.end()); mine.erase(std::unique(mine.begin(), mine.end()), mine.end()); };
            #pragma omp for schedule(dynamic, 64)
            for (size_t i = 0; i < layer.size(); i++) {
                if (hit || full) continue;
                const Node x = layer[i];
                const int d = x.b >> 59, h = x.b >> 56 & 7;
                const U s = (U(x.b & ((1ull << 56) - 1)) << 64 | x.a) << 10 | (FULL & ~(ONE << holes[d]));
                for (int k = 0; k < 2; k++) {
                    const int piece = k ? u[t + 1] : h, hold = k ? h : u[t + 1];
                    if (k && piece == hold) break;
                    if (t + 1 + need[t + 1][D - d - (piece != 3)][hold] > T) continue;
                    const bool must = t + 1 + need[t + 1][D - d][hold] > T;  // only a dig is in time
                    locks(s, piece, [&](U cells, int b) {
                        const bool dig = b == 0;
                        if (must && !dig) return;
                        int high = 0; for (U c = cells; c; c >>= 10) high++;
                        if (b + high > ROWS) return;
                        const U v = drop_full(s | cells << (10 * b)) >> 10;
                        const int e = d + dig;
                        if (e == D) { if (!keep) hit = true; return; }
                        const uint32_t low = uint32_t(uint64_t(v) & ((1u << 30) - 1));
                        const int loose = __builtin_popcountll(uint64_t(v >> 30)) + __builtin_popcountll(uint64_t(v >> 94));
                        if (prune && loose < ask.loose(e, low, hold, t + 1)) return;
                        mine.push_back({uint64_t(v), uint64_t(v >> 64) | uint64_t(hold) << 56 | uint64_t(e) << 59});
                    });
                }
                if (mine.size() > cut) { tidy(); cut = std::max(cut, 2 * mine.size()); if (mine.size() > limit) full = true; }
            }
            tidy();
            #pragma omp critical
            { size_t n = next.size(); next.insert(next.end(), mine.begin(), mine.end()); std::inplace_merge(next.begin(), next.begin() + n, next.end()); }
        }
        if (hit) return 1;
        if (full) return -1;
        next.erase(std::unique(next.begin(), next.end()), next.end());
        most = std::max(most, next.size());
        if (next.size() > limit) return -1;
        if (getenv("VERBOSE")) fprintf(stderr, "  T %d t %d boards %zu\n", T, t + 1, next.size());
        layer.swap(next);
        if (keep) kept.push_back(layer);
        if (layer.empty()) return 0;
    }
    return 0;
}

// Every board from which T locks in all are still enough, layer by layer.
void winners(const std::string& id, int D, int T, size_t limit) {
    keep = true; kept.clear();
    const int r = within(D, T, limit);
    if (r < 0) { printf("%s,-1\n", id.c_str()); return; }
    std::vector<std::vector<Node>> win(T + 1);
    for (int t = T - 1; t >= 1; t--) {
        const auto& layer = kept[t - 1];
        std::vector<char> ok(layer.size());
        #pragma omp parallel for schedule(dynamic, 64)
        for (size_t i = 0; i < layer.size(); i++) {
            const Node x = layer[i];
            const int d = x.b >> 59, h = x.b >> 56 & 7;
            const U s = (U(x.b & ((1ull << 56) - 1)) << 64 | x.a) << 10 | (FULL & ~(ONE << holes[d]));
            for (int k = 0; k < 2 && !ok[i]; k++) {
                const int piece = k ? u[t + 1] : h, hold = k ? h : u[t + 1];
                if (k && piece == hold) break;
                locks(s, piece, [&](U cells, int b) {
                    if (ok[i]) return;
                    const bool dig = b == 0; const int e = d + dig;
                    if (e == D) { ok[i] = 1; return; }
                    if (t == T - 1) return;
                    const U v = drop_full(s | cells << (10 * b)) >> 10;
                    const Node y{uint64_t(v), uint64_t(v >> 64) | uint64_t(hold) << 56 | uint64_t(e) << 59};
                    if (std::binary_search(win[t + 1].begin(), win[t + 1].end(), y)) ok[i] = 1;
                });
            }
        }
        for (size_t i = 0; i < layer.size(); i++) if (ok[i]) win[t].push_back(layer[i]);
        std::vector<Node>().swap(kept[t - 1]);
    }
    for (int t = 1; t < T; t++) for (auto& x : win[t])  // id,T,locks so far,board,rows above 60 cells,digs,Hold
        printf("%s,%d,%d,%llu,%d,%d,%c\n", id.c_str(), T, t, (unsigned long long)x.a, (x.a >> 60 || x.b << 8 >> 8 & ((1ull << 56) - 1)) ? 1 : 0, int(x.b >> 59), "IJLOSTZ"[x.b >> 56 & 7]);
}
int main(int c, char** v) {
    load_shapes(v[1]); Later::init();
    prune = !getenv("NOPRUNE");
    const int D = atoi(v[2]); std::string id, a, b; int found;
    while (std::cin >> id >> a >> b >> found) {
        auto clock = std::chrono::steady_clock::now();
        u.clear(), holes.clear(), most = 0;
        for (char p : a) u.push_back(std::string("IJLOSTZ").find(p));
        for (char h : b) holes.push_back(h - '0');
        if (getenv("WIN")) { winners(id, D, found, atoll(v[3])); fflush(stdout); continue; }
        if (getenv("CHECK")) {  // the play already found must survive the pruning
            printf("%s,%d,%d,%d\n", id.c_str(), D, found, within(D, found, atoll(v[3])));
            fflush(stdout);
            continue;
        }
        int best = found, r = 1;
        while (best > D && (r = within(D, best - 1, atoll(v[3]))) == 1) best--;
        printf("%s,%d,%d,%d,%zu,%.1f\n", id.c_str(), D, found, r < 0 ? 0 : best, most, std::chrono::duration<double>(std::chrono::steady_clock::now() - clock).count());
        fflush(stdout);
    }
}
