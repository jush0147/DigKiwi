// gap SHAPES SETUPS [DISTANCE_ONLY] < boards
// Every piece order and all 90 pairs of the next two holes, from each board given as a decimal mask of
// ordinary cells (row 0 lowest). For each rule change prints
//   board,mode,a,b, then for uniform orders and for the seven-bag: P(setups>=1),..,P(setups>=SETUPS+1).
// Modes: 0 real rules. The others delete cells of the first dig's leftover: 1 above the next hole,
// 2 the mirror column on the other side (placebo), 3 above the hole just dug.
#include "rules.hpp"
#include <map>
int K = 2;
int P;
int pow7[9];
struct Key { U n; int holes; bool operator==(const Key& o) const { return n == o.n && holes == o.holes; } };
struct Hash { size_t operator()(const Key& k) const {
    uint64_t a = uint64_t(k.n) ^ (uint64_t(k.n >> 64) * 0x9E3779B97F4A7C15ull) ^ (uint64_t(k.holes) << 56) ^ uint64_t(k.holes) * 0xC2B2AE3D27D4EB4Full;
    a ^= a >> 31; a *= 0xBF58476D1CE4E5B9ull; a ^= a >> 29; return a; } };
using Bits = std::vector<uint64_t>;
std::unordered_map<Key, Bits, Hash> memo[9];
int mode;
void merge(Bits& to, const Bits& from, int at, int len) {
    int w = at / 64, b = at % 64;
    for (size_t i = 0; i < from.size(); i++) {
        if (!from[i]) continue;
        to[w + i] |= from[i] << b;
        if (b && (from[i] >> (64 - b))) to[w + i + 1] |= from[i] >> (64 - b);
    }
    (void)len;
}
struct Tile { U m, above; };
std::vector<Tile> dig[10][7];
void tiles() {
    for (int p = 0; p < 7; p++) for (int r = 0; r < 4; r++) for (int x = 0; x + pose[p][r].right - pose[p][r].left < 10; x++) {
        U m = pose[p][r].m << x;
        if (__builtin_popcount(unsigned(m & FULL)) != 1) continue;
        U a = m;
        for (int i = 0; i < 4; i++) a |= a << (10 << i);
        dig[__builtin_ctz(unsigned(m & FULL))][p].push_back({m, a});
    }
}
U garbage(int h) { return FULL & ~(ONE << h); }
// Holes are coded 1 + column in base 11, next one in the lowest digit; 0 means none left.
const Bits& solve(U n, int holes, int l) {
    auto it = memo[l].find({n, holes});
    if (it != memo[l].end()) return it->second;
    Bits out(pow7[l] / 64 + 1);
    int h = holes % 11 - 1, rest = holes / 11, left = 0;
    for (int x = holes; x; x /= 11) left++;
    U s = n << 10 | garbage(h);
    for (int p = 0; p < 7; p++) {
        auto after = [&](U cells) {  // dig with these cells (hole cell included)
            U t = s | cells, gone = 0;
            if (t >> 110 >> 10) return;
            int next = rest % 11 - 1;
            if (mode && rest) {
                int c = mode == 1 ? next : mode == 2 ? 2 * h - next : h;
                if (c >= 0 && c < 10) for (int y = 1; y < ROWS; y++)
                    if (((t >> (10 * y)) & FULL) != FULL) gone |= cells & (ONE << (10 * y + c));
            }
            U v = (drop_full(t & ~gone)) >> 10;
            if (l == 1) { out[p / 64] |= 1ull << p; return; }
            merge(out, solve(v, rest, l - 1), p * pow7[l - 1], pow7[l - 1]);
        };
        if (l == left) {
            // Only digs can help. Try straight drops first, and the full move search if one is roofed.
            bool roofed = false;
            for (auto& t : dig[h][p]) {
                if (s & t.m) continue;
                if (s & t.above) { roofed = true; continue; }
                after(t.m);
                if (l == 1) break;
            }
            if (roofed && !(l == 1 && (out[0] >> p & 1)))
                locks(s, p, [&](U cells, int b) { if (b == 0) { U a = cells; for (int i = 0; i < 4; i++) a |= a << (10 << i); if (s & a) after(cells); } });
        } else {
            locks(s, p, [&](U cells, int b) {
                if (b == 0) { if (left > 1) after(cells); return; }  // finishing early is counted at a smaller l
                if (b + 3 >= ROWS) { U c = cells; int top = 0; while (c) c >>= 10, top++; if (b + top > ROWS) return; }
                U v = drop_full(s | cells << (10 * b)) >> 10;
                merge(out, solve(v, holes, l - 1), p * pow7[l - 1], pow7[l - 1]);
            });
        }
    }
    return memo[l].emplace(Key{n, holes}, std::move(out)).first->second;
}
int main(int c, char** v) {
    load_shapes(v[1]); tiles(); P = atoi(v[2]);
    pow7[0] = 1; for (int i = 1; i < 9; i++) pow7[i] = pow7[i - 1] * 7;
    const int L = K + P, N = pow7[L + 1];
    // Weight of an order under the seven-bag, averaged over the seven phases of the first piece.
    std::vector<double> bag(N);
    for (int u = 0; u < N; u++) for (int phase = 0; phase < 7; phase++) {
        // The unseen part of the current bag is uniform, so the first 7-phase pieces are distinct.
        double w = 1; int used = 0, left = 7 - phase, size = 7;
        for (int i = 0; i <= L; i++) {
            int p = u / pow7[L - i] % 7;
            if (!left) used = 0, left = 7, size = 7;
            if (used >> p & 1) { w = 0; break; }
            w /= size--; used |= 1 << p; left--;
        }
        bag[u] += w / 7;
    }
    if (c > 3) {  // three holes, empty board: how many legal first bags need 3 locks, and how many 4
        K = 3;
        for (int a = 0; a < 10; a++) for (int b = 0; b < 10; b++) for (int d = 0; d < 10; d++) if (a != b && b != d) {
            int count[2] = {}, bagged[7] = {0, 1, 2, 3, 4, 5, 6}, code = 1 + a + 11 * (1 + b) + 121 * (1 + d);
            do {
                if (bagged[0] + bagged[1] == 10 && (bagged[0] == 4 || bagged[0] == 6)) continue;  // S and Z first
                for (int l = 3, done = 0; l <= 4 && !done; l++) for (int pick = 0; pick < 1 << l && !done; pick++) {
                    int h = bagged[0], word = 0;
                    for (int i = 0; i < l; i++) { int t = bagged[i + 1]; if (pick >> i & 1) std::swap(t, h); word = word * 7 + h; h = t; }
                    if (solve(0, code, l)[word / 64] >> (word % 64) & 1) count[l - 3]++, done = 1;
                }
            } while (std::next_permutation(bagged, bagged + 7));
            printf("%d%d%d,%d,%d\n", a, b, d, count[0], count[1]);
        }
        return 0;
    }
    std::string line;
    while (std::getline(std::cin, line)) {
        U n = 0;
        for (char ch : line) if (isdigit(ch)) n = n * 10 + (ch - '0');
        for (mode = 0; mode < 4; mode++) {
            for (auto& m : memo) m.clear();
            for (int a = 0; a < 10; a++) for (int b = 0; b < 10; b++) if (a != b) {
                std::vector<double> miss(2 * (P + 1));
                std::vector<char> ok(N);
                for (int l = K; l <= L; l++) {
                    const Bits& w = solve(n, 1 + a + 11 * (1 + b), l);
                    for (int u = 0; u < N; u++) {
                        if (!ok[u]) {
                            int src[9]; for (int i = 0; i <= l; i++) src[i] = u / pow7[L - i] % 7;
                            for (int pick = 0; pick < 1 << l && !ok[u]; pick++) {
                                int h = src[0], word = 0;
                                for (int i = 0; i < l; i++) { int t = src[i + 1]; if (pick >> i & 1) std::swap(t, h); word = word * 7 + h; h = t; }
                                ok[u] = w[word / 64] >> (word % 64) & 1;
                            }
                        }
                        if (!ok[u]) miss[l - K] += 1. / N, miss[P + 1 + l - K] += bag[u];
                    }
                }
                printf("%s,%d,%d,%d", line.c_str(), mode, a, b);
                for (double x : miss) printf(",%.6f", x);
                puts("");
            }
            size_t z = 0; for (auto& m : memo) z += m.size();
            fprintf(stderr, "%s mode %d states %zu\n", line.c_str(), mode, z);
        }
        fflush(stdout);
    }
}
