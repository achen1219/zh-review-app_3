"""Extract plain text from an old Word 97-2003 .doc (no Word needed): reads the piece table.
usage: py doc2txt.py input.doc output.txt"""
import struct, sys
import olefile


def doc_text(path):
    ole = olefile.OleFileIO(path)
    wd = ole.openstream('WordDocument').read()
    flags = struct.unpack_from('<H', wd, 0x0A)[0]
    table = ole.openstream('1Table' if flags & 0x0200 else '0Table').read()
    fc_clx, lcb_clx = struct.unpack_from('<II', wd, 0x01A2)
    clx = table[fc_clx:fc_clx + lcb_clx]
    i = 0
    while clx[i] == 0x01:                                   # skip Prc (property modifiers)
        i += 3 + struct.unpack_from('<H', clx, i + 1)[0]
    assert clx[i] == 0x02, "no piece table"
    lcb = struct.unpack_from('<I', clx, i + 1)[0]
    plc = clx[i + 5:i + 5 + lcb]
    n = (lcb - 4) // 12                                     # (n+1) CPs + n PCDs of 8 bytes
    cps = struct.unpack_from(f'<{n + 1}I', plc, 0)
    out = []
    for k in range(n):
        pcd = plc[4 * (n + 1) + 8 * k: 4 * (n + 1) + 8 * (k + 1)]
        fc = struct.unpack_from('<I', pcd, 2)[0]
        length = cps[k + 1] - cps[k]
        if fc & 0x40000000:                                 # 8-bit text
            start = (fc & 0x3FFFFFFF) // 2
            out.append(wd[start:start + length].decode('cp1252', 'replace'))
        else:                                               # UTF-16LE text
            out.append(wd[fc:fc + 2 * length].decode('utf-16-le', 'replace'))
    text = ''.join(out)
    # Word control chars: \r paragraph, \x07 cell/row end, \x0b line break, \x0c page, \x13-\x15 fields
    text = text.replace('\x07', '\t').replace('\x0b', '\n').replace('\x0c', '\n').replace('\r', '\n')
    return ''.join(c for c in text if c >= ' ' or c in '\n\t')


if __name__ == '__main__':
    t = doc_text(sys.argv[1])
    open(sys.argv[2], 'w', encoding='utf-8').write(t)
    print(len(t), "chars ->", sys.argv[2])
