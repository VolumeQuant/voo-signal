# -*- coding: utf-8 -*-
"""73단계(재설계) [1] 하락 주기 해부 · [2] 어깨 · 무릎 손익분기 지도 — 실제 날짜만(엔진 · 부트스트랩 없음). 연구만 · 실제 룰 변경 없음.
주기 = 나스닥100 종가 10% 지그재그(사후)로 찾은 고점 → 바닥. 바닥 뒤 반등이 다시 신저가로 꺾이면(바닥이 더 낮아지면) 같은 주기의 '반짝 반등'으로 합침.
주기 끝 = 고점 회복 날 또는 다음 주기 고점(더 높은 바닥에서 새 10% 하락이 시작된 고점).
어깨 · 무릎 = 머리(매수 뒤 지수 최고) 대비 −a% 인 날 다음 날 매도 · 발목(매도 뒤 지수 최저) 대비 +b% 인 날 다음 날 매수. 주수 = 2배 상품 체결가 비.
사용: py -3.11 -B s73a_cycles.py"""
import csv
import datetime as dt
from bisect import bisect_left, bisect_right
from s73_partial_derisk import DSX, NDXX, C2RX, RATEX, AX, NX, K418, rule_f_real, spells_real, cum_mult, shiftf, synth, DATA, BASE_DIR, write_md, D, elapsed

E1_START = D(2003, 1, 1)
AG_ = list(range(5, 45, 5))
BG_ = list(range(5, 45, 5))


# ================================================================ 1985 ~ 참고 자료(지수 가격 · 배당 없음)
def load_1985():
    rows = list(csv.reader(open(DATA / '_NDX.csv', encoding='utf-8')))[1:]
    ds = [dt.date.fromisoformat(r[0]) for r in rows]
    cl = [float(r[1]) for r in rows]
    tb = [r for r in csv.reader(open(DATA / 'fred_DTB3.csv', encoding='utf-8'))][1:]
    tb = sorted((dt.date.fromisoformat(r[0]), float(r[1])) for r in tb if r[1] not in ('', '.'))
    tbd = [d for d, _ in tb]
    rt = [tb[max(0, bisect_right(tbd, d) - 1)][1] for d in ds]
    i0 = bisect_left(ds, DSX[0])
    ds2 = ds[:i0] + list(DSX)
    cl2 = cl[:i0] + list(NDXX)
    rt2 = rt[:i0] + list(RATEX)
    c2 = synth(cl2, rt2, 2)                                    # 1999-04 앞은 지수 가격(배당 없음) 2배 합성 · 뒤는 같은 식(지수 가격) — 참고용
    return ds2, cl2, c2


# ================================================================ [1] 주기
def zigzag(c, th=0.10):
    """사후 지그재그: 번갈아 나오는 (고점 색인, 저점 색인) — 각 흔들림 th 이상."""
    piv = []
    mode, ext = None, 0
    hi = lo = 0
    for t in range(1, len(c)):
        if mode is None:
            if c[t] > c[hi]:
                hi = t
            if c[t] < c[lo]:
                lo = t
            if c[t] <= c[hi] * (1 - th):
                piv.append(('P', hi))
                mode, ext = 'down', t
            elif c[t] >= c[lo] * (1 + th):
                piv.append(('T', lo))
                mode, ext = 'up', t
            continue
        if mode == 'down':
            if c[t] < c[ext]:
                ext = t
            elif c[t] >= c[ext] * (1 + th):
                piv.append(('T', ext))
                mode, ext = 'up', t
        else:
            if c[t] > c[ext]:
                ext = t
            elif c[t] <= c[ext] * (1 - th):
                piv.append(('P', ext))
                mode, ext = 'down', t
    return piv


def cycles(ds, c, c2, i_from=0, small=0.05):
    piv = [p for p in zigzag(c) if p[1] >= i_from]
    while piv and piv[0][0] != 'P':
        piv.pop(0)
    out = []
    k = 0
    while k < len(piv):
        if piv[k][0] != 'P':
            k += 1
            continue
        p = piv[k][1]
        if k + 1 >= len(piv):                                  # 아직 바닥 확정 전(진행 중)
            b = min(range(p, len(c)), key=lambda t: c[t])
            out.append({'p': p, 'b': b, 'end': None, 'rec': None, 'open': True})
            break
        b = piv[k + 1][1]
        j = k + 2
        while j + 1 < len(piv) and c[piv[j][1]] < c[p] and c[piv[j + 1][1]] < c[b]:   # 반등 고점이 머리 아래 · 다음 바닥이 더 낮음 → 같은 주기
            b = piv[j + 1][1]
            j += 2
        nxt = piv[j][1] if j < len(piv) else None             # 다음 주기 고점(또는 회복 뒤 고점)
        rec = next((t for t in range(b, len(c)) if c[t] >= c[p]), None)
        end = rec if (rec is not None and (nxt is None or rec <= nxt)) else nxt
        out.append({'p': p, 'b': b, 'rec': rec if (rec is not None and (nxt is None or rec <= nxt)) else None, 'end': end, 'open': False})
        k = j
    for cy in out:
        p, b = cy['p'], cy['b']
        cy['depth'] = c[b] / c[p] - 1
        cy['depth2'] = min(c2[t] for t in range(p, b + 1)) / c2[p] - 1
        # 반짝 반등: 고점 → 바닥 사이, 그때까지 최저에서 small 이상 올랐다가 다시 그 최저 아래로
        fl, lo, mx = [], c[p], c[p]
        for t in range(p, b + 1):
            if c[t] < lo:
                if mx / lo - 1 >= small:
                    fl.append(mx / lo - 1)
                lo = mx = c[t]
            mx = max(mx, c[t])
        cy['fails'] = fl
        cy['dd_days'] = b - p
        cy['up_days'] = (cy['rec'] - b) if cy['rec'] is not None else None
    return out


# ================================================================ [2] 어깨 · 무릎 실제 경로
def shoulder_knee(sig, px, a, b, t0, t1, rule=None, mode='SK'):
    """mode SK = 어깨 매도 · 무릎 매수. 체결 = 결정 다음 날 px. → (주수 배율, 왕복 목록[(매도 결정, 매도 체결가, 매수 결정, 매수 체결가)], 끝에 밖이면 True)"""
    hold, head, ankle = True, sig[t0], None
    mult, rt_, cur = 1.0, [], None
    for t in range(t0, t1):
        if hold:
            head = max(head, sig[t])
            if sig[t] <= head * (1 - a / 100) + 1e-12:
                hold, ankle = False, sig[t]
                cur = [t, px[t + 1]]
        else:
            ankle = min(ankle, sig[t])
            if sig[t] >= ankle * (1 + b / 100) - 1e-12:
                hold, head = True, sig[t + 1]
                cur += [t, px[t + 1]]
                rt_.append(tuple(cur))
                mult *= cur[1] / cur[3]
                cur = None
    out_end = cur is not None
    if out_end:
        mult *= cur[1] / px[t1]
    return mult, rt_, out_end


def heat(sig, px, t0, t1):
    return {(a, b): shoulder_knee(sig, px, a, b, t0, t1) for a in AG_ for b in BG_}


def plateau(H):
    """3 × 3 칸(가운데 + 이웃 8칸) 모두 1 초과인 가운데 칸 목록."""
    out = []
    for a in AG_[1:-1]:
        for b in BG_[1:-1]:
            if all(H[(a + da, b + db)][0] > 1.0 for da in (-5, 0, 5) for db in (-5, 0, 5)):
                out.append((a, b))
    return out


def rule_mult(t0, t1):
    sp = [s for s in spells_real(rule_f_real) if t0 < s['t0'] <= t1]
    m = 1.0
    for s in sp:
        m *= s['mult']
    return m, sp


if __name__ == '__main__':
    i1 = bisect_left(DSX, E1_START)
    T1 = NX - 1
    # ---------------------------------------------------------------- [1]
    CY0 = cycles(DSX, NDXX, C2RX)
    ds85, c85, c285 = load_1985()
    CY85 = [cy for cy in cycles(ds85, c85, c285) if ds85[cy['p']] < DSX[0]]
    # ---------------------------------------------------------------- [2]
    H = {'E0': heat(NDXX, C2RX, 0, T1), 'E1': heat(NDXX, C2RX, i1, T1), 'E1px': heat(C2RX, C2RX, i1, T1), 'E0px': heat(C2RX, C2RX, 0, T1)}
    i85 = 0
    H['85'] = heat(c85, c285, i85, len(c85) - 1)
    PL = {k: plateau(v) for k, v in H.items()}
    R1 = {'E0': rule_mult(0, T1), 'E1': rule_mult(i1, T1)}
    # 손 공식 대조(반짝 반등 없는 주기에서는 공식 = 경로)
    def formula(D_, a, b):
        return 1.0 if D_ > -a / 100 else (1 - a / 100) / ((1 + D_) * (1 + b / 100))
    # ---------------------------------------------------------------- 보고서
    L_ = ['# 73단계(재설계) [1] 하락 주기 해부 · [2] 어깨 · 무릎 손익분기 지도', '',
          f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 자료 1999-04-01 ~ {DSX[-1]}(나스닥100 종가 · 2배 = 나스닥100 2배 합성 세전, 1999-04 ~ 는 QQQ 총수익 기준) · E0 = 1999-04 ~ · E1 = 2003-01 ~(닷컴 뺌) · 참고 1985 ~ (지수 가격 2배 합성) · 연구만", '']
    gate = bool(PL['E1'])
    L_ += [f"**[2] 결론: E1 지도에 1을 넘는 넓은 고원 {'있음' if gate else '없음'}** (고원 = 가운데 칸과 ±5%p 이웃 8칸이 모두 배율 1 초과 · E1 {len(PL['E1'])}칸 · E0 {len(PL['E0'])}칸 · 2배 가격 판단 E1 {len(PL['E1px'])}칸 · 참고 1985 ~ {len(PL['85'])}칸)", '',
           f"지금 룰 실제 누적 주수 배율: E0 {R1['E0'][0]:.2f} · E1 {R1['E1'][0]:.2f} (같은 기간 늘 보유 = 1.00)", '']
    # [1] 표
    L_ += ['## [1] 하락 주기 (나스닥100 고점 대비 10% 이상)', '',
           '| 고점일 | 바닥일 | 회복일(없으면 다음 주기 고점) | 깊이 지수 · 2배 | 고점→바닥 거래일 | 바닥→회복 거래일 | 반짝 반등(5% 이상 올랐다 신저가) |', '|---|---|---|---|---|---|---|']
    def row(ds, c, cy):
        rec = ds[cy['rec']] if cy['rec'] is not None else ('진행 중' if cy['open'] else f"회복 전 · 다음 고점 {ds[cy['end']]}")
        fl = f"{len(cy['fails'])}회 (" + ' · '.join(f"+{x*100:.0f}%" for x in cy['fails']) + ')' if cy['fails'] else '0회'
        return f"| {ds[cy['p']]} | {ds[cy['b']]}{' (진행 중 최저)' if cy['open'] else ''} | {rec} | {cy['depth']*100:.0f}% · {cy['depth2']*100:.0f}% | {cy['dd_days']} | {cy['up_days'] if cy['up_days'] is not None else '—'} | {fl} |"
    for cy in CY85:
        L_.append(row(ds85, c85, cy).replace('| ', '| (참고) ', 1))
    for cy in CY0:
        L_.append(row(DSX, NDXX, cy))
    # 요약
    def summ(cs):
        bins = [(-0.20, -0.10), (-0.30, -0.20), (-0.40, -0.30), (-1.0, -0.40)]
        cnt = [sum(1 for c in cs if lo < c['depth'] <= hi) for lo, hi in bins]
        fl = [x for c in cs for x in c['fails']]
        fb = [sum(1 for x in fl if lo <= x < hi) for lo, hi in ((0.05, 0.10), (0.10, 0.15), (0.15, 0.20), (0.20, 9))]
        return cnt, fl, fb
    for nm, cs in (('E0 (1999-04 ~)', CY0), ('E1 (2003-01 ~)', [c for c in CY0 if DSX[c['p']] >= E1_START])):
        cnt, fl, fb = summ(cs)
        L_ += ['', f"**{nm}** 주기 {len(cs)}개 · 깊이 10~20% {cnt[0]} · 20~30% {cnt[1]} · 30~40% {cnt[2]} · 40%+ {cnt[3]} · 반짝 반등 {len(fl)}번(5~10% {fb[0]} · 10~15% {fb[1]} · 15~20% {fb[2]} · 20%+ {fb[3]})"]
    # [2] 지도
    for k, nm in (('E1', 'E1 (2003-01 ~ · 신호 = 나스닥100)'), ('E0', 'E0 (1999-04 ~ · 신호 = 나스닥100)'), ('E1px', '비교: E1 · 신호 = 2배 상품 가격'), ('E0px', '비교: E0 · 신호 = 2배 상품 가격'), ('85', '참고: 1985-10 ~ (지수 가격 · 배당 없음)')):
        Hk = H[k]
        L_ += ['', f"## [2] 누적 주수 배율 지도 — {nm}", '', '행 = 어깨 a(머리 대비 −a% 매도) · 열 = 무릎 b(발목 대비 +b% 매수) · 굵게 = 1 초과 · ★ = 고원 가운데 칸 · 괄호 = 왕복 수', '',
               '| a \\ b | ' + ' | '.join(f"{b}%" for b in BG_) + ' |', '|---|' + '---|' * len(BG_)]
        for a in AG_:
            cells = []
            for b in BG_:
                m, rt_, oe = Hk[(a, b)]
                s = f"{m:.2f}"
                s = f"**{s}**" if m > 1 else s
                cells.append(s + ('★' if (a, b) in PL[k] else '') + f" ({len(rt_)}{'+' if oe else ''})")
            L_.append(f"| {a}% | " + ' | '.join(cells) + ' |')
        best = max(Hk, key=lambda x: Hk[x][0])
        L_ += ['', f"가장 높은 칸 a{best[0]} b{best[1]} = {Hk[best][0]:.2f} · 1 초과 칸 {sum(1 for v in Hk.values() if v[0] > 1)} / {len(Hk)}"]
    # 왜 고원이 없나 — E1 위쪽 칸들의 왕복과 한 왕복 빼기 · 지금 룰 E1 구간
    L_ += ['', '## 왜 E1 에 고원이 없나', '', 'E1 지도에서 1 을 넘는 칸은 a 25 · 30 두 줄에 몰려 있고 바로 위아래 줄(a 20 · 35)은 대부분 1 아래 → 넓은 고원이 아니라 띠. 그 띠의 왕복을 하나씩 빼 보면:', '',
           '| 칸 | 왕복(매도 → 매수 · 배율) | 하나씩 뺀 누적 배율 |', '|---|---|---|']
    for a, b in sorted(H['E1'], key=lambda x: -H['E1'][x][0])[:5]:
        m, rt_, oe = H['E1'][(a, b)]
        L_.append(f"| a{a} b{b} = {m:.2f} | " + ' · '.join(f"{DSX[s]} → {DSX[bt]} {sp/bp:.2f}" for s, sp, bt, bp in rt_) + ' | ' + ' · '.join(f"{m/(sp/bp):.2f}" for s, sp, bt, bp in rt_) + ' |')
    m1, sp1 = R1['E1']
    nl = sum(1 for s in sp1 if s['mult'] < 1)
    L_ += ['', f"지금 룰 E1 방어 구간 {len(sp1)}개 중 {nl}개가 배율 1 미만(판 값보다 비싸게 다시 삼) · 1 초과는 " + ' · '.join(f"{DSX[s['t0']]} {s['mult']:.2f}" for s in sp1 if s['mult'] > 1) + f" → 누적 {m1:.2f}. (주수만 본 값 — 방어 중 현금 이자 · 낙폭 · 도달확률 효과는 빠짐)", '',
           '| 지금 룰 E1 구간 시작(체결) | 끝 | 배율 |', '|---|---|---|']
    for s in sp1:
        L_.append(f"| {DSX[s['t0']]} | {DSX[s['t1']] if s['t1'] is not None else '진행 중'} | {s['mult']:.2f} |")
    # 이론 공식 지도(주기 깊이 분포 넣기) — 참고
    L_ += ['', '## 이론 공식으로 본 손익분기 깊이 (배율 = (1 − a) ÷ ((1 − D) × (1 + b)) = 1 이 되는 D)', '', '| a \\ b | ' + ' | '.join(f"{b}%" for b in BG_) + ' |', '|---|' + '---|' * len(BG_)]
    for a in AG_:
        L_.append(f"| {a}% | " + ' | '.join(f"{(1 - (1 - a/100) / (1 + b/100))*100:.0f}%" for b in BG_) + ' |')
    L_ += ['', '읽는 법: 그 칸에서 주수가 늘려면 주기 깊이가 이 값보다 깊어야 함(반짝 반등 없이 한 번 팔고 한 번 살 때).', '',
           '## 시험', '',
           f"- 손 공식 = 경로 계산(가짜 경로 100 → 70 → 100 · a 20 · b 20): 공식 {formula(-0.30, 20, 20):.4f} · 경로 {shoulder_knee([100, 90, 80, 70, 75, 84, 90, 100, 100], [100, 90, 80, 70, 75, 84, 90, 100, 100], 20, 20, 0, 8)[0]:.4f}",
           f"- 사용자 예시(418660 머리 53,900 · a 20 → 43,120 · b 20 → 발목 28,155 × 1.2 = 33,786): 배율 {43120/33786:.2f}", '',
           '## 제가 정한 것', '',
           '1. 주기 = 10% 지그재그(사후). 반등 고점이 머리 아래이고 다음 바닥이 더 낮으면 같은 주기로 합침(반짝 반등). 더 높은 바닥이면 새 주기. 회복 = 머리 종가 회복 날.',
           '2. 반짝 반등 = 고점 → 바닥 사이에서 그때까지 최저 대비 5% 이상 올랐다가 다시 신저가로 간 것.',
           '3. 지도 = 기간 전체 실제 경로를 한 번에 따라감(주기를 떼어 넣지 않음 → 반짝 반등 때 사고팔기 여러 번이 자동 반영). 머리 = 마지막 매수 뒤 지수 최고 · 발목 = 매도 뒤 지수 최저. 체결 = 다음 날 2배 종가. 비용 · 이자 없음(주수 정의 그대로). 끝에 밖이면 마지막 종가로 임시 계산(+ 표시).',
           '4. 고원 = 가운데 칸과 ±5%p 이웃 8칸 모두 1 초과(격자 안쪽 칸만). 관문은 E1 지도.',
           f"5. E1 = 2003-01 부터 경로 시작(닷컴 뺌 · 부트스트랩 E1 과 같은 뜻). 지금 룰 배율은 같은 기간 안에서 시작한 방어 구간 곱.", '', f"실행 {elapsed()}", '']
    write_md(BASE_DIR / 'STAGE73_cycles_breakeven.md', L_)
    print('고원 E1', PL['E1'], 'E0', PL['E0'], 'E1px', PL['E1px'], '85', PL['85'])
    print('지금 룰', R1['E0'][0], R1['E1'][0])
    for k in ('E1', 'E0'):
        print(k, 'best', max(H[k].items(), key=lambda x: x[1][0])[0], max(v[0] for v in H[k].values()), '1초과', sum(1 for v in H[k].values() if v[0] > 1))
    print('주기 수', len(CY0), elapsed())
