"""Descriptive summaries of re-entry and first-layer overlap. No re-sampling."""
import csv,json,statistics,collections
r=list(csv.DictReader(open('returns.csv')))
p=list(csv.DictReader(open('prefix.csv')))
arms=json.load(open('trial.json'))['arms']
a=arms['A']['totals']
assert len(p)==a['events'] and len(r)==a['gap_nodes']
assert sum(int(x['refill']) for x in r)==a['e_gap_nodes']
assert all(int(x['previous_rank'])>56 or int(x['previous_rank']) in {-1,0} for x in r)
print('returns',len(r),'ranked out',sum(int(x['previous_rank'])>56 for x in r),
      'absent',sum(x['previous_rank']=='0' for x in r),'stopped',sum(x['previous_rank']=='-1' for x in r))
for k in ['since','depth','refill']:
    print(k, sorted(collections.Counter(int(x[k]) for x in r).items()))
print('prior rank 57',sum(x['previous_rank']=='57' for x in r))
print('prior best at most 56, largest intermediate',max(int(x['previous_rank']) for x in r))
print('events',len(p),'games',len(set(x['game'] for x in p)))
for k in ['kept','shared','from_first','backup_rank','chosen_rank','full','reached']:
    v=sorted(int(x[k]) for x in p)
    print(k,sum(v),round(statistics.mean(v),6),'min/10/50/90/max',
          v[0],v[len(v)//10],statistics.median(v),v[len(v)*9//10],v[-1])
print('backup retained and chosen',sum(x['backup']==x['chosen'] for x in p))
print('changed inside',sum(x['backup']!=x['chosen'] and int(x['reached']) for x in p))
print('outside',sum(x['reached']=='0' for x in p))
print("restricted changes",sum(x["restricted"]!=x["chosen"] for x in p))
print("restricted changes inside",sum(x["restricted"]!=x["chosen"] and int(x["reached"]) for x in p))
print("restricted changes when backup chosen",sum(x["restricted"]!=x["chosen"] and x["backup"]==x["chosen"] for x in p))
print('extra matches due to duplicate histories',sum(int(x['shared'])-int(x['from_first']) for x in p))
print('events with such duplicates',sum(x['shared']!=x['from_first'] for x in p))
print('A vs T, G, D, N, H, W, C savings %')
for arm in 'TGDNHWC':
    t=arms[arm]['totals']
    print(arm,*[round(100*(1-a[k]/t[k]),5) for k in ['ns','ens','actual','e_actual']])
print('gap share %',100*a['gap']/a['work'],'never',a['deferred']-a['same_step']-a['later'])
