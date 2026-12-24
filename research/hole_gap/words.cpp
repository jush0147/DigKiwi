// words SHAPES : checks the two theorems of THEORY.md with the exact engine of gap.cpp.
#define main gap_main
#include "gap.cpp"
#undef main
int main(int, char** v) {
    load_shapes(v[1]); tiles(); P = 2; mode = 0;
    pow7[0] = 1; for (int i = 1; i < 9; i++) pow7[i] = pow7[i - 1] * 7;
    puts("ordered pairs of pieces that dig a then b at once (rows a, columns b)");
    for (int a = 0; a < 10; a++) {
        for (int b = 0; b < 10; b++) {
            int n = 0;
            if (a != b) for (auto x : solve(0, 1 + a + 11 * (1 + b), 2)) n += __builtin_popcountll(x);
            printf("%4d", n);
        }
        puts("");
    }
    // Every order of the first five pieces: fewest locks against the supply bound (two non-O pieces locked).
    long tight = 0, above = 0, below = 0, near = 0, near_above = 0, all = 0;
    for (int a = 0; a < 10; a++) for (int b = 0; b < 10; b++) if (a != b) {
        bool far = abs(a - b) >= 3 && a % 9 && b % 9;
        for (int u = 0; u < pow7[5]; u++) {
            int src[5]; for (int i = 0; i < 5; i++) src[i] = u / pow7[4 - i] % 7;
            int c = 5, s = 5;
            for (int l = 2; l <= 4 && c == 5; l++) {
                const Bits& w = solve(0, 1 + a + 11 * (1 + b), l);
                for (int pick = 0; pick < 1 << l; pick++) {
                    int h = src[0], word = 0, useful = 0;
                    for (int i = 0; i < l; i++) { int t = src[i + 1]; if (pick >> i & 1) std::swap(t, h); word = word * 7 + h; useful += h != 3; h = t; }
                    if (useful >= 2) s = std::min(s, l);
                    if (w[word / 64] >> (word % 64) & 1) c = std::min(c, l);
                }
            }
            all++; if (c < s) below++;
            if (far) (c == s ? tight : above)++;
            if (abs(a - b) == 1) near++, near_above += c > s;
        }
    }
    printf("all %ld, below the supply bound %ld; inner pairs three apart: equal %ld, above %ld; neighbours: %ld, above %ld\n", all, below, tight, above, near, near_above);
}
