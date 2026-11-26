#!/usr/bin/env python3
"""Liest eine Excel-Liste mit Farbkombinationen (Spalten: Nr, Name, Charakter, HEX 1..5) und schreibt looks.json
fuer die "Marken-Looks" im Studio. Nur Standardbibliothek.
usage: python make_looks.py Visme_50_Farbkombinationen_mit_HEX.xlsx"""
import zipfile, re, sys, os, json
import xml.etree.ElementTree as ET

NS = {'m': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
Q = '{%s}' % NS['m']


def rows(path):
    z = zipfile.ZipFile(path)
    ss = []
    if 'xl/sharedStrings.xml' in z.namelist():
        for si in ET.fromstring(z.read('xl/sharedStrings.xml')).findall('m:si', NS):
            ss.append(''.join(t.text or '' for t in si.iter(Q + 't')))
    sheet = sorted(n for n in z.namelist() if re.match(r'xl/worksheets/sheet\d+\.xml', n))[0]
    for row in ET.fromstring(z.read(sheet)).iter(Q + 'row'):
        out = {}
        for c in row.findall('m:c', NS):
            col = re.match(r'[A-Z]+', c.get('r')).group(0)
            v = c.find('m:v', NS)
            if v is None:
                is_ = c.find('m:is', NS)
                out[col] = ''.join(x.text or '' for x in is_.iter(Q + 't')) if is_ is not None else ''
            else:
                out[col] = ss[int(v.text)] if c.get('t') == 's' else v.text
        yield out


def main(src):
    looks = []
    for i, r in enumerate(rows(src)):
        if i == 0:
            continue
        cols = [r.get(k, '').strip().upper() for k in 'DEFGH']
        cols = [c if c.startswith('#') else '#' + c for c in cols if re.fullmatch(r'#?[0-9A-F]{6}', c.lstrip('#'))]
        if len(cols) >= 2 and r.get('B'):
            looks.append(dict(id='look%02d' % int(float(r.get('A', i))), name=r['B'].strip(), note=r.get('C', '').strip(), colors=cols))
    dst = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'looks.json')
    json.dump(looks, open(dst, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(len(looks), 'Looks ->', dst)


if __name__ == '__main__':
    main(sys.argv[1])
