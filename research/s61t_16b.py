# -*- coding: utf-8 -*-
"""61단계 2절 — 16b(지수별 σ_target 변동성 다이얼 · 셋 다 / QLD 만) 판정을 E1~E4 로 다시. 원래 정의 · 기준 그대로(stage16b_vol_dial_idx.py 의 함수 부분을 그대로 실행).
슬리브별 ①~⑤ = 곡선(전 기간 · 2011-09~)을 사건 날만 빼고 이어 붙여, ⑥ = 남은 보유일 평균 비중. σ 축 확장(단조↑면 한 점 추가)도 판마다 다시. 조합 판정(같은 자리) 그대로.
사용: py -3.11 -B s61t_16b.py"""
import json as _json
from s61_leave_one_out import BASE_DIR
from s61s_16 import keep, sp, dca_worst_sp
from s61_part2_util import add_rows, classify

src = open(BASE_DIR / 'stage16b_vol_dial_idx.py', encoding='utf-8').read()
G = {'__name__': 'stage16b_funcs'}
exec(compile(src[:src.index('WINS = [(')], 'stage16b_funcs', 'exec'), G)
run, SYMS, FULL, W2011, shape, SIGNAL_INDEX, EXT, POS = (G[k] for k in ('run', 'SYMS', 'FULL', 'W2011', 'shape', 'SIGNAL_INDEX', 'EXT', 'POS'))
metrics = G['metrics']
ST0 = {k: list(v) for k, v in G['ST'].items()}
E5 = ['E0', 'E1', 'E2', 'E3', 'E4']
WINS = [('전', FULL), ('2011', {s: W2011 for s in SYMS})]

if __name__ == '__main__':
    OUT = {}
    for e in E5:
        C = {}

        def M(s, st_, start=None, cost=0.0):
            k = (s, st_, start, cost)
            if k not in C:
                r = run(s, st_, start, cost)
                dk, vd, c = sp(r['dates'], r['eq'], e)
                m = metrics(vd, c)
                C[k] = {'calmar': m['calmar'], 'mdd': m['mdd'], 'sp': (dk, vd, c)}
            return C[k]

        def awh(s, st_):
            r = run(s, st_)
            hold = [k for k in keep(r['dates'], e) if r['base'][k] > 0]
            return sum(r['exp'][k] for k in hold) / len(hold)
        ST = {k: list(v) for k, v in ST0.items()}
        for idx in ST:
            if any(shape([M(s, st_, smap[s])['calmar'] for st_ in ST[idx]]) == '단조↑' for s in SYMS if SIGNAL_INDEX[s] == idx for _, smap in WINS):
                ST[idx] = ST[idx] + [EXT[idx]]
        sts = lambda s: ST[SIGNAL_INDEX[s]]
        bd = {s: {n: dca_worst_sp(*M(s, None)['sp'], n) for n in (3, 7)} for s in SYMS}
        SL = {}
        for s in SYMS:
            lst = sts(s)
            for i, st_ in enumerate(lst):
                ok = {'1': all(M(s, st_, smap[s])['calmar'] > M(s, None, smap[s])['calmar'] + 1e-12 for _, smap in WINS),
                      '2': all(M(s, st_, smap[s])['mdd'] >= M(s, None, smap[s])['mdd'] * 1.2 - 1e-12 for _, smap in WINS)}
                nb = [lst[j] for j in (i - 1, i + 1) if 0 <= j < len(lst)]
                ok['3'] = all(abs(M(s, st_, smap[s])['calmar'] - M(s, n_, smap[s])['calmar']) <= 0.05 for _, smap in WINS for n_ in nb)
                ok['4'] = all(M(s, st_, smap[s], 0.001)['calmar'] > M(s, None, smap[s], 0.001)['calmar'] + 1e-12 for _, smap in WINS)
                ok['5'] = all(dca_worst_sp(*M(s, st_)['sp'], n) >= bd[s][n] - 1e-9 for n in (3, 7))
                ok['6'] = awh(s, st_) >= 0.80
                SL[(s, st_)] = ok
        rows_ = []
        nrow = max(len(v) for v in ST.values())
        lab = POS + ['확장']
        for k in range(nrow):
            spv = sts('SPY')[k] if k < len(sts('SPY')) else None
            ndv = sts('QQQ')[k] if k < len(sts('QQQ')) else None

            def allok(syms):
                v = []
                for s in syms:
                    st_ = spv if s == 'SPY' else ndv
                    if st_ is None:
                        return None
                    v.append(all(SL[(s, st_)].values()))
                return all(v)
            rows_.append({'seat': lab[k], 'sp': spv, 'nd': ndv, 'three': allok(SYMS), 'qld': allok(['QLD'])})
        three = [r['seat'] for r in rows_ if r['three']]
        qld = [r['seat'] for r in rows_ if r['qld']]
        OUT[e] = {'ST': ST, 'three': three, 'qld': qld, 'rows': rows_, 'qld_ok': {str(st_): ''.join('O' if SL[('QLD', st_)][i] else 'X' for i in '123456') for st_ in sts('QLD')}}
        print(e, OUT[e]['ST'], three, qld, OUT[e]['qld_ok'])
    TEST = [{'what': 'E0 셋 다 후보 = 16b(없음)', 'got': str(OUT['E0']['three']), 'exp': '[]'},
            {'what': 'E0 QLD 만 후보 = 16b(낮음 · 중간 · 높음)', 'got': str(OUT['E0']['qld']), 'exp': str(['낮음', '중간', '높음'])}]
    for t in TEST:
        t['ok'] = t['got'] == t['exp']
    print('시험', TEST)
    assert all(t['ok'] for t in TEST)
    E4S = E5[1:]
    f3 = lambda e: ('후보 ' + ' · '.join(OUT[e]['three'])) if OUT[e]['three'] else '후보 0'
    fq = lambda e: ('후보 ' + ' · '.join(OUT[e]['qld'])) if OUT[e]['qld'] else '후보 0'
    rows = [('16', '16b 지수별 σ_target — 셋 다(SPY · QQQ · QLD 같은 자리)', '후보 0', {e: f3(e) for e in E4S}, classify(f3('E0'), {e: f3(e) for e in E4S})),
            ('16', '16b 지수별 σ_target — QLD 만', '형식 후보 3자리 → 기각(QLD 만 표본 효과 · 2018 한 사건)', {e: f"{fq(e)} (QLD σ " + ' '.join(f"{k}:{v}" for k, v in OUT[e]['qld_ok'].items()) + ')' for e in E4S},
             classify(fq('E0'), {e: fq(e) for e in E4S}))]
    notes = ['16b: 슬리브 곡선을 사건 날만 빼고 이어 붙여 ①~⑤, ⑥ 은 남은 보유일로 다시 셈. QLD 는 2006-06 상장이라 E1 은 QLD 에 영향 없음. 원래 기각 이유 "QLD 만 2018 한 사건" — 2018 은 빼는 사건(E1 ~ E4)에 없음. 괄호 = QLD σ 별 ①~⑥ O/X.']
    add_rows(rows, notes)
    _json.dump({'out': OUT, 'test': TEST}, open(BASE_DIR / 'STAGE61_part2_16b.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
    print(rows)
