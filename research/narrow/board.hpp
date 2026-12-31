// Boards of W columns over endless garbage. Row 0 is the top garbage row, full except for its hole; at most
// H ordinary rows stay above it. Moves: SRS and Jstris 180 kicks, soft drop, every column reachable in free air.
#pragma once
#include <algorithm>
#include <array>
#include <cassert>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <iostream>
#include <string>
#include <vector>
#ifndef W
#define W 4
#endif
#ifndef H
#define H 4
#endif
using U = unsigned __int128;
constexpr int ROWS = H + 1, HIGH = H + 3, BASE = (1 << W) - 2;
constexpr U ONE = 1, FULL = (1 << W) - 1;
struct Pose { int low, left, right; U m; int kn[3], ky[3][5], kx[3][5]; };
inline Pose pose[7][4];  // IJLOSTZ
inline void load_shapes(const char* file) {
    std::ifstream in(file);
    for (auto& p : pose) for (auto& r : p) {
        int y[4], x[4];
        for (int i = 0; i < 4; i++) in >> y[i] >> x[i];
        r.low = *std::min_element(y, y + 4), r.left = *std::min_element(x, x + 4), r.right = *std::max_element(x, x + 4), r.m = 0;
        for (int i = 0; i < 4; i++) r.m |= ONE << (W * (y[i] - r.low) + x[i] - r.left);
        for (int j = 0; j < 3; j++) { in >> r.kn[j]; for (int a = 0; a < r.kn[j]; a++) in >> r.ky[j][a] >> r.kx[j][a]; }
    }
    assert(in);
}
inline bool clear_at(U s, int p, int y, int x, int r) {
    const Pose& q = pose[p][r];
    if (x + q.left < 0 || x + q.right > W - 1 || y + q.low < 0) return false;
    int b = y + q.low;
    return b >= ROWS || !((s >> (W * b)) & (q.m << (x + q.left)));
}
// Calls out(cells, lowest row) once per distinct final position.
template <class F> void locks(U s, int p, F out) {
#ifdef TELEPORT  // any supported place, reachable or not: the rule of issue 22, for checking against it
    for (int r = 0; r < 4; r++) {
        bool twin = false; for (int k = 0; k < r; k++) twin |= pose[p][k].m == pose[p][r].m;
        if (!twin) for (int x = -pose[p][r].left; x + pose[p][r].right < W; x++) for (int b = 0; b <= ROWS; b++)
            if (clear_at(s, p, b - pose[p][r].low, x, r) && !clear_at(s, p, b - 1 - pose[p][r].low, x, r)) out(pose[p][r].m << (x + pose[p][r].left), b);
    }
    return;
#endif
    int top = 0;
    while (top < ROWS && (s >> (W * top))) top++;
    struct Node { int8_t y, x, r; } q[4 * 14 * 28];
    bool seen[4][14][28] = {};
    int end = 0;
    auto add = [&](int y, int x, int r) {
        if (y > 19) y = 19;
        bool& v = seen[r][x + 3][y + 4];
        if (!v) v = true, q[end++] = {int8_t(y), int8_t(x), int8_t(r)};
    };
    for (int r = 0; r < 4; r++) for (int x = -pose[p][r].left; x + pose[p][r].right < W; x++) add(HIGH, x, r);
    std::pair<int, U> done[80];
    int n = 0;
    for (int i = 0; i < end; i++) {
        int y = q[i].y, x = q[i].x, r = q[i].r;
        const Pose& a = pose[p][r];
        int v = std::min(y, std::max(top - a.low, -a.low));
        while (clear_at(s, p, v - 1, x, r)) v--;
        if (v == y || y == HIGH) {
            int b = v + a.low;
            U cells = a.m << (x + a.left);
            bool old = false;
            for (int k = 0; k < n; k++) old |= done[k].first == b && done[k].second == cells;
            if (!old) done[n++] = {b, cells}, out(cells, b);
        }
        if (v < y) add(v, x, r);
        if (y == HIGH) continue;
        for (int d : {-1, 1}) if (clear_at(s, p, y, x + d, r)) add(y, x + d, r);
        for (int j = 0; j < 3; j++) {
            int r1 = (r + (j == 0 ? 1 : j == 1 ? 3 : 2)) % 4;
            for (int k = 0; k < a.kn[j]; k++) {
                int y1 = y + a.ky[j][k], x1 = x + a.kx[j][k];
                if (clear_at(s, p, y1, x1, r1)) { add(y1, x1, r1); break; }
            }
        }
    }
}
// A board is h rows, none empty and none full: number = offset[h] + digits, lowest row first.
struct Boards {
    uint32_t offset[H + 2];
    Boards() { offset[0] = 0; uint32_t n = 1; for (int h = 0; h <= H; h++) offset[h + 1] = offset[h] + n, n *= BASE; }
    uint32_t count() const { return offset[H + 1]; }
    U rows(uint32_t i) const {
        int h = 0; while (i >= offset[h + 1]) h++;
        i -= offset[h]; U s = 0;
        for (int y = 0; y < h; y++) s |= U(i % BASE + 1) << (W * y), i /= BASE;
        return s;
    }
    // Clears full rows; -1 if more than H rows remain.
    int64_t number(U s) const {
        uint32_t d[24]; int h = 0;
        for (; s; s >>= W) { uint32_t r = uint32_t(s & FULL); if (r != uint32_t(FULL)) { if (h == H) return -1; d[h++] = r; } }
        uint64_t i = 0;
        for (int y = h - 1; y >= 0; y--) { assert(d[y]); i = i * BASE + d[y] - 1; }
        return int64_t(i + offset[h]);
    }
};
// Moves of (board, piece): those open whatever the hole, then those of each hole. The top bit marks a dig.
struct Moves {
    std::vector<uint64_t> at;  // (board * 7 + piece) * (W + 1) + (0 common, 1 + hole)
    std::vector<uint32_t> to;
    static constexpr uint32_t DIG = 1u << 31;
    Moves(const Boards& B) {
        const uint32_t n = B.count();
        const int parts = 256;
        std::vector<std::vector<uint32_t>> some(parts);
        at.assign(uint64_t(n) * 7 * (W + 1) + 1, 0);
        #pragma omp parallel for schedule(dynamic)
        for (int part = 0; part < parts; part++) for (uint32_t b = uint64_t(n) * part / parts; b < uint64_t(n) * (part + 1) / parts; b++) {
            const U v = B.rows(b);
            for (int p = 0; p < 7; p++) {
                std::vector<uint32_t> l[W];
                for (int c = 0; c < W; c++) {
                    const U s = v << W | (FULL & ~(ONE << c));
                    locks(s, p, [&](U cells, int y) {
                        U t = (s | cells << (W * y)) >> W;  // a dig fills row 0, which goes
                        int64_t i = B.number(t);
                        if (i >= 0) l[c].push_back(uint32_t(i) | (y == 0 ? DIG : 0));
                    });
                    std::sort(l[c].begin(), l[c].end()); l[c].erase(std::unique(l[c].begin(), l[c].end()), l[c].end());
                }
                std::vector<uint32_t> all;
                for (uint32_t x : l[0]) if (!(x & DIG)) { bool in = true; for (int c = 1; c < W; c++) in &= std::binary_search(l[c].begin(), l[c].end(), x); if (in) all.push_back(x); }
                uint64_t k = (uint64_t(b) * 7 + p) * (W + 1);
                at[k + 1] = all.size(); some[part].insert(some[part].end(), all.begin(), all.end());
                for (int c = 0; c < W; c++) { int m = 0; for (uint32_t x : l[c]) if (!std::binary_search(all.begin(), all.end(), x)) some[part].push_back(x), m++; at[k + 2 + c] = m; }
            }
        }
        for (size_t i = 1; i < at.size(); i++) at[i] += at[i - 1];
        to.reserve(at.back());
        for (auto& x : some) { to.insert(to.end(), x.begin(), x.end()); std::vector<uint32_t>().swap(x); }
    }
};
constexpr int64_t ipow(int64_t a, int b) { return b ? a * ipow(a, b - 1) : 1; }
