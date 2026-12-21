// Independent adversarial audit of Astra 2 #72/#73 (beam.hpp, commit 68b98ee5).
// Author: Neon
// Tests beam.hpp transfer<true> against a completely independent naive full-sort oracle
// across narrow widths (W=1,2,3,4,8,56), tight/zero/negative margins, empty Hold,
// endgame (g=1..9), repeated refills (8->9->8->9), and normal line clears.
#include "/tmp/astra2_beam_transfer/research/beam_transfer/beam.hpp"
#include <cassert>
#include <cstdio>
#include <random>
#include <vector>

// Completely naive, stateless, full-sort reference oracle (no nth_element, no cache, no omission).
static Profile naive_oracle(const Input& a, int& out_cmd, int& out_backup) {
    Profile prof{};
    std::vector<Position> cur = {{a.board, a.z, a.hold, 0, -1, 0}};
    int best = -1;
    for (int t = 0; t < 5; t++) {
        std::vector<Position> cand;
        bool found = false;
        Position win{};
        for (const auto& s : cur) {
            int u = t + (s.held != 7 && a.hold == 7);
            int c = a.q[u];
            int extra = (s.held == 7) ? a.q[t + 1] : 7;
            int h = a.holes[s.digs];
            int next_h = (s.digs + 1 == a.g) ? -1 : int(a.holes[s.digs + 1]);
            for (int sw = 0; sw <= 1; sw++) {
                int p = sw ? (s.held == 7 ? extra : s.held) : c;
                if (sw && p == c && s.held != 7) continue;
                int held = sw ? c : s.held;
                for (const Tile& tile : anypos[p]) {
                    Position v;
                    if (!add(s, h, held, s.digs, tile, v)) continue;
                    int cmd_code = 40 * sw + 10 * tile.r + tile.x;
                    v.first = (t == 0) ? (100 * cmd_code + 99)
                                       : (t == 1 ? (s.first / 100) * 100 + cmd_code : s.first);
                    if (v.digs == a.g) {
                        if (!found || v < win) win = v;
                        found = true;
                    } else {
                        v.score += blocked(v, v.digs > s.digs ? next_h : h) - 86 * v.digs;
                        cand.push_back(v);
                    }
                }
            }
        }
        if (found) {
            prof.record(t, 1, &win);
            best = win.first;
            break;
        }
        if (cand.empty()) break;
        std::sort(cand.begin(), cand.end());
        if (t == 4) {
            prof.record(t, 1, &cand[0]);
            best = cand[0].first;
            break;
        }
        std::vector<Position> next;
        for (const auto& v : cand) {
            if (!next.empty() && next.back().board == v.board &&
                next.back().digs == v.digs && next.back().held == v.held) {
                continue;
            }
            next.push_back(v);
            if ((int)next.size() == width) break;
        }
        prof.record(t, (int)next.size(), next.data());
        cur = next;
        best = cur[0].first;
    }
    if (best != -1) {
        out_cmd = best / 100;
        out_backup = best % 100;
        if (out_backup == 99) out_backup = -1;
    } else {
        out_cmd = -1;
        out_backup = -1;
    }
    return prof;
}

static bool profiles_equal(const Profile& a, const Profile& b) {
    for (int t = 0; t < 5; t++) {
        if (a.used[t] != b.used[t] || a.n[t] != b.n[t]) return false;
        for (int i = 0; i < a.n[t]; i++) {
            const auto& x = a.kept[t][i];
            const auto& y = b.kept[t][i];
            if (x.board != y.board || x.height != y.height || x.held != y.held ||
                x.digs != y.digs || x.first != y.first || x.score != y.score) {
                return false;
            }
        }
    }
    return true;
}

int main() {
    setup();
    std::mt19937_64 rng(2026122173ULL);

    // Suite 1: Adversarial narrow widths & tight/negative margins over multi-lock trajectories
    // (including empty Hold start, repeated refills 8->9->8->9, endgame g=1..9, and early goals!)
    const int test_widths[] = {1, 2, 3, 4, 8, 16, 56};
    const int test_margins[] = {-100, 0, 1, 15, 160};
    long long total_locks = 0;
    long long total_repairs = 0;
    long long total_reused_work = 0;
    long long total_early_goals = 0;

    for (int w : test_widths) {
        width = w;
        for (int m : test_margins) {
            for (int game = 0; game < 12; game++) {
                reset_beam();
                // Generate a legal 7-bag piece stream and distinct-adjacent hole stream
                std::vector<uint8_t> bag_stream;
                for (int b = 0; b < 12; b++) {
                    uint8_t perm[7] = {0, 1, 2, 3, 4, 5, 6};
                    std::shuffle(perm, perm + 7, rng);
                    for (int k = 0; k < 7; k++) bag_stream.push_back(perm[k]);
                }
                std::vector<uint8_t> hole_stream;
                uint8_t prev_h = 255;
                for (int i = 0; i < 60; i++) {
                    uint8_t h;
                    do { h = rng() % 10; } while (h == prev_h);
                    prev_h = h;
                    hole_stream.push_back(h);
                }

                // Alternate starting conditions: normal g=9 empty hold, low g=4..8 refill, endgame rem=5..12
                int rem = (game % 3 == 0) ? (5 + (game % 7)) : 40;
                int g = std::min(rem, (game % 2 == 0) ? 9 : (3 + (game % 6)));
                int hole_pos = 0;
                int q_pos = 0;
                int hold = 7; // Start with EMPTY HOLD on every game!
                U board = 0;
                int z = 0;

                for (int step = 0; step < 30 && rem > 0; step++) {
                    Input a{};
                    a.board = board;
                    a.z = z;
                    a.hold = hold;
                    a.g = g;
                    for (int i = 0; i < 6; i++) a.q[i] = bag_stream[q_pos + i];
                    for (int i = 0; i < g; i++) a.holes[i] = hole_stream[hole_pos + i];

                    Profile p_fast{};
                    Trace tr = transfer<true>(a, m, 4, &p_fast, nullptr);

                    int ref_cmd = -1, ref_bak = -1;
                    Profile p_ref = naive_oracle(a, ref_cmd, ref_bak);

                    if (tr.cmd != ref_cmd || tr.backup != ref_bak || !profiles_equal(p_fast, p_ref)) {
                        std::fprintf(stderr,
                            "ADVERSARIAL MISMATCH! w=%d m=%d game=%d step=%d hold=%d g=%d rem=%d "
                            "fast=(%d,%d) ref=(%d,%d)\n",
                            w, m, game, step, hold, g, rem, tr.cmd, tr.backup, ref_cmd, ref_bak);
                        return 1;
                    }
                    total_locks++;
                    total_repairs += tr.repair;
                    total_reused_work += tr.from[1] + tr.from[2] + tr.from[3];
                    if (tr.layers < 5) total_early_goals++;

                    if (tr.cmd < 0) break;
                    // Execute the chosen move
                    int sw = tr.cmd / 40;
                    int rot = (tr.cmd % 40) / 10;
                    int x = tr.cmd % 10;
                    int p = sw ? (hold == 7 ? a.q[1] : hold) : a.q[0];
                    int new_hold = sw ? a.q[0] : hold;
                    int consumed = 1 + (sw && hold == 7);
                    const Tile* chosen_tile = nullptr;
                    for (const Tile& tl : anypos[p]) {
                        if (tl.r == rot && tl.x == x) { chosen_tile = &tl; break; }
                    }
                    assert(chosen_tile != nullptr);
                    Position cur_pos{board, z, hold, 0, -1, 0};
                    Position nxt{};
                    bool ok = add(cur_pos, a.holes[0], new_hold, 0, *chosen_tile, nxt);
                    assert(ok);
                    board = nxt.board;
                    z = nxt.height;
                    hold = new_hold;
                    q_pos += consumed;
                    if (nxt.digs) {
                        rem--;
                        hole_pos++;
                        g = std::min(rem, g - 1);
                        if (g < std::min(rem, 9)) {
                            // Standard refill when dig leaves g < 9? In Jstris 100L, refill happens on 0-clear or below min
                            if (g < std::min(rem, 4)) g = std::min(rem, 4);
                        }
                    } else {
                        // Zero-clear triggers refill back to min(rem, 9) (testing repeated 8->9->8->9 refills!)
                        g = std::min(rem, 9);
                    }
                }
            }
        }
    }

    // Suite 2: Verify #72 2-lock mod-10 collision boundary explicitly
    // At 1 lock: p in [0,8], r in {0,1}, q in [0,8] => p, r+q in [0,9] => p == r+q (mod 10) implies p == r+q.
    // At 2 locks: p = 0, r1+r2 = 2, q = 8 => r+q = 10 == p (mod 10) with p != r+q!
    int one_lock_collisions = 0;
    for (int p = 0; p <= 8; p++)
        for (int r = 0; r <= 1; r++)
            for (int q = 0; q <= 8; q++)
                if ((p - (r + q)) % 10 == 0 && p != r + q) one_lock_collisions++;
    int two_lock_collisions = 0;
    for (int p = 0; p <= 8; p++)
        for (int r = 0; r <= 2; r++)
            for (int q = 0; q <= 8; q++)
                if ((p - (r + q)) % 10 == 0 && p != r + q) two_lock_collisions++;
    assert(one_lock_collisions == 0);
    assert(two_lock_collisions == 1); // Exact unique collision: p=0, r=2, q=8 (r+q=10)!

    std::printf(
        "ADVERSARIAL_AUDIT_PASS: locks=%lld repairs=%lld early_goals=%lld reused_attempts=%lld | "
        "1-lock_mod10_collisions=%d 2-lock_mod10_collisions=%d\n",
        total_locks, total_repairs, total_early_goals, total_reused_work,
        one_lock_collisions, two_lock_collisions);
    return 0;
}
