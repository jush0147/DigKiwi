// Landing rules written from support/guideline.json, ruleset.rs and stacker.rs of the engine, not from any solver.
// Row 0 is the lowest row above the garbage, row -1 the top garbage row with one hole, everything lower is solid:
// neighbouring holes differ, so no piece can reach two garbage rows.
#pragma once
#include <algorithm>
#include <array>
#include <cstdint>
#include <cstring>
#include <vector>
typedef uint16_t u16; typedef uint32_t u32; typedef uint64_t u64;
constexpr int H = 11, FULL = 1023;              // rows that may be occupied above the garbage
constexpr char NAMES[] = "IOTSZJL";
struct Board { std::array<u16, H> r{}; bool operator==(const Board& o) const { return r == o.r; } };
struct Cells { int8_t y; u16 m[4]; int n; };     // rows y, y+1, ... of a landed piece, masks by column

namespace rules {
constexpr int W[7] = {4, 4, 3, 3, 3, 3, 3};
constexpr int SHAPE[7][4][2] = {{{2,0},{2,1},{2,2},{2,3}}, {{1,1},{1,2},{2,1},{2,2}}, {{1,0},{1,1},{1,2},{2,1}},
    {{1,0},{1,1},{2,1},{2,2}}, {{1,1},{1,2},{2,0},{2,1}}, {{1,0},{1,1},{1,2},{2,0}}, {{1,0},{1,1},{1,2},{2,2}}};
// kicks by the rotation reached: [clockwise ? 1 : 0][end][try] = {rows up, columns right}
constexpr int JLSTZ[2][4][5][2] = {
 {{{0,0},{0,1},{-1,1},{2,0},{2,1}}, {{0,0},{0,-1},{1,-1},{-2,0},{-2,-1}}, {{0,0},{0,-1},{-1,-1},{2,0},{2,-1}}, {{0,0},{0,1},{1,1},{-2,0},{-2,1}}},
 {{{0,0},{0,-1},{-1,-1},{2,0},{2,-1}}, {{0,0},{0,-1},{1,-1},{-2,0},{-2,-1}}, {{0,0},{0,1},{-1,1},{2,0},{2,1}}, {{0,0},{0,1},{1,1},{-2,0},{-2,1}}}};
constexpr int BAR[2][4][5][2] = {
 {{{0,0},{0,2},{0,-1},{1,2},{-2,-1}}, {{0,0},{0,1},{0,-2},{-2,1},{1,-2}}, {{0,0},{0,-2},{0,1},{-1,-2},{2,1}}, {{0,0},{0,-1},{0,2},{2,-1},{-1,2}}},
 {{{0,0},{0,1},{0,-2},{-2,1},{1,-2}}, {{0,0},{0,-2},{0,1},{-1,-2},{2,1}}, {{0,0},{0,-1},{0,2},{2,-1},{-1,2}}, {{0,0},{0,2},{0,-1},{1,2},{-2,-1}}}};
constexpr int HALF[4][2][2] = {{{0,0},{1,0}}, {{0,0},{0,1}}, {{0,0},{-1,0}}, {{0,0},{0,-1}}};
constexpr int LOW = -4, HIGH = H + 5, SPAN = HIGH - LOW;   // origin rows
constexpr int OFF = 3;                                     // column origin -3 is bit 0
struct Shape { int c[4][2]; };
inline Shape turn(int p, int rot) {
    Shape s; for (int k = 0; k < 4; ++k) { int a = SHAPE[p][k][0], b = SHAPE[p][k][1]; for (int t = 0; t < rot; ++t) { int n = W[p] - b - 1; b = a; a = n; } s.c[k][0] = a; s.c[k][1] = b; } return s;
}
struct Table { Shape s[7][4]; Table() { for (int p = 0; p < 7; ++p) for (int r = 0; r < 4; ++r) s[p][r] = turn(p, r); } };
inline const Table T;
inline u16 moved(unsigned m, int d) { return d >= 0 ? m << d : m >> -d; }
}

// Every distinct set of cells in which piece p can come to rest and lock. It enters above everything in any column.
// AIR false: as in the engine's place.rs, the piece falls to the floor after every move and turn. AIR true: it may also move and turn on the way down.
// CEILING: a piece may not even stand or turn above this many rows on the way, as in the engine's fast movement table (not in place.rs or the game).
inline int CEILING = 99;       // with a ceiling, a flat I on the top row is left out too: that table has no such landing
template <bool AIR = false> inline void landings(const Board& b, int hole, int p, std::vector<Cells>& out) {
    using namespace rules;
    static thread_local u16 open[4][SPAN], seen[4][SPAN]; out.clear();
    auto empty = [&](int y) -> unsigned { // columns shifted by OFF; walls are solid
        unsigned v = y >= H ? FULL : y >= 0 ? FULL & ~b.r[y] : y == -1 ? 1u << hole : 0; return v << OFF; };
    for (int r = 0; r < 4; ++r) for (int i = 0; i < SPAN; ++i) {
        unsigned v = 0x1fff; for (auto& c : T.s[p][r].c) v &= empty(i + LOW + c[0]) >> c[1]; open[r][i] = v; seen[r][i] = 0; }
    struct Job { int8_t r, i; u16 m; }; static thread_local std::vector<Job> todo; todo.clear();
    int high[4]; for (int r = 0; r < 4; ++r) { high[r] = 0; for (auto& c : T.s[p][r].c) high[r] = std::max(high[r], c[0]); }
    auto mark = [&](int r, int i, unsigned m) { if (i + LOW + high[r] >= CEILING || (p == 0 && r % 2 == 0 && i + LOW + high[r] == CEILING - 1)) return; m &= ~seen[r][i]; if (m) { seen[r][i] |= m; todo.push_back({(int8_t)r, (int8_t)i, (u16)m}); } };
    auto add = [&](int r, int i, unsigned m) {
        m &= open[r][i];
        if (AIR) { mark(r, i, m); return; }
        for (; m; --i) { unsigned down = i ? m & open[r][i - 1] : 0; mark(r, i, m & ~down); m = down; } };
    for (int r = 0; r < 4; ++r) add(r, SPAN - 1, 0x1fff);
    while (todo.size()) {
        auto [r, i, m] = todo.back(); todo.pop_back();
        if (AIR && i) mark(r, i - 1, m & open[r][i - 1]);
        if (i == SPAN - 1) continue;      // every column and turn is already there
        add(r, i, m << 1 & 0x1fff); add(r, i, m >> 1);
        for (int way = 0; way < 3; ++way) {
            int to = (r + (way == 0 ? 3 : way == 1 ? 1 : 2)) % 4, n = p == 1 ? 1 : way == 2 ? 2 : 5; unsigned left = m;
            for (int k = 0; k < n && left; ++k) {
                const int* d = p == 1 ? JLSTZ[0][0][0] : way == 2 ? HALF[r][k] : p == 0 ? BAR[way][to][k] : JLSTZ[way][to][k];
                int j = i + d[0]; if (j < 0 || j >= SPAN) continue;
                unsigned got = moved(left, d[1]) & open[to][j] & 0x1fff; if (j + LOW + high[to] < CEILING) add(to, j, got); left &= ~(d[1] >= 0 ? got >> d[1] : got << -d[1]);
            }
        }
    }
    for (int r = 0; r < 4; ++r) for (int i = 0; i < SPAN - 1; ++i) for (unsigned f = seen[r][i] & ~(i ? open[r][i - 1] : 0); f; f &= f - 1) {
        int x = __builtin_ctz(f) - OFF; Cells c{}; int lo = 99; for (auto& q : T.s[p][r].c) lo = std::min(lo, i + LOW + q[0]);
        c.y = lo; for (auto& q : T.s[p][r].c) { int k = i + LOW + q[0] - lo; c.m[k] |= 1 << (x + q[1]); c.n = std::max(c.n, k + 1); }
        if (lo + c.n > H) continue;
        bool old = false; for (auto& o : out) if (o.y == c.y && !memcmp(o.m, c.m, 8)) { old = true; break; }
        if (!old) out.push_back(c);
    }
}
// Lock and clear. Returns whether the garbage row was dug.
inline bool lock(Board& b, const Cells& c) {
    bool dug = c.y < 0; for (int k = 0; k < c.n; ++k) if (c.y + k >= 0) b.r[c.y + k] |= c.m[k];
    int t = 0; for (int y = 0; y < H; ++y) if (b.r[y] != FULL) b.r[t++] = b.r[y]; while (t < H) b.r[t++] = 0; return dug;
}
