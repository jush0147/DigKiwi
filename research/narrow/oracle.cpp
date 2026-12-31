// oracle SHAPES LOCKS GAMES [bag] : most holes dug in LOCKS pieces when every piece and hole is known in advance.
// Exact: for every (board, Hold) one word holds which dig counts are possible, 64 counts behind the leader.
#include "board.hpp"
#include <random>
int main(int c, char** v) {
    load_shapes(v[1]);
    Boards B; const int64_t n = B.count();
    Moves mv(B);
    const int T = atoi(v[2]);
    const bool bag = c > 4;
    double sum = 0, sq = 0; int games = atoi(v[3]);
    for (int g = 0; g < games; g++) {
        std::mt19937_64 r(1000 + g);
        std::vector<int> u, hole;
        while ((int)u.size() < T + 2) {
            if (!bag) { u.push_back(r() % 7); continue; }
            int s[7] = {0, 1, 2, 3, 4, 5, 6}; std::shuffle(s, s + 7, r); u.insert(u.end(), s, s + 7);
        }
        while ((int)hole.size() < T + 70) { int x = r() % W; if (hole.empty() || x != hole.back()) hole.push_back(x); }
        std::vector<uint64_t> now(n * 7), next(n * 7);
        int lead = 0;  // bit j of a word: lead - j holes dug
        now[u[0]] = 1;
        int quarter = 0;
        for (int t = 0; t < T; t++) {
            uint64_t at_hole[W] = {};
            for (int j = 0; j < 64 && j <= lead; j++) at_hole[hole[lead - j]] |= 1ull << j;
            // bit j of next counts from lead + 1
            #pragma omp parallel for schedule(static)
            for (int64_t i = 0; i < n * 7; i++) next[i] = 0;
            #pragma omp parallel for schedule(dynamic, 512)
            for (int64_t b = 0; b < n; b++) for (int h = 0; h < 7; h++) {
                const uint64_t w = now[b * 7 + h];
                if (!w) continue;
                for (int k = 0; k < 2; k++) {
                    const int p = k ? h : u[t + 1], hold = k ? u[t + 1] : h;
                    if (k && p == hold) break;
                    const uint64_t* at = &mv.at[(b * 7 + p) * (W + 1)];
                    auto put = [&](uint32_t to, uint64_t x) { uint64_t& y = next[int64_t(to) * 7 + hold]; if (x & ~__atomic_load_n(&y, __ATOMIC_RELAXED)) __atomic_fetch_or(&y, x, __ATOMIC_RELAXED); };
                    for (uint64_t i = at[0]; i < at[1]; i++) put(mv.to[i], w << 1);
                    for (int q = 0; q < W; q++) if (const uint64_t x = w & at_hole[q]) for (uint64_t i = at[1 + q]; i < at[2 + q]; i++) {
                        const uint32_t e = mv.to[i];
                        if (e & Moves::DIG) put(e ^ Moves::DIG, x); else put(e, x << 1);
                    }
                }
            }
            uint64_t any = 0;
            #pragma omp parallel for reduction(| : any)
            for (int64_t i = 0; i < n * 7; i++) any |= next[i];
            assert(any);
            if (any & 1) lead++; else {
                #pragma omp parallel for
                for (int64_t i = 0; i < n * 7; i++) next[i] >>= 1;
            }
            now.swap(next);
            if (t + 1 == T / 4) quarter = lead;
        }
        const double x = double(T - T / 4) / (lead - quarter);
        sum += x, sq += x * x;
        fprintf(stderr, "game %d: %d holes in %d pieces, last three quarters %.4f pieces a hole\n", g, lead, T, x);
    }
    const double m = sum / games, e = games > 1 ? std::sqrt((sq / games - m * m) / (games - 1)) : 0;
    printf("%d,%d,%s,%ld,%.4f,%.4f\n", W, H, bag ? "bag" : "free", long(n), m, e);
}
