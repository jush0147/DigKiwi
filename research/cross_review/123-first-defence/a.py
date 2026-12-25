import csv,itertools,statistics as s
for f in ('fan10','fan3'):
    print(f,list(csv.reader(open(f'findings/fan/{f}.csv')))[:2])
