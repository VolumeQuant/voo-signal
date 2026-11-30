# -*- coding: utf-8 -*-
"""61단계 2절 공용 — 판정 줄 분류 · STAGE61 md 2절 표에 줄 더하기 · 맨 위 1) 줄 다시 쓰기."""
import re
from pathlib import Path

MD = Path(__file__).resolve().parent / 'STAGE61_leave_one_out.md'
ORDER = ['45', '56b', '50', '52', '42', '43', '44', '25', '26', '27', '6', '11', '14', '16']   # 사용자 지시 순서(나: 판정 이유에 특정 사건이 적힌 단계만)
ENAME = {'E1': '닷컴', 'E2': '금융위기', 'E3': '코로나', 'E4': '금리인상'}


def classify(orig, got):
    """got = {E: 판정 글}. 넷 다 원래와 같으면 견고 · 하나만 다르면 그 사건 의존 · 둘 이상 다르면 불안정."""
    diff = [e for e in ('E1', 'E2', 'E3', 'E4') if got[e] != orig]
    if not diff:
        return '견고'
    if len(diff) == 1:
        return f"{ENAME[diff[0]]}({diff[0]}) 의존"
    return '불안정'


def add_rows(rows, notes=(), stage=None):
    """rows = [(단계, 무엇, 원래, {E: 글}, 분류)] 또는 보류 줄 [(단계, 무엇, 원래, None, '보류: 이유')]."""
    s = MD.read_text(encoding='utf-8')
    head = '| 단계 | 무엇 | 원래 판정 | E1 빼면 | E2 빼면 | E3 빼면 | E4 빼면 | 분류 |'
    i = s.index(head)
    j = s.index('\n\n', i)
    tbl = s[i:j]
    for st, what, orig, got, cls in rows:
        if got is None:
            line = f"| {st} | {what} | {orig} | — | — | — | — | **{cls}** |"
        else:
            line = f"| {st} | {what} | {orig} | " + ' | '.join(got[e] for e in ('E1', 'E2', 'E3', 'E4')) + f" | **{cls}** |"
        tbl += '\n' + line
    s = s[:i] + tbl + s[j:]
    if notes:
        k = s.index('- 남은 단계', i)
        s = s[:k] + ''.join(f"- {n}\n" for n in notes) + s[k:]
    s = refresh(s, stage)
    MD.write_text(s, encoding='utf-8')


def refresh(s, stage):
    head = '| 단계 | 무엇 | 원래 판정 | E1 빼면 | E2 빼면 | E3 빼면 | E4 빼면 | 분류 |'
    i = s.index(head)
    j = s.index('\n\n', i)
    rows = [r for r in s[i:j].split('\n')[2:] if r.startswith('|')]
    cls = [r.rstrip(' |').split('|')[-1].strip().strip('*') for r in rows]
    st = []
    for r in rows:
        x = r.split('|')[1].strip()
        if x not in st:
            st.append(x)
    n_g = sum(1 for c in cls if c == '견고')
    n_d = sum(1 for c in cls if c.endswith('의존'))
    n_u = sum(1 for c in cls if c == '불안정')
    n_h = sum(1 for c in cls if c.startswith('보류'))
    done = set(st)
    rest = [x for x in ORDER if x not in done]
    dep = [f"{r.split('|')[1].strip()} {c}" for r, c in zip(rows, cls) if c.endswith('의존')]
    line1 = (f"**1) 2절 지금까지 {len(rows)}줄(단계 {' · '.join(st)}) — 견고 {n_g} · 한 사건 의존 {n_d}" + (f"({', '.join(dep)})" if dep else '')
             + f" · 불안정 {n_u}" + (f" · 보류 {n_h}" if n_h else '') + '. '
             + ('남은 단계: ' + ' → '.join(rest) + '.**' if rest else '지시 범위(판정 이유에 특정 사건이 적힌 단계) 끝.**'))
    s = re.sub(r'^\*\*1\) .*?\*\*(  )?$', line1 + '  ', s, count=1, flags=re.M)
    k = s.index('- 남은 단계', i)
    k2 = s.index('\n', k)
    s = s[:k] + ('- 남은 단계(사용자 지시 순서 · 판정 이유에 특정 사건이 적힌 단계만): ' + (' → '.join(rest) if rest else '없음') + '.') + s[k2:]
    s = s.replace('**첫 묶음(57 · 59단계) 끝 — 4줄 모두 견고.**', '**단계마다 원래 정의 · 격자 · 기준 그대로 다시 잼.**')
    return s
