# MatCode 감사 결과(오탐 제외 실제 불일치 후보)를 검토용 Excel로 내보내는 스크립트
import json, sys
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
d = json.load(open(sys.argv[1], encoding='utf-8'))
SUGGEST = {
 ('bom','PIS-S04L-D060-S10S-BE'): ('PIW-S04L-D060-S10S-BE', 'Description is WELDED pipe but coded SMLS (PIS). Master also needs PIW code.'),
 ('receiving','PIS-SS04-D040-S10S-BE'): ('PIW-SS04-D040-S10S-BE (or keep)', 'Received WELDED against SMLS BOM — confirm substitution approval.'),
 ('receiving','EL9L-SS04-D060-S10S-BW'): ('keep / EL9L-S04L-D060-S10S-BW', '304L supplied against 304 BOM (304L is acceptable substitute) — confirm.'),
 ('receiving','EL9L-SS04-D030-S10S-BW'): ('keep / EL9L-S04L-D030-S10S-BW', '304L supplied against 304 BOM — confirm.'),
 ('receiving','RDE-CS05-D160D140-S40-BW'): ('RDE-CS05-D160D140-STD-BW', '≥12": STD wall ≠ S40 wall. Receiving-only code (no BOM).'),
 ('receiving','TER-CS05-D280D180-S40-BW'): ('TER-CS05-D280D180-STD-BW', '≥12": STD ≠ S40. Receiving-only code.'),
 ('receiving','TER-CS05-D120D060-S40-BW'): ('TER-CS05-D120D060-STD-BW', '≥12": STD ≠ S40. Receiving-only code.'),
 ('receiving','TER-CS05-D140D120-S40-BW'): ('TER-CS05-D140D120-STD-BW', '≥12": STD ≠ S40. Receiving-only code.'),
 ('receiving','RDE-CS05-D140D060-S40-BW'): ('RDE-CS05-D140D060-STD-BW', '≥12": STD ≠ S40. Receiving-only code.'),
 ('receiving','RDC-CS05-D050D040-S40-BW'): ('RDC-CS05-D060D030-S40-BW', 'Description DN150xDN80 but coded 5"x4".'),
 ('receiving','WOL-CS05-D180D030-STD-BW'): ('WOL-CS05-D160D030-STD-BW', 'Description DN400 run but coded 18".'),
 ('bom','SWC-SS16-D010-S80-SW'): ('SWC-SS16-D010D005-S80-SW', 'Reducing swage coded with one size only; description also lacks material.'),
 ('bom','Insulation Kit'): ('(new code e.g. INK-...-D030)', 'Not in MatCode format; not in matcode_master.'),
 ('receiving','Insulation Kit'): ('(same as BOM)', 'Not in MatCode format.'),
}
wb = Workbook(); ws = wb.active; ws.title = 'Mismatch'
hdr = ['Table','Current MatCode','Check','Detail','Description','Rows','Qty','Suggested MatCode','Note']
ws.append(hdr)
for c in ws[1]: c.font = Font(bold=True, color='FFFFFF'); c.fill = PatternFill('solid', fgColor='1F4E78')
for i in d['issues']:
    sug, note = SUGGEST.get((i['table'], i['mat_code']), ('', ''))
    ws.append([i['table'], i['mat_code'], i['check'], i['detail'], i['description'], i['rows'], round(i['qty'], 2), sug, note])
for col, w in zip('ABCDEFGHI', [10,30,9,24,60,6,8,32,60]): ws.column_dimensions[col].width = w
ws2 = wb.create_sheet('Accepted conventions')
for row in [['Convention (not flagged)'],
            ['CPH half coupling: code uses branch size only (DN200 x DN25 → D010)'],
            ['ELBOW 30D coded as EL4L (no 30° code)'],
            ['Stainless S40 = S40S; ≤10" STD = S40 (same wall)'],
            ['Transition Piece: either schedule accepted (BOM/Receiving list them in different order)'],
            ['A53-B → PIW-A53B, A672-B60 → PIW-CSB6'],
            ['matcode_master: all 480 codes used in bom/receiving exist in master']]:
    ws2.append(row)
ws2.column_dimensions['A'].width = 90
out = 'scratch/MATCODE_AUDIT_20261205.xlsx'; wb.save(out); print(out, len(d['issues']))
