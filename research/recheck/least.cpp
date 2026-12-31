// The true fewest pieces to dig the first N holes when all pieces and holes are known, by breadth-first search over every legal landing.
//   least N ROWS CAP MODE < games      a line per game: seed pieces holes ...   ROWS: rows above the garbage a landed piece may use, before full rows clear
//   MODE plan: my bound below; area: only the cells of rows that must clear (slow, to check plan)
//   START=1: each line is "row/row/... hold pieces holes" and the search starts there.
// Output: seed, fewest pieces (-1 unfinished, then the largest total ruled out), states, seconds, and the solution as hold/landing cells for replay.
#include "rules.h"
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <iostream>
#include <sstream>
#include <string>
using namespace std;
struct State { u64 a, b; bool operator<(const State& o) const { return a != o.a ? a < o.a : b < o.b; } bool operator==(const State& o) const { return a == o.a && b == o.b; } };
int N, ROWS; size_t CAP; bool AREA; string Q; vector<int> hole; int kind[128];
int piece(int i) { return i < (int)Q.size() ? kind[(int)Q[i]] : -1; }
State pack(const Board& b, int j, int hold) { State s{0, 0}; for (int y = 0; y < 6; ++y) s.a |= u64(b.r[y]) << 10 * y; for (int y = 6; y < H; ++y) s.b |= u64(b.r[y]) << 10 * (y - 6); s.b |= u64(j) << 50 | u64(hold) << 55; return s; }
void unpack(State s, Board& b, int& j, int& hold) { for (int y = 0; y < 6; ++y) b.r[y] = s.a >> 10 * y & 1023; for (int y = 6; y < H; ++y) b.r[y] = s.b >> 10 * (y - 6) & 1023; j = s.b >> 50 & 31; hold = s.b >> 55 & 15; }

// ---- can the rest be dug with s spare pieces? (a necessary condition)
struct Dig { int type, n; int m[3]; };       // layers above the hole, columns shifted by 3
vector<Dig> digs;
void make_digs() { for (int p = 0; p < 7; ++p) for (int r = 0; r < 4; ++r) { auto t = rules::T.s[p][r]; int lo = 9; for (auto& c : t.c) lo = min(lo, c[0]); int n = 0, x = 0; for (auto& c : t.c) if (c[0] == lo) ++n, x = c[1]; if (n > 1) continue;
    Dig d{p, 0, {}}; for (auto& c : t.c) if (c[0] > lo) { int k = c[0] - lo - 1; d.m[k] |= 1 << (c[1] - x + 3); d.n = max(d.n, k + 1); } bool old = false; for (auto& o : digs) old |= o.type == p && !memcmp(o.m, d.m, sizeof d.m); if (!old) digs.push_back(d); } }
constexpr int ALL = H + 14, SPARE = 12;
struct Bound {
    int e[ALL], j0, k0, s; u16 at[128];          // k0 pieces used so far, j0 holes dug
    struct Hands { u16 full[SPARE + 1]; bool bare[SPARE + 1]; };   // by spare pieces used: which types Hold may have; whether it may still be empty
    int need(u32 must) const {
        if (!must) return 0; int hi = 31 - __builtin_clz(must), n = 0, total = 0; struct G { int seg, cells, y; } g[64]; int root[64]; auto find = [&](int a) { while (root[a] != a) a = root[a]; return a; };
        int from = 0;
        for (int y = 0; y <= hi; ++y) { int start = n; for (int v = e[y]; v;) { int low = v & -v, q = v & ~(v + low); v &= ~q; g[n] = {q, must >> y & 1 ? __builtin_popcount(q) : 0, y}; root[n] = n; for (int k = from; k < start; ++k) if (g[k].seg & q) root[find(k)] = find(n); ++n; } (void)from; if (n > 50) break; }
        for (int r = 0; r < n; ++r) if (find(r) == r) { int cells = 0, most = 0, last = -1, c = 0; for (int k = 0; k < n; ++k) if (g[k].cells && find(k) == r) { cells += g[k].cells; if (g[k].y != last) last = g[k].y, c = 0; most = max(most, ++c); } total += max((cells + 3) / 4, most); }
        return total;
    }
    bool dig(int j, u32 gone, int least, const Hands& h) {   // h: hands just before a move, after j-j0 digs and f spare pieces
        if (j == N) return true;
        for (auto& d : digs) {
            Hands t; bool any = false; int x = hole[j]; int m[3];
            { bool ok = true; for (int i = 0; i < d.n && ok; ++i) { int v = x >= 3 ? d.m[i] << (x - 3) : d.m[i] & ((1 << (3 - x)) - 1) ? 2048 : d.m[i] >> (3 - x); ok = v < 1024; m[i] = v; } if (!ok) continue; }
            u16 pool = 0; bool bare = false;
            for (int f = 0; f <= s; ++f) { // the hands with f spare pieces before this dig: everything drawn while waiting may be in Hold
                int n = k0 + (j - j0) + f; if (f) { if (bare && piece(n - 1) >= 0) pool |= 1 << piece(n - 1); if (pool && piece(n) >= 0) pool |= 1 << piece(n); } // drawn by the last spare piece
                if (f >= least) pool |= h.full[f], bare |= h.bare[f]; t.full[f] = 0; t.bare[f] = false; if (f < least) continue;
                if (pool && piece(n + 1) >= 0) { if (piece(n + 1) == d.type) t.full[f] |= pool; if (pool >> d.type & 1) t.full[f] |= 1 << piece(n + 1); }
                if (bare) { if (piece(n) == d.type) t.bare[f] = true; if (piece(n + 1) == d.type) t.full[f] |= 1 << piece(n); }
                any |= t.full[f] || t.bare[f];
            }
            if (any && rows(j, gone, least, d, m, 0, 0, 0, t)) return true;
        }
        return false;
    }
    bool rows(int j, u32 gone, int least, const Dig& d, const int* m, int k, int from, u32 used, const Hands& t) {
        if (k == d.n) return dig(j + 1, gone, least, t);
        for (int y = from; y < ALL; ++y) {
            if (gone >> y & 1) continue;
            if ((e[y] & m[k]) == m[k]) { // the layers are only taken away after this dig: later digs see them gone, this one's need was counted before
                saved[j].push_back({y, m[k]}); bool ok;
                if (k + 1 == d.n) { for (auto& q : saved[j]) e[q.first] &= ~q.second; ok = dig(j + 1, gone, least, t); for (auto& q : saved[j]) e[q.first] |= q.second; }
                else ok = rows(j, gone, least, d, m, k + 1, y + 1, used, t);
                saved[j].pop_back(); if (ok) return true; }
            gone |= 1u << y; least = max(least, need(gone)); if (least > s) return false;
            bool any = false; for (int f = least; f <= s; ++f) any |= t.full[f] || t.bare[f]; if (!any) return false;
        }
        return false;
    }
    vector<pair<int, int>> saved[24];
    bool ok(const Board& b, int j, int k, int hold, int spare) {
        if (spare < 0) return false; if (spare > SPARE) return true; j0 = j; k0 = k; s = spare; for (int y = 0; y < ALL; ++y) e[y] = 1023 & ~(y < H ? b.r[y] : 0);
        if (AREA) { int c = 0; for (int y = 0; j < N && y < H && b.r[y] >> hole[j] & 1; ++y) c += 10 - __builtin_popcount(b.r[y]); return (c + 3) / 4 <= spare; }
        Hands h{}; if (hold == 7) h.bare[0] = true; else h.full[0] = 1 << hold; return dig(j, 0, 0, h);
    }
};
// a rows() branch with a smaller least must not see hands below it: t is filled for f >= the least known before; later larger least only hides entries
template <class F> void moves(const Board& b, int j, int hold, int k, F f) {
    static thread_local vector<Cells> v; int d = k + (hold != 7);
    auto put = [&](int p, int next) { if (p < 0) return; landings(b, hole[j], p, v); auto w = v; for (auto& c : w) { if (c.y + c.n > ROWS) continue; Board n = b; bool dug = lock(n, c); f(n, j + dug, next, c); } };
    int a = piece(d); put(a, hold);
    if (hold != 7) { if (hold != a && a >= 0) put(hold, a); } else if (a >= 0 && piece(d + 1) >= 0) put(piece(d + 1), a);
}
int main(int c, char** a) {
    for (int i = 0; i < 7; ++i) kind[(int)NAMES[i]] = i; N = atoi(a[1]); ROWS = atoi(a[2]); CAP = atof(a[3]); AREA = string(a[4]) == "area"; make_digs(); if (digs.size() != 10) return 1; bool start = getenv("START"); if (getenv("CEILING")) CEILING = atoi(getenv("CEILING"));
    string line; Bound w; while (getline(cin, line)) {
        istringstream in(line); string id, hs; Board b0; int hold0 = 7; in >> id; if (start) { string h; in >> h; hold0 = h == "-" ? 7 : kind[(int)h[0]]; if (id != "-") { char* q = id.data(); for (int y = 0; *q; ++y) { b0.r[y] = strtol(q, &q, 10); if (*q) ++q; } } }
        int by = 0, rush = 0; in >> Q >> hs; if (start) { in >> by >> rush; if (hold0 != 7) Q = NAMES[hold0] + Q; } // the held piece counts as already drawn
          // optional: the first BY holes must be dug by lock RUSH
        hole.clear(); for (char x : hs) hole.push_back(x - '0'); if ((int)hole.size() < N) continue;
        auto t0 = chrono::steady_clock::now(); size_t states = 0; int answer = -1, out = 0; vector<vector<State>> layer; bool full = false;
        for (int total = N; total <= (int)Q.size() - 1 && answer < 0 && !full; ++total) {
            layer.assign(1, {}); if (w.ok(b0, 0, 0, hold0, total - N)) layer[0].push_back(pack(b0, 0, hold0));
            for (int k = 0; k < total && layer[k].size() && !full; ++k) {
                vector<State> next; size_t sorted = 0; auto tidy = [&] { sort(next.begin(), next.end()); next.erase(unique(next.begin(), next.end()), next.end()); sorted = next.size(); };
                bool done = false;
                for (auto& s : layer[k]) { Board b; int j, h; unpack(s, b, j, h); moves(b, j, h, k, [&](const Board& n, int j2, int h2, const Cells&) {
                        if (done) return; if (total - k - 1 < N - j2 || (k + 1 == rush && j2 < by)) return; if (j2 == N) { if (by && j2 < by) return; done = true; next.assign(1, pack(n, j2, h2)); return; }
                        next.push_back(pack(n, j2, h2)); }); if (done) break; if (next.size() > 2 * sorted + 40000000) tidy(); }
                if (done) { layer.push_back(next); answer = k + 1; break; }
                tidy(); size_t t = 0; for (auto& s : next) { Board b; int j, h; unpack(s, b, j, h); if (!w.ok(b, j, k + 1, h, total - k - 1 - (N - j))) continue;
                    if (j < by) { int all = N; N = by; bool can = w.ok(b, j, k + 1, h, rush - k - 1 - (by - j)); N = all; if (!can) continue; } next[t++] = s; } next.resize(t); next.shrink_to_fit();
                states += t; if (t > CAP) full = true; layer.push_back(move(next)); }
            if (!full && answer < 0) out = total;
        }
        double sec = chrono::duration<double>(chrono::steady_clock::now() - t0).count(); string path;
        if (answer > 0) { State goal = layer[answer][0]; for (int k = answer; k--;) { bool got = false; for (auto& s : layer[k]) { Board b; int j, h; unpack(s, b, j, h); moves(b, j, h, k, [&](const Board& n, int j2, int h2, const Cells& q) { if (got || !(pack(n, j2, h2) == goal)) return; got = true; bool swap = h2 != h; string m = swap ? "h" : ""; for (int y = 0; y < q.n; ++y) for (int x = 0; x < 10; ++x) if (q.m[y] >> x & 1) m += (m.size() > (size_t)swap ? "," : "") + to_string((q.y + y) * 10 + x + 20); path = " " + m + path; }); if (got) { goal = s; break; } } } }
        printf("%s %d %d %zu %.1f%s\n", start ? line.c_str() : id.c_str(), answer, answer < 0 ? out : answer - 1, states, sec, path.c_str()); fflush(stdout);
    }
}
