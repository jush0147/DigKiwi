// Own check of issue 415. Prints for each world (A, B, U) the set of first locks after which five garbage rows can be dug in six locks.
#include <bits/stdc++.h>
#include "shapes.h"
using namespace std;
typedef vector<int> Rows;
struct Lock { Rows rows; bool dug, cleared; int id; };
const int FULL = 1023;
static map<array<int,4>, int> ids; static vector<string> names;
static bool ok(const Rows& b, int k, int y, int x, int r) {
    for (auto& c : C[k][r]) { int v = y + c[0], u = x + c[1]; if (v < 0 || u < 0 || u > 9 || (v < (int)b.size() && b[v] >> u & 1)) return false; }
    return true;
}
static bool fits(const Rows& b, int hole, int k) {
    for (int r = 0; r < 4; r++) { int low = 9; for (auto& c : C[k][r]) low = min(low, c[0]);
        for (auto& c : C[k][r]) if (c[0] == low && ok(b, k, -low, hole - c[1], r)) return true; }
    return false;
}
static vector<Lock> locks(const Rows& rows, int hole, int k, bool only) {
    Rows b{FULL & ~(1 << hole)}; b.insert(b.end(), rows.begin(), rows.end());
    vector<Lock> out;
    if (only && !fits(b, hole, k)) return out;
    int top = b.size() + 6; vector<char> seen((top + 8) * 16 * 4); set<array<int,4>> had;
    auto at = [&](int y, int x, int r) { return ((y + 4) * 16 + x + 4) * 4 + r; };
    vector<array<int,3>> todo{{top, 3, 0}}; seen[at(top, 3, 0)] = 1;
    while (!todo.empty()) {
        auto [y, x, r] = todo.back(); todo.pop_back();
        int d = y; while (ok(b, k, d - 1, x, r)) d--;
        auto push = [&](int y, int x, int r) { if (y <= top + 3 && !seen[at(y, x, r)]) seen[at(y, x, r)] = 1, todo.push_back({y, x, r}); };
        push(d, x, r);
        for (int s : {-1, 1}) if (ok(b, k, y, x + s, r)) push(y, x + s, r);
        for (int t = 1; t < 4; t++) for (auto& [a, c] : K[k][r][t - 1]) if (ok(b, k, y + a, x + c, (r + t) % 4)) { push(y + a, x + c, (r + t) % 4); break; }
        array<int,4> z; Rows m = b; m.resize(b.size() + 6);
        for (int i = 0; i < 4; i++) { int v = d + C[k][r][i][0], u = x + C[k][r][i][1]; z[i] = v * 10 + u; m[v] |= 1 << u; }
        sort(z.begin(), z.end()); if (!had.insert(z).second) continue;
        Lock l; l.dug = m[0] == FULL; if (only && !l.dug) continue;
        for (size_t i = 1; i < m.size(); i++) if (m[i] != FULL) l.rows.push_back(m[i]);
        l.cleared = l.dug || l.rows.size() + 1 < m.size(); while (!l.rows.empty() && !l.rows.back()) l.rows.pop_back();
        l.id = z[0] | z[1] << 8 | z[2] << 16 | z[3] << 24; out.push_back(l);
    }
    return out;
}
// `need` worlds of the last two holes and the last piece are handled one by one; what does not depend on them is shared through `memo`.
static const string P = "IJLOSTZ";
struct Solver {
    vector<int> holes; vector<int> queue; map<tuple<Rows,int,int,int,bool>, bool> memo; unordered_set<long>* first = nullptr;
    bool win(const Rows& rows, int d, int hold, int i, bool spare) {
        if (d == 5) return true;
        auto key = make_tuple(rows, d, hold, i, spare); if (i) { auto it = memo.find(key); if (it != memo.end()) return it->second; }
        int cur = i < (int)queue.size() ? queue[i] : -1; bool good = false;
        for (int pass = 0; pass < 2 && !good; pass++) for (int swap = 0; swap < 2 && !good; swap++) {       // locks that dig first
            int p = swap ? hold : cur, h = swap ? cur : hold;
            if (p < 0 || (swap && cur == hold) || (pass && !spare)) continue;
            for (auto& l : locks(rows, holes[d], p, !pass)) if (l.dug == !pass && win(l.rows, d + l.dug, h, i + 1, spare && l.dug)) {
                if (i || !first) { good = true; break; }
                first->insert((long)p << 40 | (unsigned)l.id);
            }
        }
        if (i) memo[key] = good; else if (first) good = !first->empty();
        return good;
    }
};
int main(int argc, char** argv) {
    vector<pair<int,int>> W; for (int a = 0; a < 10; a++) if (a != 7) for (int b = 0; b < 10; b++) if (b != a) W.push_back({a, b});
    auto id = [](char c) { return (int)P.find(c); };
    auto world = [&](const Rows& rows, int hold, pair<int,int> w, char u, unordered_set<long>* first) {
        Solver s; s.holes = {6, 3, 7, w.first, w.second}; for (char c : string("OSLTZ")) s.queue.push_back(id(c)); s.queue.push_back(id(u)); s.first = first;
        return s.win(rows, 0, hold, 0, true);
    };
    if (argc == 1) {
        vector<string> out(W.size() * 4);
        #pragma omp parallel for schedule(dynamic)
        for (int i = 0; i < (int)out.size(); i++) {
            unordered_set<long> f; world({927, 535, 768, 512}, id('J'), W[i / 4], "IJOS"[i % 4], &f);
            string s = to_string(W[i / 4].first) + " " + to_string(W[i / 4].second) + " " + "IJOS"[i % 4];
            for (long v : f) { s += string(" ") + P[v >> 40]; for (int j = 0; j < 4; j++) s += ":" + to_string(v >> 8 * j & 255); }
            out[i] = s;
        }
        for (auto& s : out) puts(s.c_str());
    } else {
        vector<pair<Rows,int>> ways; vector<char> piece;
        for (auto [p, h] : {pair<char,char>{'J', 'T'}, {'T', 'J'}}) for (auto& l : locks({927, 23}, 6, id(p), false)) if (!l.cleared) ways.push_back({l.rows, id(h)}), piece.push_back(p);
        vector<int> n(ways.size());
        #pragma omp parallel for schedule(dynamic)
        for (int i = 0; i < (int)(ways.size() * W.size()); i++) for (char u : string("IJOS")) {
            bool g = world(ways[i / W.size()].first, ways[i / W.size()].second, W[i % W.size()], u, nullptr);
            #pragma omp atomic
            n[i / W.size()] += g;
        }
        for (size_t i = 0; i < ways.size(); i++) { printf("%d %c", n[i], piece[i]); for (int v : ways[i].first) printf(" %d", v); puts(""); }
    }
}
