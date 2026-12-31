// same < boards: the output of engine/ from rules.h.   same make N SEED: random boards, ragged, holed and overhung.
#include "rules.h"
#include <cstdio>
#include <cstdlib>
#include <iostream>
#include <random>
#include <set>
#include <string>
int main(int c, char** a) {
    if (c > 1) { std::mt19937_64 g(atoll(a[3])); for (int n = atoi(a[2]); n--;) { int h = g() % 10, k = g() % 10; if (k == h) k = (k + 1) % 10; int rows = g() % 10; printf("%d %d ", h, k); double p = (20 + g() % 75) / 100.; int kind = g() % 3; u16 last = 1023;
        for (int y = 0; y < 11; ++y) { u16 r = 0; if (y < rows) { for (int x = 0; x < 10; ++x) if (g() % 1000 < p * 1000) r |= 1 << x; if (kind == 1) r = g() % 4 ? r & last : r; if (kind == 2) { int o = g() % 10; r = 1023 & ~(7 << o); if (g() % 2) r &= g(); } if (r == 1023) r ^= 1 << g() % 10; last = r; } printf("%d%c", r, y < 10 ? '/' : '\n'); } } return 0; }
    std::string s; while (std::getline(std::cin, s)) { Board b; int h, k, n; sscanf(s.c_str(), "%d %d %n", &h, &k, &n); char* q = s.data() + n; for (int y = 0; y < H; ++y) { b.r[y] = strtol(q, &q, 10); ++q; }
        for (int p = 0; p < 7; ++p) { std::vector<Cells> v; landings(b, h, p, v); std::set<std::vector<int>> o; for (auto& e : v) { std::vector<int> u; for (int y = 0; y < e.n; ++y) for (int x = 0; x < 10; ++x) if (e.m[y] >> x & 1) u.push_back((e.y + y) * 10 + x + 20); o.insert(u); } u64 f = 7; for (auto& u : o) for (int x : u) f = f * 1000003 ^ (u64)x; printf("%zu:%llx ", o.size(), (unsigned long long)f); } puts(""); }
}
