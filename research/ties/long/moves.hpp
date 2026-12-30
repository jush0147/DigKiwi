// The moves of #141 (research/exact_prefix/rules.hpp at ef872739), FULL renamed BRIM.
// Exact lock positions on a board of ten columns. Row 0 is the top garbage row, full except for
// its hole, and rows 1 to 11 are ordinary. Real SRS and Jstris 180 kicks, soft drop to the floor.
#pragma once
#include <algorithm>
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <iostream>
#include <string>
#include <unordered_map>
#include <vector>
using U = unsigned __int128;
constexpr int ROWS = 12, HIGH = 14;
constexpr U ONE = 1;
constexpr U BRIM = 1023;
struct Pose { int low, left, right; U m; int kn[3], ky[3][5], kx[3][5]; };
inline Pose pose[7][4];
inline void load_shapes(const char* file) {
    std::ifstream in(file);
    for (auto& p : pose) for (auto& r : p) {
        int y[4], x[4];
        for (int i = 0; i < 4; i++) in >> y[i] >> x[i];
        r.low = *std::min_element(y, y + 4), r.left = *std::min_element(x, x + 4), r.right = *std::max_element(x, x + 4), r.m = 0;
        for (int i = 0; i < 4; i++) r.m |= ONE << (10 * (y[i] - r.low) + x[i] - r.left);
        for (int j = 0; j < 3; j++) { in >> r.kn[j]; for (int a = 0; a < r.kn[j]; a++) in >> r.ky[j][a] >> r.kx[j][a]; }
    }
    assert(in);
}
// Coordinates are those of the rotation box. At or above HIGH every cell is free.
inline bool clear_at(U s, int p, int y, int x, int r) {
    const Pose& q = pose[p][r];
    if (x + q.left < 0 || x + q.right > 9 || y + q.low < 0) return false;
    int b = y + q.low;
    return b >= ROWS || !((s >> (10 * b)) & (q.m << (x + q.left)));
}
// Calls out(cells, lowest row) once per distinct final position.
template <class F> void locks(U s, int p, F out) {
    int top = 0;
    while (top < ROWS && (s >> (10 * top))) top++;
    struct Node { int8_t y, x, r; } q[4 * 14 * 24];
    bool seen[4][14][24] = {};
    int end = 0;
    auto add = [&](int y, int x, int r) {
        if (y > 19) y = 19;
        bool& v = seen[r][x + 3][y + 4];
        if (!v) v = true, q[end++] = {int8_t(y), int8_t(x), int8_t(r)};
    };
    // Anywhere above the stack is reachable from the spawn row.
    for (int r = 0; r < 4; r++) for (int x = -pose[p][r].left; x + pose[p][r].right < 10; x++) add(HIGH, x, r);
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
        if (y == HIGH) continue;  // free air: other moves only reach what is already there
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
inline U drop_full(U s) {
    for (int y = ROWS - 1; y > 0; y--)
        if (((s >> (10 * y)) & BRIM) == BRIM) s = (s & ((ONE << (10 * y)) - 1)) | ((s >> (10 * y + 10)) << (10 * y));
    return s;
}
