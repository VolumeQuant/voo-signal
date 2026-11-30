# -*- coding: utf-8 -*-
"""61단계 2절 — 27단계(공포 매수 × 룰의 HY 상태값 20룰 + 참고) 판정을 E1~E4 로 다시. 원래 정의 · 기준 그대로(stage27_fear_x_hy_state.py 의 build_trig 을 옮김).
①②③④ = 각 구간 곡선을 사건 날만 빼고 이어 붙여(신호 · 상태는 원래 날짜) · 7년 창은 이은 날짜로. ⑥ = 사건 구간 밖 1999~2010 발동 ≥ 2건. 발동 0건 = 사건 구간 밖 발동 0.
⑤(부트스트랩)는 나머지를 다 통과한 VIX 룰이 있을 때만 필요(아니면 판정과 무관).
사용: py -3.11 -B s61o_27.py"""
import json as _json
from s25_lib import *
from s61_leave_one_out import EV as EVS, BASE_DIR
from s61m_26a import spl_idx, spc
from s61_part2_util import add_rows, classify

src = open(BASE_DIR / 'stage27_fear_x_hy_state.py', encoding='utf-8').read()
_ns = {}
exec(compile('from s25_lib import *\n' + src[src.index('MA_DEF, HY_DEF ='):src.index('def why_txt(')], 'stage27_head', 'exec'), _ns)
MA_DEF, HY_DEF, MOM, FEAR, COMBOS, CNAME, BUYS, INDS, build_trig = (_ns[k] for k in ('MA_DEF', 'HY_DEF', 'MOM', 'FEAR', 'COMBOS', 'CNAME', 'BUYS', 'INDS', 'build_trig'))
E5 = ['E0', 'E1', 'E2', 'E3', 'E4']

if __name__ == '__main__':
    j27 = _json.load(open(BASE_DIR / 'stage27_result.json', encoding='utf-8'))
    TRIGS, EVA = {}, {}
    for ind in INDS:
        for ck, _ in COMBOS:
            trig, _w = build_trig(ck, FEAR[ind], MA_DEF, HY_DEF, MOM)
            TRIGS[(ind, ck)] = trig
            EVA[(ind, ck)] = codes(DEF, trig)[1]
    OUT = {}
    for e in E5:
        _, a_, b_ = EVS[e]
        inE = lambda d: a_ is not None and a_ <= d <= b_
        CUR, RES = {}, {}
        for pk, start in PERIODS:
            i0 = pidx(start)
            ds0, adj0, close0 = DS[i0:], ADJ[i0:], CLOSE[i0:]
            ks, vd = spl_idx(ds0, e)
            ds = [ds0[k] for k in ks]
            n = len(ds)
            me = month_ends(ds)
            cm = contrib_map(ds, me)
            w7 = win_ends(vd, 7)
            ones = [1.0] * n
            tgt0 = [0 if d else 1 for d in DEF[i0:]]
            e0, e1 = spc(sim_b(adj0, close0, tgt0, 0.0, 2), ks), spc(sim_b(adj0, close0, tgt0, 0.0, 2, COST), ks)
            m0 = strip(metrics(vd, e0))
            CUR[pk] = {'cal': m0['calmar'], 'mdd': m0['mdd'], 'd7': stats4(dca_roll(ds, e0, w7, me, cm))}
            for ind in INDS:
                if ind == 'F&G' and pk != '2011-09~':
                    continue
                for ck, _ in COMBOS:
                    tgt, ev = codes(DEF[i0:], TRIGS[(ind, ck)][i0:])
                    held = [tgt[0]] + tgt[:-1]
                    pos1 = [1 if held[k] == 1 else 0 for k in ks]
                    for bn, x, m in BUYS:
                        b0 = spc(sim_b(adj0, close0, tgt, x, m), ks)
                        mb = strip(metrics(vd, b0))
                        RES.setdefault((ind, ck, bn), {})[pk] = {'cal': mb['calmar'], 'mdd': mb['mdd'], 'd7': stats4(dca_roll_A(ds, ones, b0, pos1, w7, me, cm))}
        JUD = {}
        for key, r in RES.items():
            ind, ck, bn = key
            pks = list(r)
            evs = [DS[t] for t, _ in EVA[(ind, ck)] if not inE(DS[t])]
            nall, early = len(evs), sum(1 for d in evs if d < D(2011, 1, 1))
            j = {'p1': all(r[pk]['cal'] > CUR[pk]['cal'] for pk in pks), 'p2': all(r[pk]['mdd'] >= CUR[pk]['mdd'] * 1.2 for pk in pks),
                 'p3': all(r[pk]['d7'][0] >= CUR[pk]['d7'][0] - 1e-9 for pk in pks), 'p4': all(r[pk]['d7'][1] >= CUR[pk]['d7'][1] - 1e-9 for pk in pks), 'p6': early >= 2}
            fails = [lab for lab, k in (('①', 'p1'), ('②', 'p2'), ('③', 'p3'), ('④', 'p4')) if not j[k]] + ([] if j['p6'] else ['⑥'])
            if ind == 'F&G':
                v = '기각 — 2011~ 자료뿐'
            elif nall == 0:
                v = '발동 0건 — 기각'
            elif not fails:
                v = '⑤ 필요'
            elif fails == ['⑥']:
                v = '표본 부족 — 기각'
            else:
                v = '기각'
            JUD['|'.join(key)] = {'fails': fails, 'verdict': v, 'n': nall, 'early': early}
        OUT[e] = JUD
        print(e, {k: (v['verdict'], ''.join(v['fails'])) for k, v in JUD.items() if not k.startswith('F&G')}, elapsed())
    TEST = []
    for k, v in OUT['E0'].items():
        oj = j27['rules'][k]['judge']
        ov = oj['verdict'].split(' — ')[0] if oj['verdict'].startswith('기각 — 2011') else oj['verdict']
        gv = '기각' if v['verdict'].startswith('기각 — 2011') else v['verdict']
        if gv == '⑤ 필요':
            gv = '후보' if '⑤' not in oj['fails'] else ('표본 부족 — 기각' if oj['fails'] == ['⑤', '⑥'] else '기각')
        TEST.append({'what': f"E0 {k} ①②③④⑥ 탈락 = 27단계", 'got': ''.join(v['fails']), 'exp': ''.join(f for f in oj['fails'] if f != '⑤')})
    for t in TEST:
        t['ok'] = t['got'] == t['exp']
    print('시험', sum(t['ok'] for t in TEST), '/', len(TEST), [t for t in TEST if not t['ok']][:4])
    assert TEST and all(t['ok'] for t in TEST)
    main = lambda k: not k.split('|')[1] == '0'
    need5 = {e: [k for k, v in OUT[e].items() if v['verdict'] == '⑤ 필요' and main(k)] for e in E5[1:]}
    got, gk = {}, {}
    for e in E5[1:]:
        if need5[e]:
            gk[e] = '보류'
            got[e] = '보류: ' + ' · '.join(need5[e]) + ' 가 ⑤ 빼고 통과 — 부트스트랩을 사건 빼기 풀로 재야 함'
            continue
        gk[e] = '후보 0'
        J = {k: v for k, v in OUT[e].items() if main(k) and k.startswith('VIX')}
        n0 = sum(1 for v in J.values() if v['verdict'].startswith('발동 0'))
        ns = sum(1 for v in J.values() if v['verdict'].startswith('표본'))
        got[e] = f"20룰 후보 0 (VIX 10룰 중 발동 0건 {n0} · 표본 부족 {ns} · F&G 10룰 2011~ 자료뿐)"
    cls = classify('후보 0', gk) if not any(need5.values()) else '보류: ' + ' · '.join(e for e in E5[1:] if need5[e])
    rows = [('27', '공포 매수 × HY 상태값 5조합 × 2매수 × 2지표 20룰', '기각(20룰 후보 0)', got, cls)]
    notes = ['27: ①②③④ 는 이어 붙인 실제 자료로, ⑥ · 발동 0건은 사건 구간 밖 발동으로 다시 셈. ⑤(부트스트랩)는 나머지를 다 통과한 룰이 있을 때만 필요 — ' + ('이번엔 없음.' if not any(need5.values()) else f"{need5} 보류.")]
    add_rows(rows, notes)
    _json.dump({'out': OUT, 'test': TEST}, open(BASE_DIR / 'STAGE61_part2_27.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
    print(rows)
    print(f"총 {elapsed()}")
