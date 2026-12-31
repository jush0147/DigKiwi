// The bounds of #377 and #378, written from their statements, against a relaxed game: any piece, order and place, no support needed, full rows clear.
//   relaxed all W R D           every board of R rows of width W and every hole sequence of length D
//   relaxed rand W R D N SEED   N random ones
//   relaxed file D N < boards   width 10; lines "row/row/... holes", bottom row first
// Each case is searched with one piece less than the bound (a success refutes it), then for the exact answer up to CAP extra pieces.
#include <algorithm>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <iostream>
#include <random>
#include <string>
#include <unordered_map>
#include <vector>
using namespace std; typedef uint32_t u32; typedef uint64_t u64;
int W, FULL; constexpr int TOP = 30; int CAP = 9; u64 LIMIT = 3000000;
struct Piece { int n; int m[4]; };
vector<Piece> any_, digs; // digs: layers above the hole, columns relative to it, stored shifted by 3
void shapes() {
    const char* s[7][4] = {{"1111"},{"11","11"},{"111","010"},{"110","011"},{"011","110"},{"111","100"},{"111","001"}};
    vector<vector<int>> seen;
    for (auto& t : s) { vector<pair<int,int>> c; for (int y = 0; y < 4 && t[y]; ++y) for (int x = 0; t[y][x]; ++x) if (t[y][x] == '1') c.push_back({y, x});
        for (int r = 0; r < 4; ++r) { int a = 9, b = 9; for (auto& q : c) { q = {q.second, -q.first}; a = min(a, q.first); } b = 99; for (auto& q : c) b = min(b, q.second);
            vector<int> m; for (auto& q : c) { int y = q.first - a; if ((int)m.size() <= y) m.resize(y + 1); m[y] |= 1 << (q.second - b); }
            if (find(seen.begin(), seen.end(), m) != seen.end()) continue; seen.push_back(m); Piece p{(int)m.size(), {}}; copy(m.begin(), m.end(), p.m); any_.push_back(p);
            if (__builtin_popcount(m[0]) == 1) { int k = __builtin_ctz(m[0]); Piece d{p.n - 1, {}}; for (int i = 1; i < p.n; ++i) d.m[i - 1] = m[i] << (3 - k); digs.push_back(d); } } }
}
int at(int m, int x) { m = x >= 3 ? m << (x - 3) : (m & ((1 << (3 - x)) - 1) ? -1 : m >> (3 - x)); return m < 0 || m > FULL ? 0 : m; }

// ---- bounds
int groups(const int* empty, u32 must, bool through) { // rows' empty cells; must rows; through: also connect by the other rows up to the highest must row
    if (!must) return 0; int hi = 31 - __builtin_clz(must), n = 0, seg[128], row[128], root[128];
    auto find = [&](int a) { while (root[a] != a) a = root[a] = root[root[a]]; return a; };
    for (int y = 0; y <= hi; ++y) if (through || must >> y & 1) for (int e = empty[y]; e;) { int low = e & -e, s = e & ~(e + low); e &= ~s; seg[n] = s; row[n] = y; root[n] = n; for (int k = 0; k < n; ++k) if (row[k] != y && seg[k] & s) root[find(k)] = find(n); ++n; }
    int total = 0; for (int g = 0; g < n; ++g) if (find(g) == g) { int cells = 0, most = 0, per[TOP + 8] = {}; for (int k = 0; k < n; ++k) if (find(k) == g && must >> row[k] & 1) { cells += __builtin_popcount(seg[k]); most = max(most, ++per[row[k]]); } total += max((cells + 3) / 4, most); }
    return total;
}
// rows only join the list upwards, and those already there still have to go, so the largest need on the way up counts too
int next_hole(const vector<int>& b, int h) { int e[TOP]; u32 m = 0; for (int y = 0; y < (int)b.size() && b[y] >> h & 1; ++y) { e[y] = FULL & ~b[y]; m |= 1u << y; } return groups(e, m, true); }

struct Plan { int e[TOP], D; const int* h; bool through; int best;
    void dig(int j, u32 gone, int cost) {
        if (cost >= best) return; if (j == D) { best = cost; return; }
        for (auto& s : digs) place(j, gone, cost, s);
    }
    void place(int j, u32 gone, int cost, const Piece& s) {
        int m[3]; for (int i = 0; i < s.n; ++i) if (!(m[i] = at(s.m[i], h[j]))) return;
        int y[3]; rec(j, gone, cost, s, m, y, 0);
    }
    void rec(int j, u32 gone, int cost, const Piece& s, const int* m, int* y, int k) {
        if (k == s.n) {
            int c = max(cost, groups(e, gone, through)); if (c >= best) return;
            for (int i = 0; i < k; ++i) e[y[i]] &= ~m[i]; dig(j + 1, gone, c); for (int i = 0; i < k; ++i) e[y[i]] |= m[i]; return; }
        for (int r = k ? y[k - 1] + 1 : 0; r < TOP; ++r) { if (gone >> r & 1) continue; if ((e[r] & m[k]) == m[k]) { y[k] = r; rec(j, gone, cost, s, m, y, k + 1); } gone |= 1u << r; cost = max(cost, groups(e, gone, through)); if (cost >= best) return; }
    }
};
int several(const vector<int>& b, const vector<int>& h, bool through) { Plan p; for (int y = 0; y < TOP; ++y) p.e[y] = FULL & ~(y < (int)b.size() ? b[y] : 0); p.D = h.size(); p.h = h.data(); p.through = through; p.best = 99; p.dig(0, 0, 0); return p.best; }

// ---- the relaxed game
struct Game { const vector<int>& h; int roof; u64 left; unordered_map<string, int> seen;
    bool go(vector<int>& b, int j, int extra) {           // can the remaining holes be dug with at most this many other pieces?
        if (j == (int)h.size()) return true; if (!left) return false; --left;
        int cells = 0; for (int y = 0; y < (int)b.size() && b[y] >> h[j] & 1; ++y) cells += W - __builtin_popcount(b[y]); if ((cells + 3) / 4 > extra) return false;
        string key((char*)b.data(), b.size() * 4); key.push_back(j); auto it = seen.find(key); if (it != seen.end() && it->second >= extra) return false;
        for (auto& s : digs) { bool ok = true; int m[3]; for (int k = 0; k < s.n && ok; ++k) { m[k] = at(s.m[k], h[j]); ok = m[k] && !(k < (int)b.size() && b[k] & m[k]); } if (ok) { auto n = put(b, m, s.n, 0); if (go(n, j + 1, extra)) return true; } }
        if (extra) for (int y = 0; y <= min((int)b.size(), roof); ++y) for (auto& p : any_) for (int x = 0; (p.m[0] << x) <= FULL; ++x) { bool ok = true; int m[4]; for (int k = 0; k < p.n && ok; ++k) { m[k] = p.m[k] << x; ok = m[k] <= FULL && !(y + k < (int)b.size() && b[y + k] & m[k]); } if (ok) { auto n = put(b, m, p.n, y); if (go(n, j, extra - 1)) return true; } }
        if (left) { int& v = seen.try_emplace(move(key), -1).first->second; v = max(v, extra); } return false;
    }
    static vector<int> put(const vector<int>& b, const int* m, int n, int y) { vector<int> r = b; if ((int)r.size() < y + n) r.resize(y + n); for (int k = 0; k < n; ++k) r[y + k] |= m[k]; r.erase(remove(r.begin(), r.end(), FULL), r.end()); while (r.size() && !r.back()) r.pop_back(); return r; }
};
struct Tally { u64 cases = 0, over = 0, wrong_over = 0, narrow_differs = 0, open = 0, solved = 0, tight = 0, sum = 0, same377 = 0; } t;
void show(const vector<int>& b, const vector<int>& h, int v, const char* what) { printf("%s: bound %d holes", what, v); for (int x : h) printf(" %d", x); puts(""); for (int y = b.size(); y--;) { for (int x = 0; x < W; ++x) putchar(b[y] >> x & 1 ? 'X' : '.'); puts(""); } fflush(stdout); }
void one(vector<int> b, const vector<int>& h, bool exact) {
    while (b.size() && !b.back()) b.pop_back(); for (int r : b) if (r == FULL) return; ++t.cases;
    int v = several(b, h, true), n = several(b, h, false);
    if (h.size() == 1) { int w = next_hole(b, h[0]); t.same377 += w == v; if (w > v) { show(b, h, w, "#377 above #378"); } }
    auto beat = [&](int k) { Game g{h, (int)b.size(), LIMIT, {}}; auto c = b; bool ok = g.go(c, 0, k); return ok ? 1 : g.left ? 0 : -1; };
    if (v) { int r = beat(v - 1); if (r == 1) { if (t.over++ < 5) show(b, h, v, "REFUTED"); } if (r < 0) { ++t.open; return; } }
    if (n > v) { ++t.narrow_differs; if (beat(n - 1) == 1 && t.wrong_over++ < 5) show(b, h, n, "without the rows between: REFUTED"); }
    if (exact) for (int k = v; k <= CAP; ++k) { int r = beat(k); if (r < 0) { ++t.open; break; } if (r) { ++t.solved; t.sum += k; t.tight += k == v; break; } }
}
int main(int c, char** a) {
    string mode = a[1]; if (getenv("LIMIT")) LIMIT = atoll(getenv("LIMIT")); bool exact = !getenv("ONLY");
    if (mode == "bound") { // bound D < boards: the bounds alone, a line per board
        W = 10; FULL = 1023; shapes(); int D = atoi(a[2]); string l; while (getline(cin, l)) { size_t p = l.find(' '); vector<int> b, h; string s = l.substr(0, p); if (s != "-") for (char* q = s.data(); *q;) { b.push_back(strtol(q, &q, 10)); if (*q) ++q; } for (char x : l.substr(p + 1)) if (isdigit(x) && (int)h.size() < D) h.push_back(x - '0'); while (b.size() && !b.back()) b.pop_back(); if ((int)h.size() == D) printf("%d\n", several(b, h, true)); } return 0; }
    if (mode == "file") {
        W = 10; FULL = 1023; shapes(); int D = atoi(a[2]), N = atoi(a[3]); string l; while (N && getline(cin, l)) { size_t p = l.find(' '); vector<int> b, h; string s = l.substr(0, p); if (s != "-") for (char* q = s.data(); *q;) { b.push_back(strtol(q, &q, 10)); if (*q) ++q; } for (char x : l.substr(p + 1)) if (isdigit(x) && (int)h.size() < D) h.push_back(x - '0'); if ((int)h.size() == D) { one(b, h, exact); --N; } }
    } else {
        W = atoi(a[2]); FULL = (1 << W) - 1; int R = atoi(a[3]), D = atoi(a[4]); shapes(); if (digs.size() != 10 || any_.size() != 19) return puts("shapes"), 1;
        if (mode == "all") { u64 nb = 1, nh = 1; for (int i = 0; i < R; ++i) nb *= FULL; for (int i = 0; i < D; ++i) nh *= W; int part = c > 6 ? atoi(a[5]) : 0, parts = c > 6 ? atoi(a[6]) : 1;
            for (u64 i = part; i < nb; i += parts) { vector<int> b; for (u64 k = i, y = 0; y < (u64)R; ++y, k /= FULL) b.push_back(k % FULL); if (R && !b.back()) continue; if (R && b[0] == 0) continue;
                for (u64 q = 0; q < nh; ++q) { vector<int> h; bool ok = true; for (u64 k = q, d = 0; d < (u64)D; ++d, k /= W) { h.push_back(k % W); ok &= !d || h[d] != h[d - 1]; } if (ok) one(b, h, exact); } } }
        else { int N = atoi(a[5]); mt19937_64 g(atoll(a[6])); while (N--) { vector<int> b, h; double p = .3 + .6 * (g() % 1000) / 1000; for (int y = 0; y < R; ++y) { int r = 0; for (int x = 0; x < W; ++x) if ((g() >> 11) * 0x1p-53 < p) r |= 1 << x; b.push_back(r == FULL ? r & ~(1 << g() % W) : r); } while ((int)h.size() < D) { int x = g() % W; if (h.empty() || h.back() != x) h.push_back(x); } one(b, h, exact); } }
    }
    printf("%s", mode.c_str()); for (int i = 2; i < c; ++i) printf(" %s", a[i]);
    printf(" | cases %llu refuted %llu | without rows between: higher %llu refuted %llu | unfinished %llu | solved %llu exact %llu mean %.3f", (long long)t.cases, (long long)t.over, (long long)t.narrow_differs, (long long)t.wrong_over, (long long)t.open, (long long)t.solved, (long long)t.tight, t.solved ? double(t.sum) / t.solved : 0); if (t.same377) printf(" | #377 equal %llu", (long long)t.same377); puts("");
}
