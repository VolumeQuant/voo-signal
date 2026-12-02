# -*- coding: utf-8 -*-
"""70단계 다시 판정 — 2026-12-02 사용자 결정: 판정 기준 판 = E1(닷컴 제외) · E0 · E2~E4 는 참고 · 큰 하락은 2008 · 2022 만.
숫자는 STAGE70_yield_curve.json 그대로(다시 돌리지 않음). 무작위 비교만 ① · ③ 통과 칸에 대해 E1 풀에서 새로 잼.
합격(넷 → 셋 + 무작위): ① E1 도달 +2%p 이상 · 원금손실 같거나 낮음 ② 이웃 칸(격자 한 칸 옆) 모두 E1 같은 방향 ③ 무작위 가짜 100개(E1) 중 상위 5%.
  (지난 기준의 'E1~E4 중 셋 이상'은 판정 기준 판이 E1 하나가 되어 뺌 · 참고로 표에 E0 · E2~E4 를 적음)
사용: py -3.11 -B s70_e1_judge.py [--workers N]"""
import sys
import json as _json
from s70_yield_curve import *
from s70_yield_curve import _PP

if __name__ == '__main__':
    nw = int(sys.argv[sys.argv.index('--workers') + 1]) if '--workers' in sys.argv else 1
    NB = N_BOOT
    J0 = _json.load(open(BASE_DIR / 'STAGE70_yield_curve.json', encoding='utf-8'))
    ck = lambda c: '|'.join(str(x) for x in c)
    AG = {(e, c): J0['boot'][f"{e}|{ck(c)}"] for e in EK for c in CELLS}
    RS = {c: J0['real'][ck(c)] for c in CELLS}
    RULE = CELLS[0]
    base = {e: AG[(e, RULE)] for e in EK}

    def better(e, c):
        return AG[(e, c)]['succ'] > base[e]['succ'] + 1e-12 and AG[(e, c)]['below'] <= base[e]['below'] + 1e-12
    J = {}
    for c in CELLS[1:]:
        J[c] = {'j1': AG[('E1', c)]['succ'] >= base['E1']['succ'] + 0.02 - 1e-12 and AG[('E1', c)]['below'] <= base['E1']['below'] + 1e-12,
                'j2': all(better('E1', x) for x in neigh(c))}
    CAND = [c for c in CELLS[1:] if J[c]['j1'] and J[c]['j2']]
    if CAND:
        ST = spread_states()
        blocks()
        RR = runjobs(nw, rand_task, [('E1', i, c) for c in CAND for i in range(NB)], {'ST': ST})
        for c in CAND:
            rsucc = [sum(1 for i in range(NB) if RR[('E1', i, c)][r] >= NEED35) / NB for r in range(100)]
            J[c]['rand'] = {'pct': sum(1 for v in rsucc if v < AG[('E1', c)]['succ'] - 1e-12) / 100, 'p95': q(rsucc, .95), 'med': q(rsucc, .5)}
            J[c]['j3'] = J[c]['rand']['pct'] >= 0.95 - 1e-12
    PASS = [c for c in CAND if J[c].get('j3')]
    pc = lambda v: f"{v*100:.1f}"
    pp = lambda v: f"{v*100:+.1f}%p"

    def cn(c):
        if c[0] == 'rule':
            return '지금 룰'
        s_ = SPN[c[1]][1]
        return {'I': f"① {s_} d={c[2]} n={c[3] if len(c) > 3 else ''}", 'U': f"② {s_} m={c[2]}", 'S': f"③ {s_} x={c[2]:g} n={c[3] if len(c) > 3 else ''}"}[c[0]]
    b1 = base['E1']
    top, BEST = [], {}
    for f in FAM:
        for sk in SPN:
            cs = [c for c in CELLS[1:] if c[0] == f and c[1] == sk]
            bc = max(cs, key=lambda c: (AG[('E1', c)]['succ'] - max(0.0, AG[('E1', c)]['below'] - b1['below']), -AG[('E1', c)]['below']))
            BEST[(f, sk)] = bc
            ps = [c for c in PASS if c in cs]
            a1 = AG[('E1', bc)]
            if ps:
                top.append(f"{FAM[f]} · {SPN[sk][1]}: **2차 후보** — {' · '.join(cn(c) for c in ps)}")
            else:
                fails = [n_ for k, n_ in (('j1', '①'), ('j2', '②')) if not J[bc][k]] + (['③'] if bc in CAND and not J[bc].get('j3') else [])
                top.append(f"{FAM[f]} · {SPN[sk][1]}: **기각** — 가장 나은 칸 {cn(bc)} E1 {pc(a1['succ'])} · {pc(a1['below'])} ({pp(a1['succ'] - b1['succ'])} · {pp(a1['below'] - b1['below'])}) / 참고 E0 {pc(AG[('E0', bc)]['succ'])} · {pc(AG[('E0', bc)]['below'])} · 못 넘은 기준 {' '.join(fails)} · 2023~24 2배 계좌 {RS[bc]['r2324']*100:+.0f}% (지금 룰 {RS[RULE]['r2324']*100:+.0f}%)")
    L_ = ['# 70단계 다시 판정 — 기준 판 E1(닷컴 제외)', ''] + [f"**{x}**  " for x in top] + ['',
          f"숫자는 `STAGE70_yield_curve.md` / `.json` 그대로(1,000경로 · 다시 돌리지 않음). 지금 룰 E1 {pc(b1['succ'])} · {pc(b1['below'])} (참고 E0 {pc(base['E0']['succ'])} · {pc(base['E0']['below'])}). ① · ② 통과 {len(CAND)}칸 · 무작위까지 통과 {len(PASS)}칸. **측정만 · 룰 숫자 · 봇 변경 없음**", '',
          '합격 기준(셋 다): ① E1 도달 +2%p 이상 · 원금손실 같거나 낮음 ② 이웃 칸(격자 한 칸 옆) 모두 E1 같은 방향 ③ 무작위 가짜 100개(E1 풀) 중 상위 5%. 가장 나은 칸 = 후보 · 금리차 안에서 E1 (도달 − 원금손실 증가분)이 가장 큰 칸.', '',
          '## 1. 전 칸 (E1 먼저 · 나머지 참고)', '',
          '| 칸 | **E1 도달 · 원금손실** (지금 대비) | 참고 E0 | 참고 E2 · E3 · E4 | ① | ② 이웃 | 큰 하락 2008 / 2022 (참고 2000) | 2023~24 2배 계좌 (방어 비율) |', '|---|---|---|---|---|---|---|---|']
    for c in CELLS:
        a1, a0, r = AG[('E1', c)], AG[('E0', c)], RS[c]
        row = f"| {'**지금 룰**' if c == RULE else cn(c)} | **{pc(a1['succ'])} · {pc(a1['below'])}**" + ('' if c == RULE else f" ({pp(a1['succ'] - b1['succ'])} · {pp(a1['below'] - b1['below'])})") + \
              f" | {pc(a0['succ'])} · {pc(a0['below'])} | " + ' · '.join(f"{pc(AG[(e, c)]['succ'])}/{pc(AG[(e, c)]['below'])}" for e in ('E2', 'E3', 'E4'))
        row += ' | 기준 | |' if c == RULE else f" | {'O' if J[c]['j1'] else 'X'} | {'O' if J[c]['j2'] else 'X'} |"
        row += f" {r['dd'][1]*100:.0f}% / {r['dd'][2]*100:.0f}% ({r['dd'][0]*100:.0f}%) | {r['r2324']*100:+.0f}% ({r['d2324']*100:.0f}%) |"
        L_.append(row)
    L_ += ['', '## 2. 무작위 비교 (① · ② 통과 칸만 · E1 풀)', '']
    if CAND:
        L_ += ['| 칸 | 가짜보다 높은 비율 | 가짜 중앙 | 상위 5% 선 | 결과 |', '|---|---|---|---|---|']
        for c in CAND:
            j = J[c]
            L_.append(f"| {cn(c)} | {j['rand']['pct']*100:.0f}% | {pc(j['rand']['med'])} | {pc(j['rand']['p95'])} | {'**2차 후보**' if c in PASS else '기각'} |")
    else:
        L_.append('① · ② 를 모두 통과한 칸이 없어 하지 않음.')
    L_ += ['', '## 3. 원인 (가장 나은 칸 · 판정은 2008 · 2022 만 · 2000 은 참고)', '',
           '| 후보 | 칸 | 2000-03 (참고) | 2007-10 | 2021-11 | 헛경보 | 판정 |', '|---|---|---|---|---|---|---|']
    from s68_multifactor_vote import quality, add_months, PEAKS, CRASH, MA_R, HY_R
    from bisect import bisect_right
    ST = spread_states() if not CAND else ST
    rq = quality([a or b for a, b in zip(MA_R, HY_R)])
    CZ = {}
    for (f, sk), bc in BEST.items():
        add = ST[bc]
        qa = quality(add)
        cz = []
        for (ca, cb), p in zip(CRASH, PEAKS):
            i6, i3, ie = bisect_right(DS, add_months(DS[p], -6)) - 1, bisect_right(DS, add_months(DS[p], 3)) - 1, bisect_right(DS, cb) - 1
            if any(add[t] for t in range(i6, i3 + 1)):
                cz.append('제때')
            elif any(add[t] for t in range(i3 + 1, ie + 1)):
                f_ = next(t for t in range(i3 + 1, ie + 1) if add[t])
                cz.append(f"㉮ 늦게({(DS[f_] - DS[p]).days / 30.44:+.0f}개월)")
            else:
                cz.append('㉰ 안 켜짐')
        tags = sorted(set(x[0] for x in cz[1:] if x[0] in '㉮㉰') | ({'㉯'} if qa['fa'] > rq['fa'] else set()))
        CZ[(f, sk)] = {'crash': cz, 'fa': qa['fa'], 'tags': tags}
        L_.append(f"| {FAM[f]} · {SPN[sk][1]} | {cn(bc)} | {' | '.join(cz)} | {qa['fa']} (지금 룰 {rq['fa']}) | **{' · '.join(tags) or '해당 없음'}** |")
    L_ += ['', '2차 시도는 사용자 승인 뒤에 함.', '']
    write_md(BASE_DIR / 'STAGE70_e1_judge.md', L_)
    _json.dump({'summary': top, 'pass': [ck(c) for c in PASS], 'cand': [ck(c) for c in CAND], 'judge': {ck(c): v for c, v in J.items()}, 'cause': {f"{f}|{sk}": v for (f, sk), v in CZ.items()}},
               open(BASE_DIR / 'STAGE70_e1_judge.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
    for x in top:
        print(x)
    print('끝', elapsed())
