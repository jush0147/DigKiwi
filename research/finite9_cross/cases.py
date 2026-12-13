"""Export only public decision inputs and fixed labels. Keep later scores separate."""
import json
from held import PREF, load
from trial import DATA, HERE

def board(obs,action):
    rows=[list(s) for s in obs['board_bottom_up']]
    for r,c in action['cells']:
        while len(rows)<=r:
            rows.append(list('.'*10))
        assert rows[r][c]=='.'
        rows[r][c]='*'
    return [''.join(row) for row in rows]


def export():
    tab=json.loads((DATA/'results.json').read_text())['per_source']
    checks=json.loads((DATA/'held.json').read_text())
    labels=[]
    text=['# 兩種續局都支持的三個落點','',
          '這是看過第一批結果後挑出的三題。每題另抽四組未見後續。星號標出分歧手四格，畫的是鎖定位置，尚未消行。G 為垃圾，字母為既有方塊，點為空格。左側 S 是 BC-4 screen，右側 C 是獨立覆蓋搜尋。顆數皆含原題共同前綴。','']
    for check in checks:
        i=check['i']
        g=load(i)['game']
        s,c=(g['decisions'][j] for j in g['proposals'][-1])
        obs=s['before']
        assert c['before']==obs and tab[i]['i']==i
        wanted=1 if PREF[i]=='S' else -1
        assert all(tab[i][batch][key]*wanted>0 for batch in ('first','second')
                   for key in ('under_S','under_C'))
        labels.append(dict(i=i,observation=obs,S=s['placement'],C=c['placement'],preferred=PREF[i]))
        left,right=board(obs,s['placement']),board(obs,c['placement'])
        q=obs['current_and_next_five']
        text.extend([f"## 入口 {i}，第 {len(g['prefix'])+1} 手，原先偏好 {PREF[i]}",'',
                     f"剩 {obs['garbage']} 列，Current {q[0]}，Hold {obs['hold']}，Next-5 {q[1:]}。",'',
                     '```text','S              C'])
        for r in reversed(range(max(len(left),len(right)))):
            text.append((left[r] if r<len(left) else '.'*10)+'     '+
                        (right[r] if r<len(right) else '.'*10))
        text.extend(['```','','|分歧手與續局|四組追加發牌的完整顆數|','|---|---|'])
        for a in ('SS','CS','SC','CC'):
            text.append('|'+a+'|'+'、'.join(str(cost[a]) for cost in check['costs'])+'|')
        text.append('')
    (DATA/'cases.json').write_text(json.dumps(labels,indent=2)+'\n')
    (HERE/'CASES.md').write_text('\n'.join(text))


if __name__=='__main__':
    export()
