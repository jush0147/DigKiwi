# Original study and GitHub publication

The 64 starts were drawn and played locally. The original Git transport returned an authentication error at publication, so the GitHub connector uploaded the objects and created a linear mirror. The GitHub commits have publication timestamps and different metadata. The full repository tree at each stage matches the corresponding local tree. The timestamps of publication are not proof of advance registration.

| Stage | Original local commit | GitHub commit | Shared tree |
|---|---|---|---|
| Freeze | `ed161581f2922841c273ffe0d4ecff7ac4db4800` | [a64bbf957d0533bf1d50f1f8766c0576deab6d22](https://github.com/jush0147/DigKiwi/commit/a64bbf957d0533bf1d50f1f8766c0576deab6d22) | `9db203fd4b163d436dd82a680513a573aa6ae41c` |
| Draw | `ba7c8ea27d543c0a6256e4d4e010133c64adfa9d` | [d31366bdae3b13a86c4509c0801a2a13c7d7441a](https://github.com/jush0147/DigKiwi/commit/d31366bdae3b13a86c4509c0801a2a13c7d7441a) | `3e47383857f08bf2cf136093d48bd4cbb8eb9f47` |
| Evidence | `c16627b51108668b6533f1be54fbb971c4756d75` | [614be5d98c20e9fa241d227327454f4c88561243](https://github.com/jush0147/DigKiwi/commit/614be5d98c20e9fa241d227327454f4c88561243) | `2198fd836733603b32c73fdc363f0d5a34001648` |

Both histories start at `8ba0695dca2d2cd6828596282dd878c87d278619`. This final publication adds only these notes, a restoration script and documentation links. No edits to strategy, draws, measurements or analysis.

## Verify a full checkout

Run from the repository root. The [restoration script](restore.py) uses Git's own object format and the identities already in the base commit. It checks the hash of each original commit before writing that commit object to the local Git database. It leaves all branches, tags, index and working files untouched. The full repeat consults the original freeze ID recorded in [draw.json](blind/draw.json), so run the script first in a checkout of the GitHub branch.

~~~bash
set -e
python3 research/late_branch/restore.py
git diff --exit-code ed161581 a64bbf957d0533bf1d50f1f8766c0576deab6d22
git diff --exit-code ba7c8ea2 d31366bdae3b13a86c4509c0801a2a13c7d7441a
git diff --exit-code c16627b5 614be5d98c20e9fa241d227327454f4c88561243
~~~

[Study](README.md) · [Reproduction](METHOD.md#reproduction)
