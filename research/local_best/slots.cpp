// slots SHAPES < "holes pile(5 rows) TAPE Q"      TAPE is Hold, Current, Next-5, Q the pieces that may come next.
// One lock that clears nothing brings a new hole. Then the old holes and the new one in as many locks plus one, at most one of
// them (P) not digging, after j digs. Best value for every set of allowed j. The new hole and the next piece are seen before the
// first answer, the piece after that one lock later. My own rules and search; the question is Astra 2's (#161).
#include "rules.hpp"
#include <map>
#include <functional>
std::vector<int> hole; std::vector<int> seq;
std::vector<U> digs[10][7];  // every shape over a hole, on the garbage row and up
void shapes() {
    for (int p = 0; p < 7; p++) for (int r = 0; r < 4; r++) for (int x = 0; x + pose[p][r].right - pose[p][r].left < 10; x++) {
        const U m = pose[p][r].m << x;
        if (__builtin_popcountll(uint64_t(m & FULL)) == 1) digs[__builtin_ctzll(uint64_t(m & FULL))][p].push_back(m);
    }
}
template <class F> void moves(U v, int hold, int t, int d, F out, bool only = false) {
    const U s = v << 10 | (FULL & ~(ONE << hole[d]));
    for (int k = 0; k < 2; k++) {
        const int piece = k ? seq[t + 1] : hold, rest = k ? hold : seq[t + 1];
        if (k && piece == hold) break;
        if (only) {  // geometry first: without a shape that fits there is no way in to look for
            bool fits = false; for (U m : digs[hole[d]][piece]) fits |= !(m & s);
            if (!fits) continue;
        }
        locks(s, piece, [&](U cells, int b) {
            if (only && b) return;
            int high = 0; for (U c = cells; c; c >>= 10) high++;
            if (b + high > 10) return;  // nine ordinary rows
            const U all = s | cells << (10 * b);
            out(drop_full(all) >> 10, rest, b == 0, drop_full(all) != all && b != 0);
        });
    }
}
// Bit 0: without P. Bit j + 1: with P after j digs. `went` is where P already was, -1 before.
struct Key { uint64_t a, b; bool operator==(const Key& o) const { return a == o.a && b == o.b; } };
struct Hash { size_t operator()(const Key& k) const { uint64_t x = k.a * 0x9E3779B97F4A7C15ull ^ (k.b + 0x632BE59BD9B4E019ull) * 0xD6E8FEB86659FD93ull; return x ^ x >> 29; } };
std::unordered_map<Key, int, Hash> memo;  // for one new hole and one pair of pieces
int routes(U v, int hold, int t, int d, int went) {
    if (d == int(hole.size())) return went < 0 ? 1 : 2 << went;
    const Key key{uint64_t(v), uint64_t(v >> 64) | uint64_t(hold) << 40 | uint64_t(t) << 44 | uint64_t(went + 1) << 48};
    if (auto it = memo.find(key); it != memo.end()) return it->second;
    int got = 0;
    moves(v, hold, t, d, [&](U n, int h, bool dig, bool) {
        if (dig) got |= routes(n, h, t + 1, d + 1, went);
        else if (went < 0) got |= routes(n, h, t + 1, d, d);
    }, went >= 0);
    return memo[key] = got;
}
int main(int, char** a) {
    load_shapes(a[1]), shapes();
    const std::string P = "IJLOSTZ"; std::string holes, tape, q; int row[5];
    while (std::cin >> holes) {
        for (int& r : row) std::cin >> r;
        std::cin >> tape >> q;
        const int g = holes.size(), menus = 1 << (g + 1);
        const bool two = g == 5;  // the piece after the next one matters
        std::vector<int> old, base; for (char c : holes) old.push_back(c - '0'); for (char c : tape) base.push_back(P.find(c));
        U start = 0; for (int i = 4; i >= 0; i--) start = start << 10 | U(row[i]);
        std::vector<int> best(menus); std::vector<std::vector<int>> each; std::map<std::pair<uint64_t, std::pair<uint64_t, int>>, int> seen;
        hole = old, seq = base; int den = 0, triggers = 0;
        struct A { U v; int h; }; std::vector<A> firsts;
        moves(start, seq[0], 0, 0, [&](U n, int h, bool dig, bool clears) {
            if (dig || clears || seen[{uint64_t(n), {uint64_t(n >> 64), h}}]++) return;
            firsts.push_back({n, h});
        });
        for (auto& f : firsts) {
            std::vector<int> v(menus); triggers++; den = 0;
            for (int x = 0; x < 10; x++) if (x != old.back()) for (char c : q) {
                const int w = x == 0 || x == 9 ? 1 : 2;
                std::string rs = two ? q : std::string(1, c); if (two) rs.erase(rs.find(c), 1);
                den += w * int(rs.size());
                hole = old, hole.push_back(x);
                std::vector<int> top(menus);
                seq = base, seq.push_back(P.find(c)), seq.push_back(0);
                std::map<std::pair<uint64_t, std::pair<uint64_t, int>>, std::vector<int>> had;
                for (char& r : rs) {
                    seq[8] = P.find(r), memo.clear();
                    moves(f.v, f.h, 1, 0, [&](U n, int h, bool dig, bool) {
                        auto& m = had[{uint64_t(n), {uint64_t(n >> 64), h * 2 + dig}}];
                        if (m.size() < size_t(&r - &rs[0]) + 1) m.push_back(routes(n, h, 2, dig, dig ? -1 : 0));
                    });
                }
                for (auto& [k, m] : had) {
                    for (int J = 0; J < menus; J++) { int s = 0; for (int y : m) s += (y & (1 | J << 1)) != 0; top[J] = std::max(top[J], s); }
                }
                for (int J = 0; J < menus; J++) v[J] += w * top[J];
            }
            for (int J = 0; J < menus; J++) best[J] = std::max(best[J], v[J]);
        }
        printf("%s %s first locks %d of %d\n by set:", holes.c_str(), tape.c_str(), triggers, den);
        for (int x : best) printf(" %d", x);
        printf("\n by size:");
        for (int k = 0; k <= g + 1; k++) { int t = 0; for (int J = 0; J < menus; J++) if (__builtin_popcount(J) == k) t = std::max(t, best[J]); printf(" %d", t); }
        printf("\n"); fflush(stdout);
    }
}
