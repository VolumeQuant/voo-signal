# -*- coding: utf-8 -*-
"""62단계부터 쓰는 세후 엔진 기본값(2026-12-01 사용자 지시). 40~61단계 숫자는 다시 재지 않음 — 그 단계들은 ISA 총 2억 · ISA 방어 현금 달러 가정.
기본값:
  ① ISA 총 한도 1억(지난 단계는 2억)
  ② ISA 가입 2026-12 · 2026년 한도 2,000만을 2027년으로 이월 → 2027년 연 한도 4,000만, 2028년부터 2,000만
     예: 2027-01 일시금 2,000만 + 월 320만 × 12 + 2월 인센 → 연 4,000만 안이면 전부 ISA
  ③ ISA 몫(1배 · 2배 버킷) 방어 현금 = 원화 현금(이자 = 한국 3개월 금리 FRED IR3TIB01KRM156N, 58단계 3절 추가 2 의 B 방식) · 일반계좌 몫은 달러 그대로
엔진 = 57단계 eng 를 두 줄만 고친 사본(연 한도를 해마다 다르게 · 버킷별 현금 지수). 지난 단계 코드는 안 바꿈.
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


def eng_d(Pb, CA, hsb, FX, YR, MAY, sched, t0, t1, kr=None, isa=None, isa_cash='krw', **kw):
    """기본값 엔진: isa 를 안 주면 ISA_DEFAULT · isa_cash='krw' 면 ISA 두 버킷 방어 현금 원화(kr 필요)."""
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
