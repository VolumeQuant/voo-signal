# -*- coding: utf-8 -*-
"""62-b단계 다시 판정 — 2026-12-02 사용자 결정: 판정 기준 판 = E1(닷컴 제외) · E0 · E2~E4 는 참고.
숫자는 STAGE62b_reentry_fine.json 그대로(다시 돌리지 않음). 측정만 · 룰 숫자 · 봇 변경 없음.
변경 후보 기준(넷 → 셋): ① E1 도달 +2%p 이상 · 원금손실 같거나 낮음 ② 그 칸 앞뒤 2일(5칸) 모두 E1 같은 방향
  ③ 실제 날짜 2배 계좌 2008 · 2022 큰 하락 낙폭이 지금 값보다 5%p 넘게 나빠지지 않음(2000-03 ~ 2002-10 은 뺌).
사용: py -3.11 -B s62b_e1_judge.py"""
import json
import datetime as dt
from pathlib import Path

BD = Path(__file__).resolve().parent
J0 = json.load(open(BD / 'STAGE62b_reentry_fine.json', encoding='utf-8'))
AX = {'nx': list(range(5, 31)), 'B': list(range(5, 26))}
CURV = {'nx': 20, 'B': 15}
AXN = {'nx': 'HY 해제 일수', 'B': '200일선 위 연속일'}
EK = ['E0', 'E1', 'E2', 'E3', 'E4']


def key(ax, v):
    return ('nx', 20) if (ax, v) == ('B', 15) else (ax, v)


def bt(e, ax, v):
    k = key(ax, v)
    return J0['boot'][f"{e}|{k[0]}|{k[1]}"]


def rl(ax, v):
    k = key(ax, v)
    return J0['real'][f"{k[0]}|{k[1]}"]


base = {e: bt(e, 'nx', 20) for e in EK}
dd0 = rl('nx', 20)['dd']


def better(e, ax, v):
    a = bt(e, ax, v)
    return a['succ'] > base[e]['succ'] + 1e-12 and a['below'] <= base[e]['below'] + 1e-12


J, PASS = {}, []
for ax in AX:
    for v in AX[ax]:
        if v == CURV[ax]:
            continue
        a1 = bt('E1', ax, v)
        j1 = a1['succ'] >= base['E1']['succ'] + 0.02 - 1e-12 and a1['below'] <= base['E1']['below'] + 1e-12
        win = [w for w in range(v - 2, v + 3) if w in AX[ax]]
        j2 = len(win) == 5 and all(w != CURV[ax] and better('E1', ax, w) for w in win)
        dd = rl(ax, v)['dd']
        j3 = all(dd[i] >= dd0[i] - 0.05 - 1e-12 for i in (1, 2))
        J[(ax, v)] = {'j1': j1, 'j2': j2, 'j3': j3}
        if j1 and j2 and j3:
            PASS.append((ax, v))
pc = lambda x: f"{x*100:.1f}"
pp = lambda x: f"{x*100:+.1f}%p"
best = {ax: max([v for v in AX[ax] if v != CURV[ax]], key=lambda v: (bt('E1', ax, v)['succ'], -bt('E1', ax, v)['below'])) for ax in AX}
l1 = ('변경 후보 있음 — ' + ' · '.join(f"{AXN[a]} {v}일" for a, v in PASS) + ' (룰은 안 바꿈 · 보고만)') if PASS else '변경 후보 없음 (E1 기준)'
l2 = '축마다 E1 도달 최고 칸: ' + ' · '.join(f"{AXN[ax]} {best[ax]}일 E1 {pc(bt('E1', ax, best[ax])['succ'])} · {pc(bt('E1', ax, best[ax])['below'])} (지금 {CURV[ax]}일 {pc(base['E1']['succ'])} · {pc(base['E1']['below'])})" for ax in AX)
L = ['# 62-b단계 다시 판정 — 기준 판 E1(닷컴 제외)', '', f"**{l1}**", '', l2, '',
     f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 숫자는 `STAGE62b_reentry_fine.md` / `.json` 그대로(1,000경로 · 다시 돌리지 않음) · **측정만 · 룰 숫자 · 봇 변경 없음**", '',
     '2026-12-02 사용자 결정: 판정 기준 판 = E1(닷컴 1999-04 ~ 2002-12 블록을 뺀 풀). E0 · E2~E4 는 참고. 큰 하락 낙폭은 2008 · 2022 만 봄.', '',
     '변경 후보 기준(셋 다): ① E1 도달 +2%p 이상 · 원금손실 같거나 낮음 ② 앞뒤 2일(5칸) 모두 E1 같은 방향(도달 높고 원금손실 같거나 낮음 · 지금 값이 끼거나 격자 밖이면 통과 못 함) ③ 2008 · 2022 실제 2배 계좌 낙폭이 지금 값보다 5%p 넘게 나빠지지 않음.', '']
for ax in AX:
    L += [f"## {AXN[ax]} (지금 {CURV[ax]}일)", '', f"![{AXN[ax]}](STAGE62b_{ax}.svg)", '',
          '| 일 | **E1 도달 · 원금손실** (지금 대비) | 참고 E0 | 참고 E2 · E3 · E4 | 큰 하락 2008 / 2022 (참고 2000) | ① | ② | ③ |', '|---|---|---|---|---|---|---|---|']
    for v in AX[ax]:
        a1, a0, r = bt('E1', ax, v), bt('E0', ax, v), rl(ax, v)
        row = f"| {'**' + str(v) + '**' if v == CURV[ax] else v} | **{pc(a1['succ'])} · {pc(a1['below'])}**" + ('' if v == CURV[ax] else f" ({pp(a1['succ'] - base['E1']['succ'])} · {pp(a1['below'] - base['E1']['below'])})") + \
              f" | {pc(a0['succ'])} · {pc(a0['below'])} | " + ' · '.join(f"{pc(bt(e, ax, v)['succ'])}/{pc(bt(e, ax, v)['below'])}" for e in ('E2', 'E3', 'E4')) + \
              f" | {r['dd'][1]*100:.0f}% / {r['dd'][2]*100:.0f}% ({r['dd'][0]*100:.0f}%)"
        if v == CURV[ax]:
            row += ' | 기준 | | |'
        else:
            j = J[(ax, v)]
            row += f" | {'O' if j['j1'] else 'X'} | {'O' if j['j2'] else 'X'} | {'O' if j['j3'] else 'X'} |"
        L.append(row)
    L.append('')
L += ['예: "HY 14일: E1 ' + f"{pc(bt('E1', 'nx', 14)['succ'])} · {pc(bt('E1', 'nx', 14)['below'])} (지금 {pc(base['E1']['succ'])} · {pc(base['E1']['below'])}) / E0 {pc(bt('E0', 'nx', 14)['succ'])} · {pc(bt('E0', 'nx', 14)['below'])}" + '"', '']
(BD / 'STAGE62b_e1_judge.md').write_text('\r\n'.join(L), encoding='utf-8')
json.dump({'summary': [l1, l2], 'pass': [list(k) for k in PASS], 'judge': {f"{a}|{v}": j for (a, v), j in J.items()}}, open(BD / 'STAGE62b_e1_judge.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print(l1)
print(l2)
for ax in AX:
    print(ax, [(v, pc(bt('E1', ax, v)['succ']), pc(bt('E1', ax, v)['below']), ''.join('O' if J[(ax, v)][k] else 'X' for k in ('j1', 'j2', 'j3'))) for v in AX[ax] if v != CURV[ax]])
