// search SHAPES TRUE STEPS SEED : the way real players work. Every known piece is searched to the end, only the
// last board is judged. The judge is the exact value averaged over everything it is not told:
// it may know Hold, and the first J of the holes still in sight. Moves are charged against the exact values.
// The search assumes that no news comes on the way, so even the best judge loses a little.
#define main solve_main
#include "solve.cpp"
#undef main
#include <random>
int main(int c, char** v) {
    load_shapes(v[1]); make_queues();
    Boards B; const int64_t n = B.count(); Moves mv(B);
    std::vector<float> a(n * CTX); { FILE* i = fopen(v[2], "rb"); assert(i && fread(a.data(), 4, a.size(), i) == a.size()); fclose(i); }
    const int64_t steps = atoll(v[3]); const int runs = 64;
    // full[b][g][Hold]: mean over the queue. known[j]: value when only j holes are in sight, by averaging the last ones.
    double chance[8] = {}; // bags: weigh a queue by how often it stands there; same for all here, the bag sizes are equally frequent
    (void)chance;
    std::vector<double> w(E); { std::vector<double> x(E, 1.0 / E); for (int t = 0; t < 700; t++) { std::vector<double> y(E); for (int k = 0; k < E; k++) for (auto& z : turns[k]) y[z.then] += x[k] * z.chance; if (t >= 693) for (int k = 0; k < E; k++) w[k] += y[k] / 7; x = y; } }
    // sight[j]: [b][g1..gj][last hole seen before them, for j = 0][Hold]; j = 0 keeps the hole just dug
    std::vector<std::vector<float>> sight(M + 1);
    sight[M].assign(n * G * 7, 0);
    #pragma omp parallel for
    for (int64_t b = 0; b < n; b++) for (int64_t g = 0; g < G; g++) for (int h = 0; h < 7; h++) { double s = 0; for (int k = 0; k < E; k++) s += w[k] * a[(b * G + g) * Q + h * E + k]; sight[M][(b * G + g) * 7 + h] = s; }
    for (int j = M - 1; j >= 0; j--) {
        const int64_t g = ipow(W, std::max(j, 1)); sight[j].assign(n * g * 7, 0);
        #pragma omp parallel for
        for (int64_t i = 0; i < n * g; i++) for (int x = 0; x < W; x++) if (x != i % W) for (int h = 0; h < 7; h++)
            sight[j][i * 7 + h] += sight[j + 1][(j ? i * W + x : i / W * W + x) * 7 + h] / (W - 1);
    }
    double rate = 0;  // digs a piece, from the exact play below
    for (int hold_told = 1; hold_told >= -1; hold_told--) for (int told = hold_told < 0 ? 0 : M; told >= (hold_told < 0 ? 0 : 0); told--) {
        // hold_told -1: exact play, for the rate
        static bool first = true; const bool exact = first; if (first) { first = false; hold_told = 2; told = 0; }
        if (hold_told < 0) break;
        const int64_t tg = ipow(W, told);
        // judge[b][g1..g told][Hold]
        std::vector<float> judge;
        if (!exact) {
            judge.assign(n * tg * 7, 0);
            #pragma omp parallel for
            for (int64_t b = 0; b < n; b++) for (int64_t g = 0; g < tg; g++) for (int h = 0; h < 7; h++) {
                double s = 0; int m = 0;
                if (told) s = sight[told][(b * tg + g) * 7 + h]; else { for (int x = 0; x < W; x++) s += sight[std::min(1, M)][(b * W + x) * 7 + h], m++; s /= m; }
                judge[(b * tg + g) * 7 + h] = s;
            }
            if (!hold_told) for (int64_t i = 0; i < n * tg; i++) { float s = 0; for (int h = 0; h < 7; h++) s += judge[i * 7 + h] / 7; for (int h = 0; h < 7; h++) judge[i * 7 + h] = s; }
        }
        std::vector<double> loss(runs), digs(runs), dead(runs);
        #pragma omp parallel for schedule(dynamic)
        for (int r = 0; r < runs; r++) {
            std::mt19937_64 rng(atoll(v[4]) * 1000 + r);
            int64_t b = 0; int h = rng() % 7, k = rng() % E; int hole[M];
            for (int i = 0; i < M; i++) do hole[i] = rng() % W; while (i && hole[i] == hole[i - 1]);
            std::vector<float> memo(n * 7 * (M + 1) * (K + 1)); std::vector<uint32_t> mark(memo.size()); uint32_t now = 0;
            int q[K + 1];
            // best from here on: i pieces of q played, j holes dug
            auto leaf = [&](int64_t b, int h, int j) -> float {
                const int see = M - j;
                if (see >= told) { int64_t g = 0; for (int i = 0; i < told; i++) g = g * W + hole[j + i]; return judge[(b * tg + g) * 7 + h]; }
                // fewer holes in sight than the judge could use: average over the unseen ones
                float s = 0; int64_t many = ipow(W, told - see); double m = 0;
                for (int64_t u = 0; u < many; u++) {
                    int last = hole[M - 1]; bool ok = true; int64_t f = many / W, g = 0; for (int i = 0; i < see; i++) g = g * W + hole[j + i];
                    for (; f; f /= W) { int x = u / f % W; ok &= x != last; last = x; }
                    if (ok) s += judge[(b * tg + g * many + u) * 7 + h], m++;
                }
                return s / m;
            };
            auto each = [&](int64_t b, int p, int at_hole, auto f) {
                const uint64_t* at = &mv.at[(b * 7 + p) * (W + 1)];
                for (uint64_t i = at[0]; i < at[1]; i++) f(mv.to[i]);
                for (uint64_t i = at[1 + at_hole]; i < at[2 + at_hole]; i++) f(mv.to[i]);
            };
            auto go = [&](auto& self, int64_t b, int h, int j, int i) -> float {
                if (i == K) return leaf(b, h, j);
                if (j == M) return leaf(b, h, j) + float(rate) * (K - i);
                const size_t id = ((size_t(i) * (M + 1) + j) * 7 + h) * n + b;
                if (mark[id] == now) return memo[id];
                float best = -DEAD;
                for (int o = 0; o < 2; o++) { if (o && q[i] == h) break; each(b, o ? h : q[i], hole[j], [&](uint32_t e) { const bool d = e & Moves::DIG; best = std::max(best, d + self(self, e & ~Moves::DIG, o ? q[i] : h, j + d, i + 1)); }); }
                mark[id] = now; return memo[id] = best;
            };
            for (int64_t t = -100; t < steps / runs; t++) {
                const auto& all = turns[k]; const Turn y = all[rng() % all.size()];
                for (int i = 0; i < K - 1; i++) q[i] = queues[k].q[i]; q[K - 1] = K > 1 ? queues[y.then].q.back() : y.piece;
                int64_t G0 = 0, G1 = 0; for (int i = 0; i < M; i++) G0 = G0 * W + hole[i]; for (int i = 1; i < M; i++) G1 = G1 * W + hole[i];
                const int last = hole[M - 1]; now++;
                float top = -1e9, got = -1e9, real = 0; int64_t bb = -1; int hh = 0; bool dd = false;
                for (int o = 0; o < 2; o++) {
                    const int p = o ? h : y.piece, hold = o ? y.piece : h; if (o && p == hold) break;
                    each(b, p, hole[0], [&](uint32_t e) {
                        const bool d = e & Moves::DIG; const int64_t to = e & ~Moves::DIG; float x = 0;
                        if (!d) x = a[(to * G + G0) * Q + hold * E + y.then];
                        else { for (int z = 0; z < W; z++) if (z != last) x += a[(to * G + (M > 1 ? G1 * W + z : z)) * Q + hold * E + y.then]; x = x / (W - 1) + 1; }
                        const float s = exact ? x : d + go(go, to, hold, d, 1);
                        top = std::max(top, x); if (s > got) got = s, real = x, bb = to, hh = hold, dd = d;
                    });
                }
                k = y.then;
                if (bb < 0) { b = 0; if (t >= 0) dead[r]++; continue; }
                if (t >= 0) loss[r] += top - real, digs[r] += dd;
                b = bb, h = hh;
                if (dd) { for (int i = 1; i < M; i++) hole[i - 1] = hole[i]; int z; do z = rng() % W; while (z == last); hole[M - 1] = z; }
            }
        }
        const double N = double(steps / runs) * runs; double l = 0, l2 = 0, d = 0, e = 0;
        for (int r = 0; r < runs; r++) l += loss[r] / N, l2 += loss[r] * loss[r], d += digs[r] / N, e += dead[r] / N;
        if (exact) { rate = d - DEAD * e; hold_told = 1; told = M + 1; continue; }
        const double se = std::sqrt((l2 / runs - (l * N / runs) * (l * N / runs)) / (runs - 1)) / (N / runs);
        printf("%s,%d,%d,%d,%d,%s,%d,%.6f,%.6f,%.4f,%.4f,%.3f\n",
#ifdef BAG
            "bag",
#else
            "free",
#endif
            W, H, K, M, hold_told ? "Hold" : "-", told, l, se, 1 / rate, 1 / (rate - l), 100 * l / rate); fflush(stdout);
        if (!hold_told && !told) break;
    }
}
