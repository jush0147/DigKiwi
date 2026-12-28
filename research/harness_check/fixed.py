"""fixed.py < blind_96_jstris180.csv     Every fourth start of the corrected #264 (7598f8f5) again through the shipped engine: the same number of pieces?"""
import sys
b = {l.split(',')[1]: int(l.split(',')[5]) for l in sys.stdin if l[0].isdigit()}
a = [l.strip().split(',') for l in open('research/harness_check/shipped-264.csv')]
print(f'{len(a)} games, {sum(b[x[1]] == int(x[2]) for x in a)} the same; mean {sum(int(x[2]) for x in a) / len(a):.2f} here, {sum(b.values()) / len(b):.2f} over all {len(b)}')
