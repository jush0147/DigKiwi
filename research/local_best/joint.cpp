// joint SHAPES PART PARTS < "game locked HOLD+CURRENT+NEXT holes BAG rows.."
// Dig six holes by lock 8 and seven by lock 10 on one path. Real moves, every order of the bag's four
// unrevealed pieces. For each first lock: F (second and third fixed), S (each sees what it would), R (told everything after it).
#include "rules.hpp"
#include <map>
#include <chrono>
struct Key { uint64_t a, b; bool operator==(const Key& o) const { return a == o.a && b == o.b; } };
struct Hash { size_t operator()(const Key& k) const { uint64_t x = k.a * 0x9E3779B97F4A7C15ull ^ (k.b + 0x632BE59BD9B4E019ull) * 0xD6E8FEB86659FD93ull; return x ^ x >> 29; } };
int seq[7], hole[7], word[24][4], same[24][5];
std::unordered_map<Key, std::pair<uint32_t, uint32_t>, Hash> memo[11];  // tried, reached
struct Mask { int s; uint32_t m; };
template <class F> void moves(U v, int hold, int t, int d, int come, F out) {  // out(board, hold, digs, piece, cells, row)
    const U s = v << 10 | (FULL & ~(ONE << hole[d]));
    const bool must = (d < 6 && t + 1 + (6 - d) > 8) || t + 1 + (7 - d) > 10;  // only a dig is in time
    for (int k = 0; k < 2; k++) {
        const int piece = k ? come : hold, rest = k ? hold : come;
        if (k && piece == hold) break;
        locks(s, piece, [&](U cells, int b) {
            const bool dig = b == 0;
            if (must && !dig) return;
            int high = 0; for (U c = cells; c; c >>= 10) high++;
            if (b + high > ROWS) return;
            out(drop_full(s | cells << (10 * b)) >> 10, rest, d + dig, piece, cells, b);
        });
    }
}
inline bool dead(int t, int d) { return (d < 6 && t + 6 - d > 8) || t + 7 - d > 10; }
// Which of the orders in w (all alike up to what lock t draws) can still make it?
uint32_t reach(U v, int hold, int t, int d, uint32_t w) {
    if (d == 7) return w;
    if (!w || dead(t, d)) return 0;
    const Key key{uint64_t(v), uint64_t(v >> 64) | uint64_t(hold) << 56 | uint64_t(d) << 59};
    auto& [tried, got] = memo[t][key];
    uint32_t todo = w & ~tried, won = 0;
    if (todo) {
        if (t < 6) moves(v, hold, t, d, seq[t + 1], [&](U n, int h, int e, int, U, int) { if (todo & ~won) won |= reach(n, h, t + 1, e, todo & ~won); });
        else for (int p = 0; p < 7; p++) {
            uint32_t g = 0; for (int i = 0; i < 24; i++) if (todo >> i & 1 && word[i][t - 6] == p) g |= 1u << i;
            if (!g) continue;
            uint32_t r = 0;
            moves(v, hold, t, d, p, [&](U n, int h, int e, int, U, int) { if (g & ~r) r |= reach(n, h, t + 1, e, g & ~r); });
            won |= r;
        }
        auto& slot = memo[t][key];
        slot.first |= todo, slot.second |= won;
        return slot.second & w;
    }
    return got & w;
}
int main(int c, char** v) {
    load_shapes(v[1]);
    const int part = atoi(v[2]), parts = atoi(v[3]);
    const std::string P = "IJLOSTZ";
    std::string game, locked, q, h, bag; int row[6], line = 0;
    while (std::cin >> game >> locked >> q >> h >> bag) {
        for (int& r : row) std::cin >> r;
        if (line++ % parts != part) continue;
        auto clock = std::chrono::steady_clock::now();
        for (auto& m : memo) m.clear();
        for (int i = 0; i < 7; i++) seq[i] = P.find(q[i]), hole[i] = h[i] - '0';
        std::sort(bag.begin(), bag.end());
        std::string b = bag; int n = 0;
        do { for (int i = 0; i < 4; i++) word[n][i] = P.find(b[i]); n++; } while (std::next_permutation(b.begin(), b.end()));
        assert(n == 24);
        std::map<int, uint32_t> one; std::map<int, uint32_t> two;  // orders by first reveal, by first two
        for (int i = 0; i < 24; i++) one[word[i][0]] |= 1u << i, two[word[i][0] * 7 + word[i][1]] |= 1u << i;
        U start = 0; for (int i = 5; i >= 0; i--) start = start << 10 | U(row[i]);
        const uint32_t ALL = (1u << 24) - 1;
        const uint32_t before = reach(start, seq[0], 0, 0, ALL);
        int bestF = 0, bestS = 0, bestR = 0, prefixes = 0, pairs = 0;
        std::string roots;
        if (before) moves(start, seq[0], 0, 0, seq[1], [&](U s1, int h1, int d1, int p1, U c1, int b1) {
            const uint32_t R = reach(s1, h1, 1, d1, ALL);
            if (!R) return;
            int F = 0; std::map<int, int> second;
            moves(s1, h1, 1, d1, seq[2], [&](U s2, int h2, int d2, int p2, U c2, int b2) {
                if (!reach(s2, h2, 2, d2, R)) return;
                std::map<int, int> third;
                moves(s2, h2, 2, d2, seq[3], [&](U s3, int h3, int d3, int p3, U c3, int b3) {
                    const uint32_t m = reach(s3, h3, 3, d3, ALL);
                    if (!m) return;
                    prefixes++, pairs += __builtin_popcount(m);
                    if (getenv("MASKS")) printf("# %c:%d:%llx %c:%d:%llx %c:%d:%llx %u\n", P[p1], b1, (unsigned long long)c1, P[p2], b2, (unsigned long long)c2, P[p3], b3, (unsigned long long)c3, m);
                    F = std::max(F, __builtin_popcount(m));
                    for (auto& [k, g] : two) third[k] = std::max(third[k], __builtin_popcount(m & g));
                });
                std::map<int, int> sum; for (auto& [k, x] : third) sum[k / 7] += x;
                for (auto& [k, x] : sum) second[k] = std::max(second[k], x);
            });
            int Sx = 0; for (auto& [k, x] : second) Sx += x;
            const int r = __builtin_popcount(R);
            bestF = std::max(bestF, F), bestS = std::max(bestS, Sx), bestR = std::max(bestR, r);
            char name[99]; int low = 99, col = 99; uint64_t cells = uint64_t(c1);
            (void)low; (void)col;
            snprintf(name, 99, ";%c:%d:%llx:%d:%d:%d", P[p1], b1, (unsigned long long)cells, F, Sx, r);
            roots += name;
        });
        printf("%s,%s,%d,%d,%d,%d,%d,%d,%.2f,%s\n", game.c_str(), locked.c_str(), bestF, bestS, bestR, __builtin_popcount(before), prefixes, pairs, std::chrono::duration<double>(std::chrono::steady_clock::now() - clock).count(), roots.c_str());
        fflush(stdout);
    }
}
