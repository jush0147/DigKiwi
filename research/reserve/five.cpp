// Count a necessary condition for 115. This is an offline finite language
// computation with no game input. The first five dig columns are public.
#include <algorithm>
#include <array>
#include <bitset>
#include <cassert>
#include <cstdint>
#include <iostream>
#include <map>
#include <string>
#include <vector>

using namespace std;
using U = uint64_t;
constexpr int Bags = 4800;
using Support = bitset<Bags>;
constexpr U row = 1023;
constexpr int depth = 5;
vector<U> form[128][10];
map<string, Support> source;
vector<Support> accepted(100000);
array<bool, 100000> seen;
vector<int> reached;
string word;

void choices(string bag, int i, char held, string prefix, int digs, int id) {
    if (digs == depth) {
        source[prefix].set(id);
        return;
    }
    assert(i < 7);
    choices(bag, i + 1, held, prefix + bag[i], digs + (bag[i] != 'O'), id);
    choices(bag, i + 1, bag[i], prefix + held, digs + (held != 'O'), id);
}

inline U clear_full(U cap) {
    // A dig touches the first three ordinary rows at most. An O can be
    // the only preparation, so the two rows above those start empty.
    for (int r = 20; r >= 0; r -= 10) {
        if (((cap >> r) & row) == row) {
            cap = (cap & ((U(1) << r) - 1)) | ((cap >> (r + 10)) << r);
        }
    }
    return cap;
}

void extend(U cap, int index, int key, int last) {
    if (index == int(word.size())) {
        if (!seen[key]) {
            seen[key] = true;
            reached.push_back(key);
        }
        return;
    }
    int p = word[index];
    if (p == 'O') {
        assert(cap < (U(1) << 30));
        for (int x = 0; x < 9; ++x) {
            U foot = U(3) << x;
            for (int r = 0; r <= 30; r += 10) {
                if (r && !(cap & (foot << (r - 10)))) continue;
                U add = (foot | (foot << 10)) << r;
                if (!(cap & add)) extend(clear_full(cap | add), index + 1, key, last);
            }
        }
        return;
    }
    for (int x = 0; x < 10; ++x) {
        if (x == last) continue;
        for (U add : form[p][x]) {
            if (!(add & cap)) extend(clear_full(cap | add), index + 1, 10 * key + x, x);
        }
    }
}

int main() {
    // The Python audit derives these masks independently from guideline.json.
    char p;
    int x, n = 0;
    U add;
    while (cin >> p >> x >> add) {
        assert(0 <= x && x < 10 && (add & (U(1) << x)) && add < (U(1) << 30));
        auto &f = form[int(p)][x];
        if (find(f.begin(), f.end(), add) == f.end()) f.push_back(add);
        ++n;
    }
    assert(n == 116);
    string bag = "IJLOSTZ";
    int id = 0;
    do {
        if (bag.substr(0,2) == "SZ" || bag.substr(0,2) == "ZS") continue;
        choices(bag, 1, bag[0], "", 0, id++);
    } while (next_permutation(bag.begin(), bag.end()));
    assert(id == Bags);
    for (const auto &[key, bags] : source) {
        word = key;
        reached.clear();
        extend(0, 0, 0, -1);
        for (int k : reached) {
            accepted[k] |= bags;
            seen[k] = false;
        }
    }
    cerr << source.size() << " words\n";
    for (int k = 0; k < 100000; ++k) {
        if (accepted[k].none()) continue;
        cout << k << ' ' << accepted[k].count();
        if (k % 997 == 0) cout << ' ' << accepted[k];
        cout << '\n';
    }
}
