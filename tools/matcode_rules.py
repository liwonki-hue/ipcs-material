# MatCode와 자재 설명(Description)의 세그먼트별 일치 여부를 판정하는 공용 규칙 (감사 스크립트·PL 등록 검증 도구 공용)
import re

DN_INCH = {15: .5, 20: .75, 25: 1, 32: 1.25, 40: 1.5, 50: 2, 65: 2.5, 80: 3, 90: 3.5, 100: 4, 125: 5, 150: 6, 200: 8, 250: 10,
           300: 12, 350: 14, 400: 16, 450: 18, 500: 20, 550: 22, 600: 24, 650: 26, 700: 28, 750: 30, 800: 32, 850: 34,
           900: 36, 1000: 40, 1050: 42, 1200: 48}


def dcode(dn):
    return f"D{int(round(DN_INCH[dn] * 10)):03d}" if dn in DN_INCH else None


def matl_family(d):
    """규격 표기 → MATL 세그먼트(재질 계열)."""
    d = re.sub(r'\bSA[- ]?(\d)', r'A\1', d.upper())
    if re.search(r'316L', d): return 'S16L'
    if re.search(r'316H', d): return 'S16H'     # H-grade는 일반 grade와 별도 코드(2026-12-06)
    if re.search(r'304L', d): return 'S04L'
    if re.search(r'304H', d): return 'S04H'
    if re.search(r'316', d): return 'SS16'
    if re.search(r'304', d): return 'SS04'
    if re.search(r'\b(P|WP|F)91\b|WP91|F91|P91', d): return 'AS91'
    if re.search(r'\b(P|WP|F)22\b|WP22|F22|P22', d): return 'AS22'
    if re.search(r'\b(P|WP|F)11\b|WP11|F11|P11', d): return 'AS11'
    if re.search(r'WPC\b', d): return 'CSWC'
    if re.search(r'A53-?B', d): return 'A53B'          # A53-B 용접관 전용 세그먼트(프로젝트 관례)
    if re.search(r'A672-?B60', d): return 'CSB6'       # A672-B60 대구경 용접관 전용 세그먼트
    if re.search(r'A106|API ?5L', d): return 'CS06'
    if re.search(r'A105|WPBW?\b|A234-WPB', d): return 'CS05'
    return None


def item_prefix(d):
    """설명의 품목명 → ITEM 세그먼트."""
    d = d.upper()
    rules = [('GASKET', 'GSKT'), ('STUD BOLT', 'STB'), ('BLIND', 'FLB'), ('FLANGE', 'FLN'),
             ('SWAGE.*ECC', 'SWE'), ('SWAGE', 'SWC'), ('NIPPLE', 'PIN'), ('REDUCER.*ECC|RED.*ECC', 'RDE'), ('REDUCER|RED-CON|RED CON', 'RDC'),
             ('TEE-RED|TEE RED|REDUCING TEE|RED.* TEE', 'TER'), ('TEE', 'TEE'), ('LATERAL', 'LAT'),
             ('ELBOW 30D', 'EL4L'), ('ELBOW[^,]*(?<![0-9])45 ?D', 'EL4L'), ('ELBOW SR|SR 90|SHORT', 'EL9S'), ('ELBOW', 'EL9L'), ('CAP', 'CAP'),
             ('LATROLET', 'LAT'), ('COUPLING-HALF|HALF COUPLING|COUPLING HALF', 'CPH'), ('COUPLING', 'CPF'), ('WELDOLET', 'WOL'), ('SOCKOLET', 'SOL'),
             ('TRANSITION', 'TR'),
             ('PIPE WELDED|PIPE EFW|PIPE ERW|WELDED PIPE|EFW|ERW|A53-?B|A672', 'PIW'), ('PIPE', 'PIS')]
    for pat, pre in rules:
        if re.search(pat, d): return pre
    return None


def sched_tokens(d):
    """설명의 Schedule/Class 표기 → RATING 세그먼트 후보 목록(등장 순서)."""
    out = []
    for m in re.finditer(r'\bCL\s?(\d{3,4})\b|#\s?(\d{3,4})\b|\bS-?(\d{2,3}S?)\b|\bSCH\s?(\d{2,3}S?)\b|\b(STD|XXS|XS)\b', d.upper()):
        if m.group(1) or m.group(2):
            v = int(m.group(1) or m.group(2)); out.append({3000: 'C3K', 6000: 'C6K', 9000: 'C9K'}.get(v, f'C{v}'))
        else:
            out.append('S' + (m.group(3) or m.group(4)) if (m.group(3) or m.group(4)) else m.group(5))
    return out


def size_code(item, desc):
    """설명의 DN 표기 → SIZE 세그먼트(예: D060, D120D060)."""
    dns = [int(x) for x in re.findall(r'DN\s?(\d+)', desc.upper())]
    if item == 'CPH' and len(dns) == 2: dns = dns[1:]   # Half Coupling: 분기 사이즈만 코드화(관례)
    if len(dns) == 2 and dns[0] == dns[1]: dns = dns[:1]  # 설명 중복 표기
    if not dns: return None
    return ''.join(dcode(d) or '?' for d in dns[:2])


def rating_matches(item, matl, size, rating, desc):
    """설명의 Schedule/Class가 코드의 RATING 세그먼트와 같은지(프로젝트 동등 관례 반영). 판단 불가면 None."""
    st = sched_tokens(desc)
    if not st: return None
    if item in ('FLN', 'FLB'):
        cls = [t for t in st if t.startswith('C')]
        return None if not cls else cls[0] == rating
    if item == 'TR' and rating in st: return True       # TR은 BOM/Receiving 표기 순서가 달라 어느 쪽이든 인정
    t = st[0]
    ss = matl in ('SS04', 'SS16', 'S04L', 'S16L', 'S04H', 'S16H')
    norm = lambda x: x[:-1] if ss and x.startswith('S') and x.endswith('S') else x   # 스테인리스 S40=S40S
    m = re.match(r'D(\d{3})', size); big = int(m.group(1)) / 10 if m else 0
    return norm(t) == norm(rating) or ({t, rating} == {'STD', 'S40'} and big <= 10)  # ≤10" STD=S40 동일두께


def check(mc, desc):
    """MatCode와 설명의 불일치 목록 [(check, detail)] — 빈 목록이면 일치."""
    out = []
    mc = (mc or '').strip(); desc = desc or ''
    p = mc.split('-'); pre = p[0]
    if pre in ('GSKT', 'STB'):
        # 특수 포맷: GSKT-{SW304|SW316}-{inch}"-CLxxx / STB-{spec}-{grade}-{finish}-{dia}x{len}
        if pre == 'GSKT':
            fam = '316' if '316' in desc else ('304' if '304' in desc else None)
            if fam and len(p) > 1 and fam not in p[1]: out.append(('MATL', f'desc {fam} vs code {p[1]}'))
            cl = re.search(r'CL\s?(\d+)', desc.upper())
            if cl and not mc.upper().endswith(f'CL{cl.group(1)}'): out.append(('RATING', f'desc CL{cl.group(1)}'))
            dn = re.search(r'DN\s?(\d+)', desc.upper())
            if dn and int(dn.group(1)) in DN_INCH:
                inch = DN_INCH[int(dn.group(1))]
                txt = {0.5: '1/2', 0.75: '3/4', 1.25: '1-1/4', 1.5: '1-1/2', 2.5: '2-1/2', 3.5: '3-1/2'}.get(inch, str(int(inch)) if inch == int(inch) else str(inch))
                if f'-{txt}"' not in mc: out.append(('SIZE', f'desc DN{dn.group(1)}={txt}"'))
        else:
            g = re.search(r'A193-?(B\d+M?)', desc.upper())
            if g and f'-{g.group(1)}-' not in mc.upper(): out.append(('MATL', f'desc A193-{g.group(1)}'))
            L = re.search(r'(\d+)\s*(MM|L)\b', desc.upper())
            if L and not re.search(rf'x{L.group(1)}$', mc, re.I): out.append(('SIZE', f'desc length {L.group(1)}'))
        return out
    if len(p) < 5 or not re.match(r'^[A-Z0-9]+$', pre):
        return [('FORMAT', 'not ITEM-MATL-SIZE-RATING-ET')]
    item, matl, size, rating, et = p[0], p[1], p[2], p[3], p[4]
    ip = item_prefix(desc)
    if ip and ip != item and not (item == 'PIW' and ip == 'PIS' and 'WELD' in desc.upper()):
        out.append(('ITEM', f'desc→{ip}'))
    mf = matl_family(desc)
    if mf and mf != matl and not (matl == 'CS05' and mf == 'CS06' and item == 'TR'):   # L/H-grade는 일반 grade와 별도 코드 — 대용 인정 없음(2026-12-06)
        out.append(('MATL', f'desc→{mf}'))
    exp = size_code(item, desc)
    if exp and exp != size and not (len(exp) == 4 and size.startswith(exp)):
        out.append(('SIZE', f'desc→{exp}'))
    if rating_matches(item, matl, size, rating, desc) is False:
        st = sched_tokens(desc)
        out.append(('RATING', f'desc→{st[0]}'))
    # 끝단 규칙: 플랜지 RF/FF, 그 외 큰쪽 사이즈 ≤2" = SW/TH/PE, ≥2.5" = BW/BE
    if item not in ('FLN', 'FLB', 'TR', 'LAT'):
        m = re.match(r'D(\d{3})', size)
        if m:
            big = int(m.group(1)) / 10
            if big <= 2 and et in ('BW', 'BE'): out.append(('ET', f'{big}" small bore but {et}'))
            if big >= 2.5 and et in ('SW', 'TH', 'PE'): out.append(('ET', f'{big}" large bore but {et}'))
    return out


def normalize_desc(desc):
    """Vendor 설명 표기 차이(구분자·공백·대소문자)를 없앤 대응표 키."""
    return re.sub(r'[^A-Z0-9]+', ' ', (desc or '').upper()).strip()
