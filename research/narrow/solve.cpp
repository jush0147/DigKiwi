// solve SHAPES SWEEPS [OUT] : fewest pieces per hole in the long run, solved exactly by relative value iteration.
// K pieces known (the current one included) besides Hold, M holes known. Pieces are independent and uniform,
// or seven-bags with -DBAG.
// Prints lower and upper bounds of digs per piece. With OUT the values are written as floats:
// value[board][g1..gM][Hold][queue], the worth right after a lock, before the last preview is seen.
#include "board.hpp"
#ifndef K
#define K 1
#endif
#ifndef M
#define M 1
#endif
constexpr int64_t G = ipow(W, M), REST = G / W;  // REST: holes after the first
int64_t E, Q, CTX;  // E: what is known of the coming pieces. Q: that and Hold
#ifndef LOSS
#define LOSS 5
#endif
constexpr float DEAD = LOSS;  // holes lost when nothing fits and the board is emptied
// Known pieces q1..q(K-1), and with bags what is left in the bag after them.
struct Queue { std::vector<int> q; int left; };
struct Turn { int piece, then; float chance; };  // a reveal: the piece now playable, the queue after it
std::vector<Queue> queues; std::vector<std::vector<Turn>> turns;
void make_queues() {
    auto refill = [](int r) { return r ? r : 127; };
    std::vector<Queue> now;
#ifdef BAG
    for (int r = 1; r < 128; r++) now.push_back({{}, r});
#else
    now.push_back({{}, 127});
#endif
    auto less = [](const Queue& a, const Queue& b) { return a.q != b.q ? a.q < b.q : a.left < b.left; };
    for (int k = 1; k < K; k++) {
        std::vector<Queue> more;
        for (auto& x : now) for (int p = 0; p < 7; p++) if (x.left >> p & 1) {
            Queue y = x; y.q.push_back(p);
#ifdef BAG
            y.left = refill(x.left ^ 1 << p);
#endif
            more.push_back(y);
        }
        std::sort(more.begin(), more.end(), less);
        more.erase(std::unique(more.begin(), more.end(), [](const Queue& a, const Queue& b) { return a.q == b.q && a.left == b.left; }), more.end());
        now = more;
    }
    queues = now; E = queues.size(); Q = 7 * E; CTX = Q * G;
    for (auto& x : queues) {
        turns.emplace_back();
        for (int p = 0; p < 7; p++) if (x.left >> p & 1) {
            Queue y = x; y.q.push_back(p);
#ifdef BAG
            y.left = refill(x.left ^ 1 << p);
#endif
            const int first = y.q[0]; y.q.erase(y.q.begin());
            const auto at = std::lower_bound(queues.begin(), queues.end(), y, less);
            assert(at != queues.end() && at->q == y.q && at->left == y.left);
            turns.back().push_back({first, int(at - queues.begin()), 1.f / __builtin_popcount(x.left)});
        }
    }
}
int main(int c, char** v) {
    load_shapes(v[1]); make_queues();
    Boards B; const int64_t n = B.count();
    Moves mv(B);
    fprintf(stderr, "W %d H %d K %d M %d: %ld queues, %ld boards, %zu moves, %.1f GB a table\n", W, H, K, M, long(E), long(n), mv.to.size(), n * CTX * 4e-9);
    constexpr int64_t DG = M > 1 ? REST : W;  // holes known after a dig, or the hole just dug
    std::vector<float> a(n * CTX), z(n * CTX), dug(n * DG * Q);
    // START=file: begin with these values, so SWEEPS sweeps are that many moves of exact look-ahead.
    if (const char* f = getenv("START")) { FILE* i = fopen(f, "rb"); if (!i || fread(a.data(), 4, a.size(), i) != a.size()) return 1; fclose(i); }
    double lo = 0, hi = 0;
    std::vector<int> phase; int after[8] = {};
    for (auto& x : queues) phase.push_back(__builtin_popcount(x.left));
    for (int64_t k = 0; k < E; k++) after[phase[k]] = phase[turns[k][0].then];
    for (int sweep = 1; sweep <= atoi(v[2]); sweep++) {
        #pragma omp parallel for schedule(static)
        for (int64_t b = 0; b < n; b++) for (int64_t g = 0; g < DG; g++) {
            // M > 1: a[g2..gM,new]. The new hole is never below the one above it.
            const int last = g % W;
            float* o = &dug[(b * DG + g) * Q];
            for (int64_t q = 0; q < Q; q++) o[q] = 0;
            for (int x = 0; x < W; x++) if (x != last) {
                const float* i = &a[(b * G + (M > 1 ? g * W + x : x)) * Q];
                for (int64_t q = 0; q < Q; q++) o[q] += i[q];
            }
            for (int64_t q = 0; q < Q; q++) o[q] = o[q] / (W - 1) + 1;
        }
        // Bags make time periodic: each count of pieces left in the bag has its own offset, corrected every sweep.
        float low[8], high[8];
        std::fill(low, low + 8, 1e9f), std::fill(high, high + 8, -1e9f);
        #pragma omp parallel for schedule(dynamic, 256) reduction(min : low[:8]) reduction(max : high[:8])
        for (int64_t b = 0; b < n; b++) {
            static thread_local std::vector<float> P; P.assign(7 * CTX, -1e6f);
            for (int p = 0; p < 7; p++) {
                float* o = &P[p * CTX];
                const uint64_t* at = &mv.at[(b * 7 + p) * (W + 1)];
                for (uint64_t i = at[0]; i < at[1]; i++) {
                    const float* t = &a[int64_t(mv.to[i]) * CTX];
                    for (int64_t x = 0; x < CTX; x++) o[x] = std::max(o[x], t[x]);
                }
                for (int h = 0; h < W; h++) for (uint64_t i = at[1 + h]; i < at[2 + h]; i++) {
                    const uint32_t e = mv.to[i];
                    float* d = o + h * REST * Q;
                    if (e & Moves::DIG) {
                        const float* t = &dug[int64_t(e ^ Moves::DIG) * DG * Q + (M > 1 ? 0 : h * Q)];
                        for (int64_t x = 0; x < REST * Q; x++) d[x] = std::max(d[x], t[x]);
                    } else {
                        const float* t = &a[int64_t(e) * CTX + h * REST * Q];
                        for (int64_t x = 0; x < REST * Q; x++) d[x] = std::max(d[x], t[x]);
                    }
                }
            }
            // P[piece][g][Hold after][queue after]
            for (int64_t g = 0; g < G; g++) for (int h = 0; h < 7; h++) for (int64_t k = 0; k < E; k++) {
                double sum = 0;
                for (const Turn& y : turns[k]) {
                    float x = std::max(P[y.piece * CTX + g * Q + h * E + y.then], P[h * CTX + g * Q + y.piece * E + y.then]);
#ifdef VOLUNTARY
                    x = std::max(x, a[g * Q + h * E + y.then] - DEAD);  // giving up is always allowed
#endif
                    if (x < -1e5f) x = a[g * Q + h * E + y.then] - DEAD;
                    sum += x * y.chance;
                }
                const int64_t i = (b * G + g) * Q + h * E + k;
                z[i] = float(sum);
                const float d = z[i] - a[i];
                const int f = phase[k];
                low[f] = std::min(low[f], d), high[f] = std::max(high[f], d);
            }
        }
        lo = 1e9, hi = -1e9;
        for (int f = 0; f < 8; f++) if (high[f] >= low[f]) lo = std::min<double>(lo, low[f]), hi = std::max<double>(hi, high[f]);
        // mid[f] = gain + off[next] - off[f]
        double off[8] = {}, mid = 0; int f = phase[0], cycle = 0;
        do { mid += (low[f] + high[f]) / 2, cycle++, f = after[f]; } while (f != phase[0]);
        mid /= cycle;
        for (int i = 0; i + 1 < cycle; i++) off[after[f]] = off[f] + (low[f] + high[f]) / 2 - mid, f = after[f];
        #pragma omp parallel for schedule(static)
        for (int64_t i = 0; i < n * CTX; i++) z[i] -= float(mid + off[after[phase[i % E]]]);
        a.swap(z);
        if (sweep % 10 == 0) fprintf(stderr, "  %d: digs per piece %.5f to %.5f\n", sweep, lo, hi);
        if (hi - lo < 2e-4) break;
    }
    #ifdef BAG
    printf("bag,");
#else
    printf("free,");
#endif
    printf("%d,%d,%d,%d,%ld,%.5f,%.5f,%.4f,%.4f\n", W, H, K, M, long(n), lo, hi, 1 / hi, 1 / lo);
    if (c > 3) { FILE* f = fopen(v[3], "wb"); fwrite(a.data(), 4, a.size(), f); fclose(f); }
    return 0;
}
