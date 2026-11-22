# -*- coding: utf-8 -*-
"""28-1 사전확인. IG 스프레드(BAMLC0A0CM)로 HY 단독 매도의 진짜/가짜를 가를 수 있는가 — 백테스트 전 표 -> STAGE28_1_PRECHECK_IG.md / stage28_1_precheck.json
현행 HY 단독 매도(2단계 진단과 같은 분류) 각각에 대해 신호 확정일의 IG OAS · 126일 저점 대비 상승폭 · 20일 전 대비. 사용: py -3.11 -B stage28_1_precheck.py"""
from s24_lib import *
from s24_lib import _read_csv

GS = [0.25, 0.5, 0.75, 1.0]
SLOW = [('2000', D(2000, 3, 1), D(2002, 10, 31)), ('2008', D(2007, 10, 1), D(2009, 3, 31)), ('2022', D(2022, 1, 1), D(2022, 12, 31))]
FAST = [('2011', D(2011, 7, 1), D(2011, 9, 30)), ('2018', D(2018, 10, 1), D(2018, 12, 31)), ('2020', D(2020, 2, 1), D(2020, 4, 30)), ('2025', D(2025, 2, 1), D(2025, 4, 30))]
_, _rows = _read_csv(DATA / 'ig_history.csv')
IGD, IGV = [D.fromisoformat(r[0]) for r in _rows], [float(r[1]) for r in _rows]
IG_TR = rmin(IGV, 126)
IG_RISE = [None if t is None else v - t for v, t in zip(IGV, IG_TR)]
IG_MOM = [None if i < 20 else IGV[i] > IGV[i - 20] for i in range(len(IGV))]
HY_TR = rmin(hv, 126)
HY_RISE = [None if t is None else v - t for v, t in zip(hv, HY_TR)]
IGPOS = {d: i for i, d in enumerate(IGD)}
HYPOS = {d: i for i, d in enumerate(hd)}


def at(pos, dates, d):
    """d 이하 최근 날짜의 색인."""
    i = bisect_right(dates, d) - 1
    return i if i >= 0 else None


EV = []
for sym in SYMS:
    r = R[sym]
    c = current()[sym]
    exp, ctx = c['exp'], c['ctx']
    ds, adj = r.ds, r.adj
    for a, b in episodes(exp):
        i0 = a + 1                                   # 매도 체결
        i1 = b + 1 if b + 1 < len(ds) else len(ds) - 1
        ma_t, hy_t = ctx['ma_def'][a], ctx['hy_def'][a]
        trig = '둘 다' if (ma_t and hy_t) else ('MA 단독' if ma_t else 'HY 단독')
        tag = '강세장'
        for name, s0, s1 in SLOW:
            if ds[i0] <= s1 and ds[i1] >= s0:
                tag = '느린 ' + name
        if tag == '강세장':
            for name, s0, s1 in FAST:
                if ds[i0] <= s1 + dt.timedelta(days=45) and ds[i1] >= s0:
                    tag = '빠른 ' + name
        if trig != 'HY 단독':
            continue
        ki, kh = at(IGPOS, IGD, ds[a]), at(HYPOS, hd, ds[a])
        last5 = range(ki - 4, ki + 1)
        EV.append({'sym': sym, 'sig': ds[a], 'sell': ds[i0], 'buy': ds[i1], 'open': b + 1 >= len(ds), 'tag': tag, 'real': tag != '강세장', 'cost': adj[i1] / adj[i0] - 1, 'days': i1 - i0,
                   'hy': hv[kh], 'hy_rise': HY_RISE[kh], 'ig': IGV[ki], 'ig_rise': IG_RISE[ki], 'ig_mom': IG_MOM[ki], 'ig_rise_min5': min(IG_RISE[k] for k in last5), 'ig_mom_all5': all(IG_MOM[k] for k in last5)})
N = {s: sum(1 for e in EV if e['sym'] == s) for s in SYMS}
real, fake = [e for e in EV if e['real']], [e for e in EV if not e['real']]


def blocked(e, G):
    """신호 확정일까지 5일 연속 'IG ≥ 저점 + G AND IG > 20일 전' 을 못 채움 → 그날 경보 무효."""
    return not (e['ig_rise_min5'] >= G - 1e-9 and e['ig_mom_all5'])


TH = {}
for G in GS:
    fb = [e for e in fake if blocked(e, G)]
    rb = [e for e in real if blocked(e, G)]
    ufb, urb = sorted({e['sig'] for e in fb}), sorted({e['sig'] for e in rb})
    TH[G] = {'fake_blocked': len(fb), 'real_missed': len(rb), 'fake_dates': ufb, 'real_dates': urb, 'ok': len(rb) == 0 and len(fb) >= 6,
             'real_list': [f"{e['sym']} {e['sig']}({e['tag']} · IG +{e['ig_rise_min5']:.2f}{'' if e['ig_mom_all5'] else ' · 20일 전 이하'})" for e in rb]}
OK = [G for G in GS if TH[G]['ok']]
st = lambda xs: (min(xs), q(xs, .5), max(xs)) if xs else None
DIST = {'real': st([e['ig_rise'] for e in real]), 'fake': st([e['ig_rise'] for e in fake]), 'real5': st([e['ig_rise_min5'] for e in real]), 'fake5': st([e['ig_rise_min5'] for e in fake])}

L = ['# 28-1 사전확인. IG 스프레드로 HY 단독 매도의 진짜 / 가짜를 가를 수 있는가', '',
     f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 가격 자료 끝 {R['SPY'].ds[-1]} · IG OAS {IGD[0]} ~ {IGD[-1]} ({len(IGD)}일) · 현행 룰 변경 없음 · **백테스트 아님(표만)**", '',
     '## 제가 정한 것', '',
     '1. **IG 자료**: FRED BAMLC0A0CM(ICE BofA US Corporate Index OAS). FRED 가 지금은 최근 3년(2023-11~)만 내주므로, 1996-12-31~2024-06-20 은 웹 아카이브에 보존된 FRED 원문 파일(`web.archive.org/web/20230928082418/…/data/BAMLC0A0CM.txt` · `…/20240623204207/…`)에서, 그 뒤는 FRED 현재 CSV 에서 가져와 `data/ig_history.csv` 로 합침. 겹치는 158일 값 차이 0. 빈 구간(5일 초과) 없음.',
     '2. **HY 단독 매도 · 진짜/가짜** = 2단계 진단(`stage2_diag.py`)과 같은 분류: 매도 신호 확정일에 HY leg 만 켜져 있으면 HY 단독. 방어 기간이 느린 약세장(2000-03~2002-10 · 2007-10~2009-03 · 2022) 또는 빠른 폭락(2011-07~09 · 2018-10~12 · 2020-02~04 · 2025-02~04, 뒤 45일 여유)에 걸치면 **진짜**, 아니면 강세장 허위 경보 = **가짜**.',
     '3. **IG 상승폭** = IG − IG 의 126거래일 최저(HY leg 과 같은 정의, IG 달력). **20일 전보다 높음** = IG > 20거래일 전 IG. 값은 매도 **신호 확정일**(체결 전날) 기준. 본 측정 룰이 "5일 연속 둘 다 충족"이므로 **확정일까지 5일의 최소 상승폭 · 5일 모두 20일 전보다 높았는지**도 같이 적음.',
     '4. **임계 G 에서 "걸러짐"** = 확정일까지 5일 연속 [IG ≥ 저점 + G AND IG > 20일 전] 을 채우지 못함(그날 경보 무효). 며칠 뒤 IG 가 따라오면 늦게 발동할 수 있으나 사전확인에선 그날 기준만 봄.',
     '5. **✓ 기준(지시문)**: 진짜를 1건도 안 놓치면서 가짜 ≥ 6건을 거르는 임계가 있으면 ✓. 건수는 지시문처럼 SPY · QQQ 사건을 따로 셈(HY 경보 날짜는 두 지수가 같아 겹침 — 날짜 기준 건수 병기).', '',
     '## 결론', '', '(표를 보고 작성)', '',
     f"## HY 단독 매도 {len(EV)}건 (SPY {N['SPY']} · QQQ {N['QQQ']}) — 진짜 {len(real)} · 가짜 {len(fake)}", '',
     '| 지수 | 신호 확정일 → 매도 체결 | 재매수 체결 | 2단계 분류 | 재매수가/매도가 − 1 | HY · 저점 대비 | IG OAS · 저점 대비 | IG 20일 전보다 높음 | 5일 최소 IG 상승폭 · 5일 모두 상승 중 | 판독 |', '|---|---|---|---|---|---|---|---|---|---|']
for e in sorted(EV, key=lambda x: (x['sig'], x['sym'])):
    read = '둘 다 튐' if (e['ig_rise'] >= 0.5 and e['ig_mom']) else ('IG 약하게 따라옴' if e['ig_rise'] >= 0.25 else 'HY 만 튐')
    L.append(f"| {e['sym']} | {e['sig']} → {e['sell']} | {e['buy']}{' (진행 중)' if e['open'] else ''} | {'**진짜** ' + e['tag'] if e['real'] else '가짜(강세장)'} | {e['cost']*100:+.1f}% | {e['hy']:.2f} · +{e['hy_rise']:.2f} | {e['ig']:.2f} · **+{e['ig_rise']:.2f}** | {OX(e['ig_mom'])} | +{e['ig_rise_min5']:.2f} · {OX(e['ig_mom_all5'])} | {read} |")
L += ['', '## IG 상승폭 분포 (%p)', '', '| 그룹 | 건수 | 확정일 상승폭 최소 / 중앙 / 최대 | 5일 최소 상승폭 최소 / 중앙 / 최대 | 5일 모두 상승 중 |', '|---|---|---|---|---|',
      f"| 진짜 | {len(real)} | " + ' / '.join(f"+{x:.2f}" for x in DIST['real']) + ' | ' + ' / '.join(f"+{x:.2f}" for x in DIST['real5']) + f" | {sum(1 for e in real if e['ig_mom_all5'])}/{len(real)} |",
      f"| 가짜 | {len(fake)} | " + ' / '.join(f"+{x:.2f}" for x in DIST['fake']) + ' | ' + ' / '.join(f"+{x:.2f}" for x in DIST['fake5']) + f" | {sum(1 for e in fake if e['ig_mom_all5'])}/{len(fake)} |", '',
      '## 임계별 — 가짜 중 걸러지는 건수 / 진짜 중 놓치는 건수', '', '| G(%p) | 가짜 걸러짐(사건 · 날짜 기준) | 진짜 놓침(사건 · 날짜 기준) | 놓치는 진짜 | ✓ |', '|---|---|---|---|---|']
for G in GS:
    t = TH[G]
    L.append(f"| {G} | {t['fake_blocked']}/{len(fake)} · {len(t['fake_dates'])}일 | **{t['real_missed']}/{len(real)}** · {len(t['real_dates'])}일 | {' · '.join(t['real_list']) or '—'} | {'✓' if t['ok'] else '✗'} |")
L += ['', f"**사전확인: {'✓ — 임계 ' + ', '.join(str(g) for g in OK) if OK else '✗ — 진짜를 안 놓치면서 가짜 6건 이상 거르는 임계 없음'}**", '', f"실행 {elapsed()}", '']
write_md(BASE / 'STAGE28_1_PRECHECK_IG.md', L)
json.dump({'events': EV, 'dist': DIST, 'thresholds': {str(g): v for g, v in TH.items()}, 'ok': OK, 'counts': N}, open(BASE / 'stage28_1_precheck.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
print('\n'.join(L[14:]))
