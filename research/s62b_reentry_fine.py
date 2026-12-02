# -*- coding: utf-8 -*-
"""62-b단계. 재매수 일수 촘촘하게 다시 재기 — 측정만 · 룰 숫자 · 봇 변경 없음.
한 번에 한 축: HY 해제 일수 nx 5 ~ 30 (지금 20) · 200일선 위 연속일 B 5 ~ 25 (지금 15) · 1일 간격. 나머지는 지금 값.
엔진 = eng_defaults.eng_d(부부 ISA · 2배 + 룰 · 418660 환율 2배 · F2) · 세후 부트스트랩 블록 252 · 1,000경로 · 61단계 E0 ~ E4 풀 · 같은 시드.
변경 후보 기준(재기 전 고정 · 넷 다): ① E0 도달 +2%p 이상 · 원금손실 같거나 낮음 ② E1~E4 중 셋 이상 같은 방향 ③ 앞뒤 2일(5칸) 모두 같은 방향(E0)
  ④ 실제 날짜 2배 계좌 2000 · 2008 · 2022 큰 하락 낙폭이 지금 값보다 5%p 넘게 나빠지지 않음.
사용: py -3.11 -B s62b_reentry_fine.py [--sample] [--workers N]"""
import sys
import json as _json
import datetime as dt
from multiprocessing import Pool
from s58b_fx2_isa import *
from s61_leave_one_out import pool61, EV
from eng_defaults import eng_d, kr_path
from s24_lib import ma_states_arr, hy_states_arr
from s34_lib import CUR7, HYLAG, cal
from s68_multifactor_vote import real_stats, run_eng

EK = ['E0', 'E1', 'E2', 'E3', 'E4']
CURV = {'nx': 20, 'B': 15}
AX = {'nx': list(range(5, 31)), 'B': list(range(5, 26))}
AXN = {'nx': 'HY 해제 일수', 'B': '200일선 위 연속일'}
COL = {'E0': '#1f2937', 'E1': '#2563eb', 'E2': '#dc2626', 'E3': '#16a34a', 'E4': '#d97706'}
CELLS = [('nx', v) for v in AX['nx']] + [('B', v) for v in AX['B'] if v != CURV['B']]
BASEC = ('nx', 20)


def cfg(c):
    p = dict(CUR7)
    p[c[0]] = c[1]
    return p


def sigs(close, hy, p):
    m_ = ma_states_arr(close, 200, p['S'], p['B'])
    h_ = hy_states_arr(hy, p['win'], p['margin'], p['ne'], p['nx'], p['lag'])
    h_ = [False] * HYLAG + h_[:-HYLAG]
    ex = [0.0 if (a or b) else 1.0 for a, b in zip(m_, h_)]
    return [ex[0]] + ex[:-1]


_PP = {}


def task(arg):
    e, pid = arg
    if e not in _PP:
        _PP[e] = pool61(e, 252)
    js = _PP[e][pid]
    adj, close, hy, rt, ckr, f1, f2 = make_path3(js, BLOCK)
    kr = kr_path(js, BLOCK)
    c1 = synth(adj, rt, 1)
    ci = cumidx([max(0.0, z - 0.4) / 100 / 252 for z in rt])
    P = [c1, synth_krw2(adj, rt, f2), c1, synth(adj, rt, 2)]
    out, cache = {}, {}
    for c in CELLS:
        hs = sigs(close, hy, cfg(c))
        hk = tuple(hs)
        if hk not in cache:
            ev = hs[K0:E33 + 1]
            cache[hk] = run_eng(P, ci, f2, kr, hs) + (1 - sum(ev) / len(ev),)
        out[c] = cache[hk]
    if pid < 20:
        out['chk'] = int(sigs(close, hy, cfg(BASEC)) != path_signals(close, hy))
    return (e, pid), out


def svg_chart(ax, AG, base):
    """일수(가로) × 도달(세로) 선 그래프 · 판 5개 · 지금 값 세로선 (SVG 직접)."""
    xs = AX[ax]
    W, H, L, R, T, B_ = 720, 420, 60, 110, 40, 50
    ys = [AG[(e, (ax, v) if (ax, v) in CELLS else BASEC)]['succ'] * 100 for e in EK for v in xs]
    y0, y1 = (int(min(ys)) // 5) * 5, (int(max(ys)) // 5 + 1) * 5
    X = lambda v: L + (v - xs[0]) / (xs[-1] - xs[0]) * (W - L - R)
    Y = lambda p: T + (y1 - p) / (y1 - y0) * (H - T - B_)
    s = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" font-family="sans-serif" font-size="12">',
         f'<rect width="{W}" height="{H}" fill="#ffffff"/>',
         f'<text x="{L}" y="22" font-size="14" font-weight="bold">62-b · {AXN[ax]} × 9.58억 도달(%) · 판 5개 · 2배 + 룰 · eng_d</text>']
    for p in range(y0, y1 + 1, 5):
        s.append(f'<line x1="{L}" x2="{W-R}" y1="{Y(p):.1f}" y2="{Y(p):.1f}" stroke="#e5e7eb"/><text x="{L-8}" y="{Y(p)+4:.1f}" text-anchor="end" fill="#6b7280">{p}</text>')
    for v in xs:
        if v % 5 == 0:
            s.append(f'<text x="{X(v):.1f}" y="{H-B_+18}" text-anchor="middle" fill="#6b7280">{v}</text>')
    s.append(f'<text x="{(L+W-R)/2:.0f}" y="{H-12}" text-anchor="middle" fill="#374151">{AXN[ax]}(일)</text>')
    cv = CURV[ax]
    s.append(f'<line x1="{X(cv):.1f}" x2="{X(cv):.1f}" y1="{T}" y2="{H-B_}" stroke="#9ca3af" stroke-dasharray="4 3"/><text x="{X(cv)+4:.1f}" y="{T+12}" fill="#6b7280">지금 {cv}</text>')
    for i, e in enumerate(EK):
        pts = ' '.join(f"{X(v):.1f},{Y(AG[(e, (ax, v) if (ax, v) in CELLS else BASEC)]['succ']*100):.1f}" for v in xs)
        s.append(f'<polyline points="{pts}" fill="none" stroke="{COL[e]}" stroke-width="{2.4 if e == "E0" else 1.6}"/>')
        s.append(f'<line x1="{W-R+12}" x2="{W-R+30}" y1="{T+10+i*20}" y2="{T+10+i*20}" stroke="{COL[e]}" stroke-width="2.4"/><text x="{W-R+34}" y="{T+14+i*20}">{e} {EV[e][0]}</text>')
    s.append('</svg>')
    return '\n'.join(s)


if __name__ == '__main__':
    nw = int(sys.argv[sys.argv.index('--workers') + 1]) if '--workers' in sys.argv else 1
    NB = 5 if SAMPLE else N_BOOT
    CQ = cal('QQQ')
    RS = {c: real_stats([x == 0.0 for x in CQ.exp(cfg(c))]) for c in CELLS}
    print('실제 날짜', elapsed())
    blocks()
    jobs = [(e, i) for e in EK for i in range(NB)]
    if nw > 1:
        with Pool(nw) as pool:
            BR = dict(pool.map(task, jobs, chunksize=4))
    else:
        BR = dict(task(j) for j in jobs)
    print('부트스트랩', len(BR), elapsed())

    def agg(e, c):
        rs = [BR[(e, i)][c] for i in range(NB)]
        return {'succ': sum(1 for z in rs if z[0] >= NEED35) / NB, 'below': sum(1 for z in rs if z[0] < PRIN) / NB, 'mdd50': q([z[1] for z in rs], .5), 'defr': sum(z[2] for z in rs) / NB}
    AG = {(e, c): agg(e, c) for e in EK for c in CELLS}
    base = {e: AG[(e, BASEC)] for e in EK}
    gc = lambda ax, v: (ax, v) if (ax, v) in CELLS else BASEC
    TEST = [{'what': '경로 신호: 지금 값 칸 = 엔진 path_signals 다른 경로 수(경로 20개 × 5판)', 'got': float(sum(BR[(e, i)]['chk'] for e in EK for i in range(min(NB, 20)))), 'exp': 0.0, 'tol': 0}]
    if not SAMPLE:
        g65 = _json.load(open(BASE_DIR / 'STAGE65_wife_general.json', encoding='utf-8'))['G']['E0|2|d65']
        TEST.append({'what': 'E0 지금 값 도달 + 원금손실 = 65단계 d65', 'got': base['E0']['succ'] + base['E0']['below'], 'exp': g65['succ'] + g65['below'], 'tol': 1e-12})
    for t in TEST:
        t['ok'] = abs(t['got'] - t['exp']) <= t['tol'] + 1e-12

    def better(e, c):
        return AG[(e, c)]['succ'] > base[e]['succ'] + 1e-12 and AG[(e, c)]['below'] <= base[e]['below'] + 1e-12
    J = {}
    for ax in AX:
        for v in AX[ax]:
            c = gc(ax, v)
            if v == CURV[ax]:
                continue
            j1 = AG[('E0', c)]['succ'] >= base['E0']['succ'] + 0.02 - 1e-12 and AG[('E0', c)]['below'] <= base['E0']['below'] + 1e-12
            n2 = sum(better(e, c) for e in EK[1:])
            win = [w for w in range(v - 2, v + 3) if w in AX[ax]]
            j3 = len(win) == 5 and all(w != CURV[ax] and better('E0', gc(ax, w)) for w in win)
            dd0, dd1 = RS[BASEC]['dd'], RS[c]['dd']
            j4 = all(b_ >= a_ - 0.05 - 1e-12 for a_, b_ in zip(dd0, dd1))
            J[(ax, v)] = {'j1': j1, 'n2': n2, 'j2': n2 >= 3, 'j3': j3, 'j4': j4}
    PASS = [k for k, j in J.items() if j['j1'] and j['j2'] and j['j3'] and j['j4']]
    for ax in AX:
        (BASE_DIR / f'STAGE62b_{ax}.svg').write_text(svg_chart(ax, AG, base), encoding='utf-8')
    pc = lambda v: f"{v*100:.1f}"
    pp = lambda v: f"{v*100:+.1f}%p"
    if PASS:
        l1 = '변경 후보 있음 — ' + ' · '.join(f"{AXN[a]} {v}일" for a, v in PASS) + ' (룰은 안 바꿈 · 보고만)'
    else:
        l1 = '변경 후보 없음'
    best = {ax: max([v for v in AX[ax] if v != CURV[ax]], key=lambda v: (AG[('E0', gc(ax, v))]['succ'], -AG[('E0', gc(ax, v))]['below'])) for ax in AX}
    l2 = '축마다 E0 도달 최고 칸: ' + ' · '.join(f"{AXN[ax]} {best[ax]}일 {pc(AG[('E0', gc(ax, best[ax]))]['succ'])} · {pc(AG[('E0', gc(ax, best[ax]))]['below'])} (지금 {CURV[ax]}일 {pc(base['E0']['succ'])} · {pc(base['E0']['below'])})" for ax in AX)
    L_ = ['# 62-b단계. 재매수 일수 촘촘하게 다시 재기 (측정만)', '', f"**{l1}**", '', l2, '',
          f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 자료 끝 {DS[-1]} · 세후 부트스트랩 {NB}경로 × 블록 252(61단계 E0 ~ E4 풀 · 같은 시드) · N = {NEED35/1e8:.2f}억 · 원금 {PRIN/1e8:.2f}억 · **측정만 · 룰 숫자 · 봇 변경 없음**" + (' · **표본 실행**' if SAMPLE else ''), '',
          '엔진 = `eng_defaults.eng_d`(부부 ISA · 2배 + 룰 · 418660 환율 2배 · F2 · ISA 방어 현금 원화). 62단계는 옛 한 계좌 엔진(eng_d62)이라 숫자가 조금 다름.', '',
          '변경 후보 기준(재기 전 고정 · 넷 다): ① E0 도달 +2%p 이상 · 원금손실 같거나 낮음 ② E1~E4 중 셋 이상 같은 방향(도달 높고 원금손실 같거나 낮음) ③ 그 칸 앞뒤 2일(5칸) 모두 E0 같은 방향 ④ 실제 날짜 2배 계좌 2000 · 2008 · 2022 낙폭이 지금 값보다 5%p 넘게 나빠지지 않음.', '']
    for ax in AX:
        L_ += [f"## {AXN[ax]} (지금 {CURV[ax]}일 · 나머지 지금 값)", '', f"![{AXN[ax]}](STAGE62b_{ax}.svg)", '',
               '| 일 | E0 도달 · 손실 · 낙폭 중앙 | E1 | E2 | E3 | E4 | 방어 비율(부트 E0 · 실제) | 헛경보 · 매도 | 큰 하락 2000 / 2008 / 2022 | ① | ② | ③ | ④ |', '|---|---|---|---|---|---|---|---|---|---|---|---|---|']
        for v in AX[ax]:
            c = gc(ax, v)
            a0, r = AG[('E0', c)], RS[c]
            cells = f"| {'**' + str(v) + '**' if v == CURV[ax] else v} | {pc(a0['succ'])} · {pc(a0['below'])} · {a0['mdd50']*100:.0f}% | " + ' | '.join(f"{pc(AG[(e, c)]['succ'])} · {pc(AG[(e, c)]['below'])}" for e in EK[1:]) + \
                f" | {a0['defr']*100:.0f}% · {r['def']*100:.0f}% | {r['fa']} · {r['sells']} | {' / '.join(f'{x*100:.0f}%' for x in r['dd'])}"
            if v == CURV[ax]:
                cells += ' | 기준 | | | |'
            else:
                j = J[(ax, v)]
                cells += f" | {'O' if j['j1'] else 'X'} {pp(a0['succ'] - base['E0']['succ'])} · {pp(a0['below'] - base['E0']['below'])} | {'O' if j['j2'] else 'X'} {j['n2']}/4 | {'O' if j['j3'] else 'X'} | {'O' if j['j4'] else 'X'} |"
            L_.append(cells)
        L_.append('')
    L_ += ['## 제가 정한 것', '',
           '1. **같은 방향** = 도달이 지금 값보다 높고 원금손실은 같거나 낮음(68단계와 같음). ③ 의 5칸에 지금 값이 끼면(예: 18 ~ 22 에 20) 통과 못 함으로 봄 — 지금 값은 자기 자신보다 나을 수 없음. 격자 끝(앞뒤 2일이 격자 밖)도 통과 못 함.',
           '2. **헛경보 · 큰 하락 낙폭 · 실제 방어 비율** = 실제 날짜 1999-04 ~ 나스닥100 2배(세전 · 적립 없음 · 체결 다음 날 · 매매비용 0.1%), 공식 신호 계산(cal) 그대로 숫자만 바꿈. 헛경보 = 재매수 체결가 > 매도 체결가.',
           '3. **부트스트랩 방어 비율** = 경로마다 적립 시작(2027-01) ~ 2033 말 방어 날 비율의 평균.', '',
           '## 시험', '', '| 대조 | 이번 | 기대 | 일치 |', '|---|---|---|---|']
    for t in TEST:
        L_.append(f"| {t['what']} | {t['got']:.6g} | {t['exp']:.6g} | {'O' if t['ok'] else 'X'} |")
    L_ += ['', f"실행 {elapsed()}", '']
    write_md(BASE_DIR / ('STAGE62b_sample.md' if SAMPLE else 'STAGE62b_reentry_fine.md'), L_)
    if not SAMPLE:
        _json.dump({'summary': [l1, l2], 'pass': [list(k) for k in PASS], 'boot': {f"{e}|{c[0]}|{c[1]}": v for (e, c), v in AG.items()},
                    'real': {f"{c[0]}|{c[1]}": v for c, v in RS.items()}, 'judge': {f"{k[0]}|{k[1]}": v for k, v in J.items()}, 'test': TEST},
                   open(BASE_DIR / 'STAGE62b_reentry_fine.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
    print(l1)
    print(l2)
    print('시험', sum(t['ok'] for t in TEST), '/', len(TEST))
    print('끝', elapsed())
