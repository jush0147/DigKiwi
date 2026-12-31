/* Exact Renewal-Reward DP for 100L Record Hunting under 5s (12/min) vs 10s (6/min) floor.
 * Reproduces #330/#335 calibrated walk (MEAN=183.1, S0=0.650, S1=0.4568) in C99 (< 0.2s).
 */
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define S0 0.650
#define S1 0.4568
#define MEAN 183.1
#define H 0.05
#define X_MIN 150.0
#define N_GRID 1300
#define MAX_T 180

static double X_GRID[N_GRID];
static int Z_IDX = 0;

static void init_grid(void) {
    double best = 1e9;
    for (int i = 0; i < N_GRID; i++) {
        X_GRID[i] = X_MIN + i * H;
        double d = fabs(X_GRID[i] - MEAN);
        if (d < best) { best = d; Z_IDX = i; }
    }
}

static double full_hit_prob(int T) {
    double sd = sqrt(S0 * S0 + S1 * S1 * 100.0);
    return 0.5 * (1.0 + erf((T + 0.5 - MEAN) / (sd * sqrt(2.0))));
}

static int make_kernel(int T, double *ker) {
    double s = S1 * sqrt(100.0 / (double)T);
    int rad = (int)(5.0 * s / H);
    double tot = 0.0;
    for (int k = -rad; k <= rad; k++) {
        double w = k * H;
        double v = exp(-(w * w) / (2.0 * s * s));
        ker[k + rad] = v;
        tot += v;
    }
    for (int j = 0; j < 2 * rad + 1; j++) ker[j] /= tot;
    return rad;
}

static void conv_edge(const double *V, double *out, const double *ker, int rad) {
    double v0 = V[0], vn = V[N_GRID - 1];
    int klen = 2 * rad + 1;
    for (int i = 0; i < N_GRID; i++) {
        double acc = 0.0;
        int base = i - rad;
        for (int j = 0; j < klen; j++) {
            int idx = base + j;
            double v = (idx < 0) ? v0 : ((idx >= N_GRID) ? vn : V[idx]);
            acc += v * ker[j];
        }
        out[i] = acc;
    }
}

typedef struct {
    double P;
    double t;
    double cut[MAX_T];
} Sol;

static void run_lam(int T, double floor_s, double pps, double start_s, double lam,
                    const double *ker, int rad, const double *end_P, Sol *sol) {
    double P[N_GRID], t[N_GRID], P2[N_GRID], t2[N_GRID];
    memcpy(P, end_P, sizeof(P));
    memset(t, 0, sizeof(t));
    double dt = 1.0 / pps;
    for (int n = T - 1; n >= 0; n--) {
        double rem_free = floor_s - start_s - n * dt;
        double free_t = rem_free > dt ? dt : (rem_free > 0.0 ? rem_free : 0.0);
        double step_t = dt - free_t;
        conv_edge(P, P2, ker, rad);
        conv_edge(t, t2, ker, rad);
        double max_go = 0.0;
        for (int i = 0; i < N_GRID; i++) {
            double ti = t2[i] + step_t;
            if (P2[i] >= lam * ti) {
                P[i] = P2[i];
                t[i] = ti;
                max_go = X_GRID[i];
            } else {
                P[i] = 0.0;
                t[i] = 0.0;
            }
        }
        sol->cut[n] = max_go;
    }
    sol->P = P[Z_IDX];
    sol->t = t[Z_IDX] + (floor_s > start_s ? floor_s : start_s);
}

static Sol solve_dp(int T, double floor_s, double pps, double start_s) {
    double ker[512], end_P[N_GRID];
    int rad = make_kernel(T, ker);
    double inv_s0 = 1.0 / (S0 * sqrt(2.0));
    for (int i = 0; i < N_GRID; i++) {
        end_P[i] = 0.5 * (1.0 + erf((T + 0.5 - X_GRID[i]) * inv_s0));
    }
    Sol sol;
    double lo = 0.0, hi = 1.0;
    while (hi > lo * 1.0002 + 1e-30) {
        double m = (lo > 0.0) ? sqrt(lo * hi) : hi * 0.25;
        run_lam(T, floor_s, pps, start_s, m, ker, rad, end_P, &sol);
        if (sol.P > m * sol.t) lo = m;
        else hi = m;
    }
    run_lam(T, floor_s, pps, start_s, lo, ker, rad, end_P, &sol);
    return sol;
}

static void eval_fixed(int T, const double *cuts, double floor_s, double pps, double start_s,
                       double *out_P, double *out_t) {
    double ker[512], end_P[N_GRID], P[N_GRID], t[N_GRID], P2[N_GRID], t2[N_GRID];
    int rad = make_kernel(T, ker);
    double inv_s0 = 1.0 / (S0 * sqrt(2.0));
    for (int i = 0; i < N_GRID; i++) {
        end_P[i] = 0.5 * (1.0 + erf((T + 0.5 - X_GRID[i]) * inv_s0));
    }
    memcpy(P, end_P, sizeof(P));
    memset(t, 0, sizeof(t));
    double dt = 1.0 / pps;
    for (int n = T - 1; n >= 0; n--) {
        double rem_free = floor_s - start_s - n * dt;
        double free_t = rem_free > dt ? dt : (rem_free > 0.0 ? rem_free : 0.0);
        double step_t = dt - free_t;
        conv_edge(P, P2, ker, rad);
        conv_edge(t, t2, ker, rad);
        double c = cuts[n] + 1e-9;
        for (int i = 0; i < N_GRID; i++) {
            if (X_GRID[i] <= c) {
                P[i] = P2[i];
                t[i] = t2[i] + step_t;
            } else {
                P[i] = 0.0;
                t[i] = 0.0;
            }
        }
    }
    *out_P = P[Z_IDX];
    *out_t = t[Z_IDX] + (floor_s > start_s ? floor_s : start_s);
}

static int first_cut(const Sol *s, int T) {
    for (int i = 0; i < T; i++) if (s->cut[i] < 214.0) return i;
    return T;
}

int main(void) {
    init_grid();
    int targets[] = {172, 170, 165, 160, 156};
    double ppss[] = {4.0, 5.0, 6.0, 8.0, 10.0, 12.0};
    double starts[] = {2.0, 1.0, 0.5};

    printf("=== 1. Parity Check vs Opus #330/#335 (floor=10s, start=2.0s, 4 PPS) ===\n");
    for (int ti = 2; ti < 5; ti++) {
        int T = targets[ti];
        double full = full_hit_prob(T);
        Sol s10 = solve_dp(T, 10.0, 4.0, 2.0);
        printf("  T=%d (10s, 4PPS): t=%.2fs/try, keep=%.1f%%, first_cut=L%d, perfect_gap=%.2fx\n",
               T, s10.t, 100.0 * s10.P / full, first_cut(&s10, T), (full / 10.0) / (s10.P / s10.t));
    }

    printf("\n=== 2. NEW 5s Floor (12/min) vs OLD 10s Floor (6/min) at 4 PPS (start=2.0s) ===\n");
    for (int ti = 0; ti < 5; ti++) {
        int T = targets[ti];
        double full = full_hit_prob(T);
        Sol s10 = solve_dp(T, 10.0, 4.0, 2.0);
        Sol s5  = solve_dp(T, 5.0,  4.0, 2.0);
        double Ps, ts;
        eval_fixed(T, s10.cut, 5.0, 4.0, 2.0, &Ps, &ts);
        double h10 = s10.P / s10.t, h5 = s5.P / s5.t, hs = Ps / ts;
        printf("  T=%d: 10s=%.2fs (keep %4.1f%%, cut@L%2d) -> 5s_opt=%.2fs (keep %4.1f%%, cut@L%2d) | 5s/10s=%.3fx | stale_10s_at_5s=%.3fx (loses %.1f%%!)\n",
               T, s10.t, 100.0 * s10.P / full, first_cut(&s10, T),
               s5.t, 100.0 * s5.P / full, first_cut(&s5, T),
               h5 / h10, hs / h10, 100.0 * (1.0 - hs / h5));
    }

    printf("\n=== 3. Speed Scaling under NEW 5s Floor vs OLD 10s Floor ===\n");
    for (int si = 0; si < 3; si++) {
        double st = starts[si];
        printf("\n--- Start Overhead = %.1fs ---\n", st);
        for (int ti = 2; ti < 5; ti++) {
            int T = targets[ti];
            double full = full_hit_prob(T);
            Sol s10_4 = solve_dp(T, 10.0, 4.0, st);
            Sol s5_4  = solve_dp(T, 5.0,  4.0, st);
            double h10_4 = s10_4.P / s10_4.t;
            double h5_4  = s5_4.P  / s5_4.t;
            printf("  Target T=%d (10s@4PPS=1.00x; 5s@4PPS=%.2fx):\n", T, h5_4 / h10_4);
            for (int pi = 0; pi < 6; pi++) {
                double pps = ppss[pi];
                Sol s5  = solve_dp(T, 5.0,  pps, st);
                Sol s10 = solve_dp(T, 10.0, pps, st);
                double h5 = s5.P / s5.t, h10 = s10.P / s10.t;
                printf("    %4.0f PPS: 5s=%.2fx of 5s@4PPS (%.2fx of 10s@4PPS, t=%.2fs, keep=%4.1f%%, cut@L%2d) | 10s=%.2fx of 10s@4PPS\n",
                       pps, h5 / h5_4, h5 / h10_4, s5.t, 100.0 * s5.P / full, first_cut(&s5, T), h10 / h10_4);
            }
        }
    }

    printf("\n=== 4. Ready-to-Use 5s Optimal Abort Thresholds (leave if expected_final > thr, start=2.0s) ===\n");
    int locks[] = {12, 16, 20, 24, 32, 40, 60, 80, 100, 120};
    double show_pps[] = {4.0, 6.0, 8.0};
    for (int pi = 0; pi < 3; pi++) {
        double pps = show_pps[pi];
        printf("\n  [5s floor, %.0f PPS, start=2.0s]:\n", pps);
        for (int ti = 2; ti < 5; ti++) {
            int T = targets[ti];
            Sol s5 = solve_dp(T, 5.0, pps, 2.0);
            printf("    T=%d:", T);
            for (int li = 0; li < 10; li++) {
                int n = locks[li];
                if (n < T && s5.cut[n] < 214.0) printf(" L%d:%.1f", n, s5.cut[n]);
            }
            printf("\n");
        }
    }

    /* Export compact JSON tables */
    FILE *fp = fopen("research/five_sec_dp/rule_5s.json", "w");
    if (fp) {
        fprintf(fp, "{\n  \"meta\": {\"floor_s\": 5.0, \"fit\": [-8.370, 1.8660, 1.363], \"mean\": %.1f, \"s0\": %.3f, \"s1\": %.4f},\n  \"tables\": {\n", MEAN, S0, S1);
        int first_tbl = 1;
        double j_starts[] = {1.0, 2.0};
        for (int si = 0; si < 2; si++) {
            for (int pi = 0; pi < 3; pi++) {
                if (!first_tbl) fprintf(fp, ",\n");
                first_tbl = 0;
                fprintf(fp, "    \"pps%.0f_start%.0fs\": {\n", show_pps[pi], j_starts[si]);
                int jt[] = {156, 160, 165, 170, 172, 175};
                for (int ti = 0; ti < 6; ti++) {
                    int T = jt[ti];
                    Sol s = solve_dp(T, 5.0, show_pps[pi], j_starts[si]);
                    fprintf(fp, "      \"%d\": [", T);
                    for (int n = 0; n < T; n++) {
                        fprintf(fp, "%s%.2f", n ? "," : "", s.cut[n]);
                    }
                    fprintf(fp, "]%s\n", ti < 5 ? "," : "");
                }
                fprintf(fp, "    }");
            }
        }
        fprintf(fp, "\n  }\n}\n");
        fclose(fp);
        printf("\nExported research/five_sec_dp/rule_5s.json\n");
    }
    return 0;
}
