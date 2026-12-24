// merged SHAPES HOLES FROM WIDTH.. < lines of "id pieces holes"
// Strict lower bounds on the locks that dig the first HOLES holes, from relaxed layers of merged boards.
// For each width, raises the target from FROM until a relaxed path meets it. See THEORY.md.
#include "rules.hpp"
#include <array>
#include <chrono>
#include <omp.h>
using W = uint64_t;
constexpr W BOARD = (1ull << 60) - 1, ROWM = 1023;
// r: cells left by digging pieces, always a subset of m. Merging keeps them equal while the width allows.
// lo, hi: bounds on the cells in each of the six rows, four bits a row.
struct Node { W m, p, r; uint32_t lo, hi; int16_t c; uint8_t d, h, e; };
inline bool keep = true, three = true;
int inline pop(W x) { return __builtin_popcountll(x); }
// All final places a piece could have on some board containing `s` (rows from the garbage row up).
// With `exact` the board is fully known, so only the first kick that fits is taken.
template <class F> void places(U s, int p, bool exact, F out) {
    constexpr int TOP = 9;  // rows 0..6 can hold cells, 7 and up are always free
    bool seen[4][14][24] = {};
    struct Q { int8_t y, x, r; } q[4 * 14 * 24];
    int end = 0;
    auto add = [&](int y, int x, int r) {
        if (y > TOP) y = TOP;
        bool& v = seen[r][x + 3][y + 4];
        if (!v) v = true, q[end++] = {int8_t(y), int8_t(x), int8_t(r)};
    };
    for (int r = 0; r < 4; r++) for (int x = -pose[p][r].left; x + pose[p][r].right < 10; x++) add(TOP, x, r);
    bool done[4][10][7] = {};
    for (int i = 0; i < end; i++) {
        int y = q[i].y, x = q[i].x, r = q[i].r;
        const Pose& a = pose[p][r];
        int b = y + a.low;
        if (b <= 6) {
            U cells = a.m << (x + a.left);
            int first = r;  // turned pieces with the same footprint count once
            for (int k = 0; k < r; k++) if (pose[p][k].m == a.m) { first = k; break; }
            bool& old = done[first][x + a.left][b];
            if (!old) old = true, out(cells, b);
        }
        if (clear_at(s, p, y - 1, x, r)) add(y - 1, x, r);
        for (int d : {-1, 1}) if (clear_at(s, p, y, x + d, r)) add(y, x + d, r);
        for (int j = 0; j < 3; j++) for (int k = 0; k < a.kn[j]; k++) {
            int r1 = (r + (j == 0 ? 1 : j == 1 ? 3 : 2)) % 4, y1 = y + a.ky[j][k], x1 = x + a.kx[j][k];
            if (clear_at(s, p, y1, x1, r1)) { add(y1, x1, r1); if (exact) break; }
        }
    }
}
// Drops what no board can satisfy. False if nothing is left.
bool tighten(Node& z) {
    int lo[6], hi[6];
    for (int y = 0; y < 6; y++) lo[y] = z.lo >> (4 * y) & 15, hi[y] = z.hi >> (4 * y) & 15;
    for (;;) {
        bool same = true;
        auto up = [&](int& a, int v) { if (v > a) a = v, same = false; };
        auto down = [&](int& a, int v) { if (v < a) a = v, same = false; };
        int sl = 0, sh = 0;
        if (z.m & ~z.p) return false;
        for (int y = 0; y < 6; y++) {
            const W m = z.m >> (10 * y) & ROWM, p = z.p >> (10 * y) & ROWM;
            up(lo[y], pop(m)), down(hi[y], std::min(pop(p), 9));
            if (lo[y] > hi[y]) return false;
            if (hi[y] == pop(m) && p != m) z.p &= ~((p ^ m) << (10 * y)), same = false;
            else if (lo[y] == pop(p) && p != m) z.m |= p << (10 * y), same = false;
            sl += lo[y], sh += hi[y];
        }
        if (z.c < sl || (!z.e && z.c > sh)) return false;
        if (z.e && z.c == sl) z.e = 0, same = false;
        for (int y = 0; y < 6; y++) {
            down(hi[y], z.c - sl + lo[y]);
            if (!z.e) up(lo[y], z.c - sh + hi[y]);
            if (lo[y] > hi[y]) return false;
        }
        if (same) break;
    }
    z.lo = z.hi = 0;
    for (int y = 0; y < 6; y++) z.lo |= uint32_t(lo[y]) << (4 * y), z.hi |= uint32_t(hi[y]) << (4 * y);
    return true;
}
template <class F> void kids(const Node& a, int piece, int hold, int hole, F out) {
    const W g = ROWM & ~(1ull << hole);
    const U S = U(a.m) << 10 | g, MAY = U(a.p) << 10 | g;
    auto finish = [&](W m, W p, W r, uint32_t lo, uint32_t hi, int c, int e, bool dig, W gone_rows) {
        // gone_rows: visible rows that clear now, as a six-bit set.
        for (int y = 5; y >= 0; y--) if (gone_rows >> y & 1) {
            W low = (1ull << (10 * y)) - 1;
            m = (m & low) | (m >> (10 * y + 10) << (10 * y));
            p = (p & low) | (p >> (10 * y + 10) << (10 * y));
            r = (r & low) | (r >> (10 * y + 10) << (10 * y));
            const uint32_t few = (1u << (4 * y)) - 1;
            lo = (lo & few) | (lo >> (4 * y + 4) << (4 * y));
            hi = (hi & few) | (hi >> (4 * y + 4) << (4 * y));
            if (e) hi |= 9u << 20;
            if (e) p |= ROWM << 50;
            c -= 10;
        }
        Node z{m, p, r, lo, hi, int16_t(c), uint8_t(a.d + dig), uint8_t(hold), uint8_t(e)};
        if (c >= 0 && tighten(z)) out(z);
    };
    auto hidden = [&](W m, W p, W r, uint32_t lo, uint32_t hi, int c, bool dig, W gone, int most) {
        // Rows above the sixth may clear too, at most one per row the piece has there.
        for (int k = 0; k <= most && c - 10 * k >= 0; k++) finish(m, p, r, lo, hi, c - 10 * k, 1, dig, gone);
    };
    places(S, piece, a.m == a.p && !a.e, [&](U cells, int b) {
        const bool dig = b == 0;
        const U at = cells << (10 * b);
        const W seen = W(at >> 10) & BOARD;
        const int above = pop(W(at >> 70));
        W must = 0;
        if (!dig) {
            U under = (at >> 10) & ~at;
            U hit = under & MAY;
            bool cloud = a.e && (at >> 80);
            if (!hit && !cloud) return;
            if (!cloud && pop(W(hit)) + pop(W(hit >> 64)) == 1 && !(hit & S)) must = W(hit >> 10);
        }
        W m = a.m | seen | must, p = a.p | seen, r = keep ? dig ? a.r | seen : a.r : 0;
        int c = a.c + (dig ? 3 : 4), e = a.e || above, rows_above = 0;
        for (int y = 7; y < 12; y++) rows_above += ((at >> (10 * y)) & FULL) != 0;
        W sure = 0, maybe = 0;
        int rl[6], rh[6];
        for (int y = 0; y < 6; y++) {
            // A supporting cell learned from `must` needs no count of its own: tighten() sees it.
            const int k = pop(seen >> (10 * y) & ROWM);
            rl[y] = (a.lo >> (4 * y) & 15) + k, rh[y] = std::min(10, int(a.hi >> (4 * y) & 15) + k);
            if (rl[y] > 10) return;
            if (!k) continue;
            const bool room = rh[y] == 10 && (p >> (10 * y) & ROWM) == ROWM;
            if ((m >> (10 * y) & ROWM) == ROWM || rl[y] == 10) { if (!room) return; sure |= 1ull << y; }
            else if (room) maybe |= 1ull << y;
        }
        for (W sub = maybe;; sub = (sub - 1) & maybe) {
            W m1 = m;
            for (int y = 0; y < 6; y++) if (sub >> y & 1) m1 |= ROWM << (10 * y);
            uint32_t lo = 0, hi = 0;
            for (int y = 0; y < 6; y++) lo |= uint32_t(rl[y]) << (4 * y), hi |= uint32_t(std::min(rh[y], 9)) << (4 * y);
            // Cells known to be there may not exceed the count.
            if (pop(m1) <= c) {
                if (rows_above) hidden(m1, p, r, lo, hi, c, dig, sure | sub, rows_above);
                else finish(m1, p, r, lo, hi, c, e, dig, sure | sub);
            }
            if (!sub) break;
        }
    });
    // Resting entirely above the sixth row.
    if (a.e || a.p >> 50) hidden(a.m, a.p, a.r, a.lo, a.hi, a.c + 4, false, 0, 4);
}
// The three-row model of #19 run backwards: the fewest loose cells with which leftovers `s` (low three
// rows, after dig d) can still finish by lock T. Clearing a row spends 10 minus its leftovers, a setup
// brings 4, a dig brings none and adds its own leftovers.
struct Later {
    const std::vector<int>&u, &holes; int D, T;
    std::unordered_map<uint64_t, uint8_t> memo;
    static std::vector<uint32_t> shape[10][7];
    static void init() {
        for (int p = 0; p < 7; p++) for (int r = 0; r < 4; r++) {
            bool twin = false; for (int k = 0; k < r; k++) twin |= pose[p][k].m == pose[p][r].m;
            if (!twin) for (int x = 0; x + pose[p][r].right - pose[p][r].left < 10; x++) {
                U m = pose[p][r].m << x;
                if (pop(W(m & FULL)) == 1) shape[__builtin_ctz(unsigned(m & FULL))][p].push_back(uint32_t(m >> 10));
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
struct Run {
    std::vector<int> u, holes;
    int D, T;
    size_t width;
    std::vector<std::vector<std::array<uint8_t, 7>>> need;  // need[t][n][h]: fewest further locks with n non-O pieces
    void supply() {
        // need[t][n][h] by working backwards over the two choices.
        need.assign(T + 2, std::vector<std::array<uint8_t, 7>>(D + 1));
        for (int t = T + 1; t >= 0; t--) for (int n = 0; n <= D; n++) for (int h = 0; h < 7; h++) {
            int v = n ? 99 : 0;
            if (n && t <= T) {
                int c = u[t + 1];
                v = 1 + std::min<int>(need[t + 1][std::max(0, n - (h != 3))][c], need[t + 1][std::max(0, n - (c != 3))][h]);
            }
            need[t][n][h] = std::min(v, 99);
        }
    }
    static bool less(const Node& a, const Node& b) {
        auto k = [](const Node& z) { return std::make_tuple(z.d, z.c, z.h, z.r); };
        if (k(a) != k(b)) return k(a) < k(b);
        if (a.lo != b.lo) return a.lo < b.lo;
        if (a.hi != b.hi) return a.hi < b.hi;
        for (int y = 0; y < 6; y++) {
            W i = a.m >> (10 * y) & ROWM, j = b.m >> (10 * y) & ROWM;
            if (i != j) return i < j;
            i = a.p >> (10 * y) & ROWM, j = b.p >> (10 * y) & ROWM;
            if (i != j) return i < j;
        }
        return a.e < b.e;
    }
    static bool same(const Node& a, const Node& b) { return a.d == b.d && a.c == b.c && a.h == b.h; }
    static int gap(uint32_t a, uint32_t b) { int n = 0; for (int y = 0; y < 24; y += 4) n += abs(int(a >> y & 15) - int(b >> y & 15)); return n; }
    static int loss(const Node& a, const Node& b) { return 3 * gap(std::min(a.lo, b.lo), std::max(a.lo, b.lo)) + 3 * gap(a.hi, b.hi) + pop(a.m ^ b.m) + pop(a.p ^ b.p) + 6 * (a.e != b.e) + (a.r != b.r ? 200 + 10 * pop(a.r ^ b.r) : 0); }
    void squeeze(std::vector<Node>& v) {
        while (v.size() > width) {
            // Merge disjoint neighbours in sorted order, those that forget least first.
            std::vector<int> cost(v.size(), 1000), hist(1001);
            for (size_t i = 0; i + 1 < v.size(); i++) if (same(v[i], v[i + 1])) cost[i] = loss(v[i], v[i + 1]), hist[cost[i]]++;
            long want = v.size() - width, cut = 0, sum = 0;
            while (cut < 999 && sum + hist[cut] < want) sum += hist[cut++];
            if (cut >= 999) { if (!sum) return; }
            long left = want; size_t n = 0;
            for (size_t i = 0; i < v.size(); i++) {
                if (left > 0 && cost[i] <= cut && cost[i] < 1000) {
                    Node z = v[i]; const Node& o = v[i + 1];
                    z.m &= o.m, z.p |= o.p, z.e |= o.e, z.r &= o.r;
                    uint32_t lo = 0, hi = 0;
                    for (int y = 0; y < 24; y += 4) lo |= std::min(z.lo >> y & 15, o.lo >> y & 15) << y, hi |= std::max(z.hi >> y & 15, o.hi >> y & 15) << y;
                    z.lo = lo, z.hi = hi;
                    v[n++] = z, i++, left--;
                } else v[n++] = v[i];
            }
            v.resize(n);
            std::sort(v.begin(), v.end(), less);
            v.erase(std::unique(v.begin(), v.end(), [](const Node& a, const Node& b) { return !less(a, b) && !less(b, a); }), v.end());
        }
    }
    size_t peak = 0;
    bool merged = false;
    // True if a relaxed path digs D holes within T locks.
    bool meets() {
        supply(); peak = 0; merged = false;
        std::vector<Later> later(omp_get_max_threads(), Later{u, holes, D, T, {}});
        std::vector<Node> layer{{0, 0, 0, 0, 0, 0, 0, uint8_t(u[0]), 0}};
        for (int t = 0; t < T; t++) {
            std::vector<Node> next;
            bool hit = false;
            #pragma omp parallel
            {
                std::vector<Node> mine;
                size_t limit = 4000000;
                Later& ask = later[omp_get_thread_num()];
                #pragma omp for schedule(dynamic, 256) nowait
                for (size_t i = 0; i < layer.size(); i++) {
                    if (hit) continue;
                    const Node& a = layer[i];
                    for (int k = 0; k < 2; k++) {
                        int piece = k ? u[t + 1] : a.h, hold = k ? a.h : u[t + 1];
                        if (k && piece == hold) break;
                        kids(a, piece, hold, holes[a.d], [&](const Node& z) {
                            if (z.d == D) { hit = true; return; }
                            if (t + 1 + need[t + 1][D - z.d][z.h] > T) return;
                            uint32_t low = z.r & ((1u << 30) - 1);
                            if (three && z.c - __builtin_popcount(low) < ask.loose(z.d, low, z.h, t + 1)) return;
                            mine.push_back(z);
                        });
                    }
                    if (mine.size() > limit) {
                        std::sort(mine.begin(), mine.end(), less);
                        mine.erase(std::unique(mine.begin(), mine.end(), [](const Node& a, const Node& b) { return !less(a, b) && !less(b, a); }), mine.end());
                        limit = std::max(limit, 2 * mine.size());
                    }
                }
                std::sort(mine.begin(), mine.end(), less);
                mine.erase(std::unique(mine.begin(), mine.end(), [](const Node& a, const Node& b) { return !less(a, b) && !less(b, a); }), mine.end());
                #pragma omp critical
                { size_t n = next.size(); next.insert(next.end(), mine.begin(), mine.end()); std::inplace_merge(next.begin(), next.begin() + n, next.end(), less); }
            }
            if (hit) return true;
            next.erase(std::unique(next.begin(), next.end(), [](const Node& a, const Node& b) { return !less(a, b) && !less(b, a); }), next.end());
            peak = std::max(peak, next.size());
            if (next.size() > width) merged = true, squeeze(next);
            if (getenv("VERBOSE")) {
                double m = 0, p = 0; for (auto& z : next) m += pop(z.m), p += pop(z.p);
                size_t kinds = 0; for (size_t i = 0; i < next.size(); i++) kinds += !i || !same(next[i], next[i - 1]) || next[i].r != next[i - 1].r;
                fprintf(stderr, "  T %d t %d nodes %zu kinds %zu sure %.1f maybe %.1f\n", T, t + 1, next.size(), kinds, m / next.size(), p / next.size());
            }
            layer.swap(next);
            if (layer.empty()) return false;
        }
        return false;
    }
};
int main(int c, char** v) {
    load_shapes(v[1]);
    keep = !getenv("PLAIN"), three = !getenv("PLAIN") && !getenv("ALONE");
    Later::init();
    std::string id, src, word;
    while (std::cin >> id >> src >> word) for (int i = 4; i < c; i++) {
        auto clock = std::chrono::steady_clock::now();
        Run r; r.D = atoi(v[2]); r.width = atoll(v[i]);
        for (char p : src) r.u.push_back(std::string("IJLOSTZ").find(p));
        for (char h : word) r.holes.push_back(h - '0');
        r.T = std::max(atoi(v[3]), r.D);
        while (!r.meets()) {
            // Each refuted target is a proof on its own, so a stopped run can resume from here.
            fprintf(stderr, "%s,%d,%s,refuted %d,%.0f\n", id.c_str(), r.D, v[i], r.T, std::chrono::duration<double>(std::chrono::steady_clock::now() - clock).count());
            r.T++;
        }
        printf("%s,%d,%s,%d,%zu,%d,%.1f\n", id.c_str(), r.D, v[i], r.T, r.peak, r.merged, std::chrono::duration<double>(std::chrono::steady_clock::now() - clock).count());
        fflush(stdout);
    }
}
