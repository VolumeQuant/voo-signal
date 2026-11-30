# -*- coding: utf-8 -*-
"""62단계부터 쓰는 세후 엔진 기본값(2026-12-01 사용자 지시). 40~61단계 숫자는 다시 재지 않음 — 그 단계들은 ISA 총 2억 · ISA 방어 현금 달러 가정.
기본값:
  ① ISA 총 한도 1억(지난 단계는 2억)
  ② ISA 가입 2026-12 · 2026년 한도 2,000만을 2027년으로 이월 → 2027년 연 한도 4,000만, 2028년부터 2,000만
     예: 2027-01 일시금 2,000만 + 월 320만 × 12 + 2월 인센 → 연 4,000만 안이면 전부 ISA
  ③ ISA 몫(1배 · 2배 버킷) 방어 현금 = 원화 현금(이자 = 한국 3개월 금리 FRED IR3TIB01KRM156N, 58단계 3절 추가 2 의 B 방식) · 일반계좌 몫은 달러 그대로
엔진 = 57단계 eng 를 두 줄만 고친 사본(연 한도를 해마다 다르게 · 버킷별 현금 지수). 지난 단계 코드는 안 바꿈.
★ 64단계부터 eng_d = 부부 ISA 두 계좌(파일 아래 절 · HANDOFF 2-22) · 위 ①~③ 의 한 묶음 엔진은 eng_d62 로 이름이 바뀜.
★ 65단계부터 아내 ISA = 일반형 · 2026-12 가입 · 2027 4,000만(이월) · 2028~ 2,000만 · 공제 200만(HANDOFF 2-23) · 64단계 아내 ISA(서민형)는 ACC_WIFE64 · ACC_DEFAULT64.
쓰는 법: from eng_defaults import eng_d, kr_path · 경로마다 kr = kr_path(js, Lb) 를 만들어 eng_d(..., kr=kr) 로 부름(FX None 이면 환율 고정)."""
import s57_video_ladder as _S57
from s57_video_ladder import BASE_DIR, DATA, DS, NP, cumidx

_src = open(BASE_DIR / 's57_video_ladder.py', encoding='utf-8').read()
_f = _src[_src.index('def eng('):_src.index('\n\n\n', _src.index('def eng('))]
_P = [('        isa=None, track=False, log=None):', '        isa=None, track=False, log=None, CAB=None):'),
      ('                    C[b] *= rc', '                    C[b] *= (CAB[b][t] / CAB[b][t - 1]) if (CAB and CAB[b]) else rc'),
      ('ISAY - used.get(y, 0.0)', '(ISAY.get(y, ISAY[\'*\']) if isinstance(ISAY, dict) else ISAY) - used.get(y, 0.0)')]
for a, b in _P:
    assert _f.count(a) == 1, a
    _f = _f.replace(a, b)
_ns = dict(vars(_S57))
exec(compile(_f, 'eng_defaults_eng', 'exec'), _ns)
eng_x = _ns['eng']                                    # 기본값 없이 고친 엔진(isa · CAB 를 직접 줌)

ISA_DEFAULT = ({'*': 2000e4, 'first': 4000e4}, 1e8)   # (연 한도 · 'first' = 적립 첫해(2027) 이월 포함, 총 한도). 부트스트랩 달력의 해(YRB)는 2001~ 이라 첫해를 YR[t0] 로 바꿔 넣음
_kr = {}
with open(DATA / 'fred_IR3TIB01KRM156N.csv', encoding='utf-8') as f_:
    next(f_)
    for ln in f_:
        d_, v_ = ln.strip().split(',')
        if v_ and v_ != '.':
            _kr[d_[:7]] = float(v_)
KRP = [_kr.get(f"{d.year}-{d.month:02d}", _kr[max(_kr)]) for d in DS]
KRC = [KRP[k] for k in range(1, len(DS))]


def kr_path(js, Lb):
    """블록과 같은 날짜의 한국 3개월 금리(% 연율) — make_path 의 금리와 같은 방식으로 이어 붙임."""
    out = [KRP[0]]
    for j in js:
        out.extend(KRC[j:j + Lb])
        if len(out) >= NP:
            break
    return out[:NP]


def krw_cash(kr, fx=None):
    """원화 현금 지수를 달러 단위로(엔진이 × 환율로 평가하므로). fx None 이면 환율 고정."""
    idx = cumidx([max(0.0, z) / 100 / 252 for z in kr])
    return idx if fx is None else [v * fx[0] / f for v, f in zip(idx, fx)]


def eng_d62(Pb, CA, hsb, FX, YR, MAY, sched, t0, t1, kr=None, isa=None, isa_cash='krw', **kw):
    """62 · 63단계 기본값 엔진(ISA 한 계좌 묶음 · 총 1억 · 세금은 옛 부부 식 isa_tax): isa 를 안 주면 ISA_DEFAULT · isa_cash='krw' 면 ISA 두 버킷 방어 현금 원화(kr 필요)."""
    cab = None
    if isa_cash == 'krw':
        assert kr is not None, 'ISA 원화 현금에는 kr(한국 3개월 금리 경로)이 필요'
        kc = krw_cash(kr, FX)
        cab = [kc, kc, None, None]
    isa = isa or ISA_DEFAULT
    if isinstance(isa[0], dict) and 'first' in isa[0]:
        yd = {k: v for k, v in isa[0].items() if k != 'first'}
        yd[YR[t0]] = isa[0]['first']
        isa = (yd, isa[1])
    return eng_x(Pb, CA, hsb, FX, YR, MAY, sched, t0, t1, isa=isa, CAB=cab, **kw)


# ================================================================ 64단계부터 기본값: 부부 ISA 두 계좌(2026-11-30 사용자 지시)
#   내 ISA  : 일반형 · 2026-12 가입 · 2026 한도 이월 → 2027 4,000만 · 2028~ 2,000만 · 총 1억 · 비과세 공제 200만
#   아내 ISA: (65단계부터) 일반형 · 2026-12 가입 · 2026 한도 이월 → 2027 4,000만 · 2028~ 2,000만 · 총 1억 · 비과세 공제 200만
#            (64단계 값 = 서민형 · 2027-01 가입 · 2027~ 연 2,000만 · 공제 400만 → ACC_WIFE64 · ACC_DEFAULT64 로 남김)
#   두 계좌 같은 상품(ISA 1배 · 2배 버킷) · 방어 현금 원화. 적립은 내 ISA → 아내 ISA → 일반계좌 순. 세금은 계좌마다 (이익 − 공제) × 9.9%(이익 0 미만이면 0).
#   계좌별 몫은 ISA 통(버킷 0 · 1 + 현금)을 '좌수'로 나눠 셈: 넣는 날 좌당 값으로 좌수를 받음. 두 계좌가 같은 상품 · 같은 신호 · 같은 비율(w = 0 또는 1)이라 정확함.
ACC_ME = {'name': '내 ISA', 'y': {'*': 2000e4, 'first': 4000e4}, 'cap': 1e8, 'free': 200e4}
ACC_WIFE64 = {'name': '아내 ISA(64 서민형)', 'y': {'*': 2000e4}, 'cap': 1e8, 'free': 400e4}
ACC_DEFAULT64 = [ACC_ME, ACC_WIFE64]
ACC_WIFE = {'name': '아내 ISA', 'y': {'*': 2000e4, 'first': 4000e4}, 'cap': 1e8, 'free': 200e4}   # 65단계(2026-12-01 사용자 지시)
ACC_DEFAULT = [ACC_ME, ACC_WIFE]
_f2 = _f
_P2 = [('log=None, CAB=None):', 'log=None, CAB=None, ACC=None):'),
       ('    hl = hsb[2 + lp]\n', '    hl = hsb[2 + lp]\n    if ACC:\n        UA = [0.0] * len(ACC)\n        PA = [0.0] * len(ACC)\n        CU = [0.0] * len(ACC)\n        US = [{} for _ in ACC]\n'),
       ("            room = max(0.0, min(a_, (ISAY.get(y, ISAY['*']) if isinstance(ISAY, dict) else ISAY) - used.get(y, 0.0), ISAC - cum_i))\n",
        "            if ACC:\n"
        "                pot = (V[0] + V[1] + C[0] + C[1] + R[0]) * fx\n"
        "                Ut = sum(UA)\n"
        "                if Ut > 0 and pot <= 0:\n"
        "                    UA = [0.0] * len(ACC)\n"
        "                    Ut = 0.0\n"
        "                nav = pot / Ut if Ut > 0 else 1.0\n"
        "                room = 0.0\n"
        "                for k_, ac in enumerate(ACC):\n"
        "                    r_ = max(0.0, min(a_ - room, ac['y'].get(y, ac['y']['*']) - US[k_].get(y, 0.0), ac['cap'] - CU[k_]))\n"
        "                    if r_ > 0:\n"
        "                        US[k_][y] = US[k_].get(y, 0.0) + r_\n"
        "                        CU[k_] += r_\n"
        "                        PA[k_] += r_\n"
        "                        UA[k_] += r_ / nav\n"
        "                        room += r_\n"
        "            else:\n"
        "                room = max(0.0, min(a_, (ISAY.get(y, ISAY['*']) if isinstance(ISAY, dict) else ISAY) - used.get(y, 0.0), ISAC - cum_i))\n"),
       ('            ti = isa_tax(va[0] - prin_i)\n',
        '            if ACC:\n'
        '                Ut = sum(UA)\n'
        '                av = [va[0] * u / Ut if Ut > 0 else 0.0 for u in UA]\n'
        '                ti = sum(max(0.0, v_ - p_ - ac[\'free\']) * ISA_RATE for v_, p_, ac in zip(av, PA, ACC))\n'
        '            else:\n'
        '                ti = isa_tax(va[0] - prin_i)\n'),
       ("            res = {'at': va[0] + va[1] - owed - ti,", "            res = {'acc': [(v_, p_, u_) for v_, p_, u_ in zip(av, PA, US)] if ACC else None, 'ti': ti, 'at': va[0] + va[1] - owed - ti,")]
for _a, _b in _P2:
    assert _f2.count(_a) == 1, _a
    _f2 = _f2.replace(_a, _b)
_ns2 = dict(vars(_S57))
exec(compile(_f2, 'eng_defaults_acc', 'exec'), _ns2)
eng_xa = _ns2['eng']                                  # 계좌 목록(ACC)을 받는 엔진


def acc_resolve(acc, YR, t0):
    out = []
    for ac in acc:
        yd = {k: v for k, v in ac['y'].items() if k != 'first'}
        if 'first' in ac['y']:
            yd[YR[t0]] = ac['y']['first']
        out.append(dict(ac, y=yd))
    return out


def eng_d(Pb, CA, hsb, FX, YR, MAY, sched, t0, t1, kr=None, acc=None, isa_cash='krw', **kw):
    """64단계부터 기본값 엔진: 부부 ISA 두 계좌(ACC_DEFAULT) · ISA 방어 현금 원화(kr 필요). acc=[ACC_ME] 면 내 ISA 하나만.
    결과 'acc' = 계좌마다 (끝 평가액, 넣은 돈, 해마다 입금 dict)."""
    w_ = kw.get('w', 0.0)
    assert w_ in (0.0, 1.0), '계좌 좌수 셈은 ISA 안 1배 · 2배 비율이 한 가지(w = 0 또는 1)일 때만 정확'
    cab = None
    if isa_cash == 'krw':
        assert kr is not None, 'ISA 원화 현금에는 kr(한국 3개월 금리 경로)이 필요'
        kc = krw_cash(kr, FX)
        cab = [kc, kc, None, None]
    return eng_xa(Pb, CA, hsb, FX, YR, MAY, sched, t0, t1, CAB=cab, ACC=acc_resolve(acc or ACC_DEFAULT, YR, t0), **kw)
