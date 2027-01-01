"""Descriptive exposure and alternate window weights, added after the trial."""
from report import games,times
from collections import Counter
import json

def analyze():
    groups={k:Counter() for k in ('all','firstPerJob','firstPerDeadline')}
    durations=[]
    for i,s,tr,end,data in games():
        seen=set()
        deadlines=set()
        jobs={f"{b['T']}/{b['target']}":b for b in data['jobs']}
        wall=Counter()
        for j in jobs.values():
            for c in j['calls']:
                wall[c['t']]+=c['ms']
        durations+=list(wall.values())
        for v in data['windows']:
            job=jobs[v['job']]
            tally=Counter(windows=1)
            for step in v['sequence']:
                tally['earlyAtRisk']+=int(step['v']>0)
                tally['earlyRiskTicks']+=step['v']*(168//step['scenarios'])
                tally['earlyPositive']+=int(step['loss']>0)
                tally['earlyLossTicks']+=step['loss']
            for c in job['calls']:
                if c['status']=='dead':continue
                tally['lateAtRisk']+=1
                tally['lateRiskTicks']+=168
                tally['latePositive']+=int(c['status']=='veto')
                tally['lateLossTicks']+=168*int(c['status']=='veto')
            assert tally['lateLossTicks']==v['late']
            assert tally['earlyLossTicks']+v['late']==v['loss']
            groups['all'].update(tally)
            if v['job'] not in seen:groups['firstPerJob'].update(tally)
            if job['T'] not in deadlines:groups['firstPerDeadline'].update(tally)
            seen.add(v['job'])
            deadlines.add(job['T'])
    for g in groups.values():
        for phase in ('early','late'):
            g[phase+'FractionLost']=g[phase+'LossTicks']/g[phase+'RiskTicks']
        g['lateShare']=g['lateLossTicks']/(g['earlyLossTicks']+g['lateLossTicks'])
    return dict(groups=groups,msSummedPerActiveMove=times(durations))

if __name__=='__main__':print(json.dumps(analyze(),indent=2))
