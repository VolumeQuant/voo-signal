# -*- coding: utf-8 -*-
"""61단계 2절 — 26-B(공포 극단 1회 현금 X% 2 · 3배 6룰) 판정을 E1~E4 로 다시. 원래 정의 · 기준 그대로(stage26b_fear_sized.py 의 식 — 그 파일은 불러오면 전체가 돌아서 함수만 옮김).
①②③⑤⑥ = 각 구간 곡선 · 적립 경로를 사건 날만 빼고 이어 붙여(신호 · 상태는 원래 날짜) · 7년 창은 이은 날짜로. ⑦ = 사건 구간 밖 1999~2010 발동 ≥ 2건.
④(부트스트랩)는 나머지를 다 통과한 룰이 있을 때만 필요(아니면 판정과 무관).
사용: py -3.11 -B s61n_26b.py"""
import json as _json
from s25_lib import *
from s61_leave_one_out import EV as EVS, BASE_DIR
from s61m_26a import spl_idx, spc
from s61_part2_util import add_rows, classify

XS, MULTS, VT = [10, 20, 30], [2, 3], 35
TRIG = [(r is not None and v is not None and r < 30 and v >= VT) for r, v in zip(RSI, VIX)]
COMBOS = [(x, m) for m in MULTS for x in XS]
NAME = lambda x, m: f"X={x}% · {m}배"
E5 = ['E0', 'E1', 'E2', 'E3', 'E4']
src = open(BASE_DIR / 'stage26b_fear_sized.py', encoding='utf-8').read()
_ns = {}
exec(compile('from s25_lib import *\n' + src[src.index('def codes('):src.index('# ---------------------------------------------------------------- 사건표')], 'stage26b_funcs', 'exec'), _ns)
codes, sim_b, acc_path_b = _ns['codes'], _ns['sim_b'], _ns['acc_path_b']


def spl_list(x, ks):
    return [x[k] for k in ks]


if __name__ == '__main__':
    j26 = _json.load(open(BASE_DIR / 'stage26b_result.json', encoding='utf-8'))
    _, EVA = codes(DEF, TRIG)
    OUT = {}
    for e in E5:
        _, a_, b_ = EVS[e]
        early = sum(1 for t, _ in EVA if DS[t] < D(2011, 1, 1) and (a_ is None or not (a_ <= DS[t] <= b_)))
        CUR, RES = {}, {c: {} for c in COMBOS}
        for pk, start in PERIODS:
            i0 = pidx(start)
            ds0, adj0, close0 = DS[i0:], ADJ[i0:], CLOSE[i0:]
            tgt, ev = codes(DEF[i0:], TRIG[i0:])
            held = [tgt[0]] + tgt[:-1]
            tgt0 = [0 if d else 1 for d in DEF[i0:]]
            held0 = [tgt0[0]] + tgt0[:-1]
            ks, vd = spl_idx(ds0, e)
            ds, adj, close = spl_list(ds0, ks), spc(adj0, ks), spc(close0, ks)
            heldk, held0k = spl_list(held, ks), spl_list(held0, ks)
            n = len(ds)
            me = month_ends(ds)
            cm = contrib_map(ds, me)
            w7 = win_ends(vd, 7)
            ones = [1.0] * n
            e0 = spc(sim_b(adj0, close0, tgt0, 0.0, 2), ks)
            Vc, PR = acc_path_b(ds, adj, close, held0k, cm, 0.0, 2)
            CUR[pk] = {'cal': strip(metrics(vd, e0))['calmar'], 'd7': stats4(dca_roll(ds, e0, w7, me, cm)), 'mdd': flow_mdd(ds, Vc, PR, 0)[0]}
            pos1 = [1 if h == 1 else 0 for h in heldk]
            for x, m in COMBOS:
                b0 = spc(sim_b(adj0, close0, tgt, x / 100, m), ks)
                Vb, _ = acc_path_b(ds, adj, close, heldk, cm, x / 100, m)
                RES[(x, m)][pk] = {'cal': strip(metrics(vd, b0))['calmar'], 'd7': stats4(dca_roll_A(ds, ones, b0, pos1, w7, me, cm)), 'mdd': flow_mdd(ds, Vb, PR, 0)[0]}
        JUD = {}
        for c in COMBOS:
            r = RES[c]
            j = {'p1': all(r[pk]['d7'][0] >= CUR[pk]['d7'][0] for pk in PKEYS), 'p2': all(r[pk]['d7'][1] >= CUR[pk]['d7'][1] for pk in PKEYS),
                 'p3': all(r[pk]['d7'][2] > CUR[pk]['d7'][2] for pk in PKEYS), 'p5': all(r[pk]['mdd'] >= CUR[pk]['mdd'] * 1.1 for pk in PKEYS),
                 'p6': all(r[pk]['cal'] > CUR[pk]['cal'] for pk in PKEYS), 'p7': early >= 2}
            fails = [lab for lab, k in (('①', 'p1'), ('②', 'p2'), ('③', 'p3'), ('⑤', 'p5'), ('⑥', 'p6'), ('⑦', 'p7')) if not j[k]]
            j['fails'] = fails
            j['verdict'] = '④ 필요' if not fails else ('표본 부족 — 기각' if fails == ['⑦'] else '기각')
            JUD[NAME(*c)] = j
        OUT[e] = {'early': early, 'jud': JUD, 'cur': CUR, 'res': {NAME(*c): v for c, v in RES.items()}}
        print(e, early, {k: (v['verdict'], ''.join(v['fails'])) for k, v in JUD.items()}, elapsed())
    TEST = []
    for c in COMBOS:
        oj = j26['rules'][NAME(*c)]['judge']
        if oj:
            TEST.append({'what': f"E0 {NAME(*c)} ①~⑦(④ 빼고) 탈락 = 26-B", 'got': ''.join(OUT['E0']['jud'][NAME(*c)]['fails']), 'exp': ''.join(f for f in oj['fails'] if f != '④')})
    for t in TEST:
        t['ok'] = t['got'] == t['exp']
    print('시험', sum(t['ok'] for t in TEST), '/', len(TEST), [t for t in TEST if not t['ok']])
    assert TEST and all(t['ok'] for t in TEST)
    need4 = {e: [k for k, v in OUT[e]['jud'].items() if v['verdict'] == '④ 필요'] for e in E5[1:]}
    got, gk = {}, {}
    for e in E5[1:]:
        if need4[e]:
            gk[e] = '보류'
            got[e] = '보류: ' + ' · '.join(need4[e]) + ' 가 ④ 빼고 통과 — 부트스트랩을 사건 빼기 풀로 재야 함'
            continue
        gk[e] = '후보 0'
        J = OUT[e]['jud']
        com = sorted(set.intersection(*[set(v['fails']) for v in J.values()]), key='①②③④⑤⑥⑦'.index)
        got[e] = f"6룰 후보 0 (공통 탈락 {' '.join(com)} · 1999~2010 발동 {OUT[e]['early']}건)"
    cls = classify('후보 0', gk) if not any(need4.values()) else '보류: ' + ' · '.join(e for e in E5[1:] if need4[e])
    rows = [('26', '26-B 공포 극단 1회 현금 X% 2 · 3배 6룰', '기각(6룰 후보 0)', got, cls)]
    notes = ['26-B: ①②③⑤⑥ 는 이어 붙인 실제 자료로, ⑦ 은 사건 구간 밖 1999~2010 발동 수로 다시 셈. ④(부트스트랩)는 나머지를 다 통과한 룰이 있을 때만 필요 — ' + ('이번엔 없음.' if not any(need4.values()) else f"{need4} 보류.")]
    add_rows(rows, notes)
    _json.dump({'out': OUT, 'test': TEST}, open(BASE_DIR / 'STAGE61_part2_26b.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
    print(rows)
    print(f"총 {elapsed()}")
