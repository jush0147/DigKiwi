// play SHAPES TRUE STEPS SEED [GUESS] > board weights
// Plays by the values in GUESS (TRUE if left out) and charges every move its loss against the exact values.
// By the performance difference identity: digs per piece = exact gain - mean loss. Prints it on stderr.
// Writes for every board: times left behind, times offered within one hole of the best.
#define main solve_main
#include "solve.cpp"
#undef main
#include <random>
std::vector<float> load(const char* f, int64_t n) {
    std::vector<float> a(n); FILE* i = fopen(f, "rb"); assert(i && fread(a.data(), 4, n, i) == size_t(n)); fclose(i); return a;
}
int main(int c, char** v) {
    load_shapes(v[1]); make_queues();
    Boards B; const int64_t n = B.count(); Moves mv(B);
    const std::vector<float> a = load(v[2], n * CTX), g = c > 5 ? load(v[5], n * CTX) : std::vector<float>();
    const std::vector<float>& s = c > 5 ? g : a;
    const int64_t steps = atoll(v[3]); const int runs = 64;
    std::vector<double> loss(runs), digs(runs), dead(runs), opened(runs), blank(runs), high(runs);
    std::vector<uint32_t> left(n), offered(n);
    #pragma omp parallel for schedule(dynamic)
    for (int r = 0; r < runs; r++) {
        std::mt19937_64 rng(atoll(v[4]) * 1000 + r);
        int64_t b = 0; int h = rng() % 7, k = rng() % E; int hole[M + 1];
        for (int i = 0; i < M; i++) do hole[i] = rng() % W; while (i && hole[i] == hole[i - 1]);
        for (int64_t t = -200; t < steps / runs; t++) {
            const auto& all = turns[k]; const Turn y = all[rng() % all.size()];
            int64_t G0 = 0, G1 = 0; for (int i = 0; i < M; i++) G0 = G0 * W + hole[i]; for (int i = 1; i < M; i++) G1 = G1 * W + hole[i];
            const int last = hole[M - 1];
            struct Pick { float got, real; int64_t b; int hold; bool dig; } best{-1e9, 0, 0, 0, false}; float top = -1e9;
            static thread_local std::vector<Pick> seen; seen.clear();
            for (int q = 0; q < 2; q++) {
                const int p = q ? h : y.piece, hold = q ? y.piece : h;
                if (q && p == hold) break;
                const uint64_t* at = &mv.at[(b * 7 + p) * (W + 1)];
                auto look = [&](uint32_t e) {
                    Pick x{0, 0, int64_t(e & ~Moves::DIG), hold, bool(e & Moves::DIG)};
                    if (!x.dig) { const int64_t i = (x.b * G + G0) * Q + hold * E + y.then; x.got = s[i], x.real = a[i]; }
                    else {
                        for (int z = 0; z < W; z++) if (z != last) { const int64_t i = (x.b * G + (M > 1 ? G1 * W + z : z)) * Q + hold * E + y.then; x.got += s[i], x.real += a[i]; }
                        x.got = x.got / (W - 1) + 1, x.real = x.real / (W - 1) + 1;
                    }
                    top = std::max(top, x.real); if (x.got > best.got) best = x;
                    seen.push_back(x);
                };
                for (uint64_t i = at[0]; i < at[1]; i++) look(mv.to[i]);
                for (uint64_t i = at[1 + hole[0]]; i < at[2 + hole[0]]; i++) look(mv.to[i]);
            }
            k = y.then;
            const bool on = t >= 0;
            if (seen.empty()) { b = 0; if (on) dead[r]++; continue; }
            if (on) {
                loss[r] += top - best.real, digs[r] += best.dig;
                #pragma omp atomic
                left[best.b]++;
                for (auto& x : seen) if (x.real > top - 1) {
                    #pragma omp atomic
                    offered[x.b]++;
                }
                int rows = 0; while (best.b >= B.offset[rows + 1]) rows++;
                high[r] += rows; U u = B.rows(best.b); blank[r] += rows * W - __builtin_popcountll(uint64_t(u)) - __builtin_popcountll(uint64_t(u >> 64));
            }
            b = best.b, h = best.hold;
            if (best.dig) { for (int i = 1; i < M; i++) hole[i - 1] = hole[i]; int z; do z = rng() % W; while (z == last); hole[M - 1] = z; }
        }
    }
    const double N = double(steps / runs) * runs;
    auto mean = [&](const std::vector<double>& x) { double m = 0; for (double y : x) m += y; return m / N; };
    auto se = [&](const std::vector<double>& x) { double m = mean(x), q = 0, w = N / runs; for (double y : x) q += (y / w - m) * (y / w - m); return std::sqrt(q / runs / (runs - 1)); };
    fprintf(stderr, "loss %.6f %.6f digs %.6f %.6f dead %.7f rows %.4f empty %.4f\n", mean(loss), se(loss), mean(digs), se(digs), mean(dead), mean(high), mean(blank));
    fwrite(left.data(), 4, n, stdout); fwrite(offered.data(), 4, n, stdout);
}
