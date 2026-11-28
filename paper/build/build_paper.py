# Builds the conference paper by replacing the body of the IEEE A4 template.
import re, sys, os, shutil, zipfile

TPL_DIR, OUT = sys.argv[1], sys.argv[2]
doc_path = os.path.join(TPL_DIR, 'word', 'document.xml')
src = open(doc_path, encoding='utf8').read()
head = src[:src.index('<w:body>') + len('<w:body>')]
sect1 = re.findall(r'<w:sectPr.*?</w:sectPr>', src, flags=re.S)
S_TITLE, S_AUTH, S_BODY = sect1[0], sect1[1], sect1[3]

def esc(t):
    return t.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')

TAG = re.compile(r'(<i>|</i>|<b>|</b>|<sup>|</sup>|<sub>|</sub>)')

def runs(text, base=''):
    out, st = [], {'i': 0, 'b': 0, 'sup': 0, 'sub': 0}
    for tok in TAG.split(text):
        if not tok:
            continue
        m = re.fullmatch(r'<(/?)(i|b|sup|sub)>', tok)
        if m:
            st[m.group(2)] += -1 if m.group(1) else 1
            continue
        rp = base
        if st['b']: rp += '<w:b/><w:bCs/>'
        if st['i']: rp += '<w:i/><w:iCs/>'
        if st['sup']: rp += '<w:vertAlign w:val="superscript"/>'
        if st['sub']: rp += '<w:vertAlign w:val="subscript"/>'
        rpr = f'<w:rPr>{rp}</w:rPr>' if rp else ''
        out.append(f'<w:r>{rpr}<w:t xml:space="preserve">{esc(tok)}</w:t></w:r>')
    return ''.join(out)

def P(style, text, ppr_extra='', base=''):
    return f'<w:p><w:pPr><w:pStyle w:val="{style}"/>{ppr_extra}</w:pPr>{runs(text, base)}</w:p>'

body = []
B = lambda t: body.append(P('BodyText', t))
H1 = lambda t: body.append(P('Heading1', t))
H2 = lambda t: body.append(P('Heading2', t))
BUL = lambda t: body.append(P('bulletlist', t))
TNR = '<w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman" w:cs="Times New Roman"/>'
def EQ(t, n):
    body.append(f'<w:p><w:pPr><w:pStyle w:val="equation"/></w:pPr>'
                f'<w:r><w:rPr>{TNR}</w:rPr><w:tab/></w:r>{runs(t, TNR)}'
                f'<w:r><w:rPr>{TNR}</w:rPr><w:tab/><w:t>({n})</w:t></w:r></w:p>')

# ---------- tables ----------
BORD = ('<w:tblBorders><w:top w:val="single" w:sz="4" w:space="0" w:color="auto"/>'
        '<w:start w:val="single" w:sz="4" w:space="0" w:color="auto"/>'
        '<w:bottom w:val="single" w:sz="4" w:space="0" w:color="auto"/>'
        '<w:end w:val="single" w:sz="4" w:space="0" w:color="auto"/>'
        '<w:insideH w:val="single" w:sz="4" w:space="0" w:color="auto"/>'
        '<w:insideV w:val="single" w:sz="4" w:space="0" w:color="auto"/></w:tblBorders>')
CELLMAR = ('<w:tblCellMar><w:top w:w="1pt" w:type="dxa"/><w:start w:w="2.5pt" w:type="dxa"/>'
           '<w:bottom w:w="1pt" w:type="dxa"/><w:end w:w="2.5pt" w:type="dxa"/></w:tblCellMar>')

def TABLE(caption, widths_pt, header, rows, note=None):
    body.append(P('tablehead', caption))
    grid = ''.join(f'<w:gridCol w:w="{int(w*20)}"/>' for w in widths_pt)
    def row(cells, head=False):
        tr = '<w:tr><w:trPr><w:cantSplit/>' + ('<w:tblHeader/>' if head else '') + '<w:jc w:val="center"/></w:trPr>'
        for w, c in zip(widths_pt, cells):
            sty = 'tablecolhead' if head else 'tablecopy'
            jc = '<w:jc w:val="center"/>' if head else '<w:jc w:val="start"/>'
            tr += (f'<w:tc><w:tcPr><w:tcW w:w="{w}pt" w:type="dxa"/><w:vAlign w:val="center"/></w:tcPr>'
                   f'<w:p><w:pPr><w:pStyle w:val="{sty}"/>{jc}</w:pPr>{runs(c)}</w:p></w:tc>')
        return tr + '</w:tr>'
    t = (f'<w:tbl><w:tblPr><w:tblW w:w="{sum(widths_pt)}pt" w:type="dxa"/><w:jc w:val="center"/>{BORD}'
         f'<w:tblLayout w:type="fixed"/>{CELLMAR}<w:tblLook w:firstRow="1" w:lastRow="0" w:firstColumn="0" '
         f'w:lastColumn="0" w:noHBand="0" w:noVBand="0"/></w:tblPr><w:tblGrid>{grid}</w:tblGrid>')
    t += row(header, True) + ''.join(row(r) for r in rows) + '</w:tbl>'
    body.append(t)
    if note:
        body.append(P('tablefootnote', note))
    else:
        body.append('<w:p><w:pPr><w:spacing w:after="0pt" w:line="6pt" w:lineRule="exact"/></w:pPr></w:p>')

def FLOW(boxes, caption, width=210):
    nob = ('<w:tcBorders><w:top w:val="nil"/><w:start w:val="nil"/><w:bottom w:val="nil"/>'
           '<w:end w:val="nil"/></w:tcBorders>')
    box = ('<w:tcBorders><w:top w:val="single" w:sz="6" w:space="0" w:color="auto"/>'
           '<w:start w:val="single" w:sz="6" w:space="0" w:color="auto"/>'
           '<w:bottom w:val="single" w:sz="6" w:space="0" w:color="auto"/>'
           '<w:end w:val="single" w:sz="6" w:space="0" w:color="auto"/></w:tcBorders>')
    t = (f'<w:tbl><w:tblPr><w:tblW w:w="{width}pt" w:type="dxa"/><w:jc w:val="center"/>'
         f'<w:tblLayout w:type="fixed"/>{CELLMAR}</w:tblPr><w:tblGrid><w:gridCol w:w="{width*20}"/></w:tblGrid>')
    for k, (title, sub) in enumerate(boxes):
        if k:
            t += (f'<w:tr><w:trPr><w:cantSplit/><w:jc w:val="center"/></w:trPr><w:tc><w:tcPr><w:tcW w:w="{width}pt" w:type="dxa"/>{nob}</w:tcPr>'
                  f'<w:p><w:pPr><w:pStyle w:val="tablecopy"/><w:keepNext/><w:jc w:val="center"/></w:pPr>{runs("↓")}</w:p></w:tc></w:tr>')
        t += (f'<w:tr><w:trPr><w:cantSplit/><w:jc w:val="center"/></w:trPr><w:tc><w:tcPr><w:tcW w:w="{width}pt" w:type="dxa"/>{box}'
              f'<w:shd w:val="clear" w:color="auto" w:fill="F2F2F2"/></w:tcPr>'
              f'<w:p><w:pPr><w:pStyle w:val="tablecopy"/><w:keepNext/><w:jc w:val="center"/></w:pPr>{runs("<b>"+title+"</b>")}</w:p>'
              f'<w:p><w:pPr><w:pStyle w:val="tablecopy"/><w:keepNext/><w:jc w:val="center"/></w:pPr>{runs(sub)}</w:p></w:tc></w:tr>')
    t += '</w:tbl>'
    body.append(t)
    body.append(P('figurecaption', caption))

IMG = r'D:\RBP\asset\methods images'
MEDIA = []  # (rid, src path, media name)

def FIG(path, caption, width_pt=243):
    import struct
    with open(path, 'rb') as f:
        hdr = f.read(24)
    wpx, hpx = struct.unpack('>II', hdr[16:24])
    k = len(MEDIA) + 1
    rid, name = f'rIdFig{k}', f'method_fig{k}.png'
    MEDIA.append((rid, path, name))
    cx = int(width_pt * 12700)
    cy = int(cx * hpx / wpx)
    A = 'http://purl.oclc.org/ooxml/drawingml/main'
    PIC = 'http://purl.oclc.org/ooxml/drawingml/picture'
    drawing = (f'<w:drawing><wp:inline distT="0" distB="0" distL="0" distR="0"><wp:extent cx="{cx}" cy="{cy}"/>'
               f'<wp:docPr id="{100+k}" name="Figure {k}"/><wp:cNvGraphicFramePr><a:graphicFrameLocks xmlns:a="{A}" '
               f'noChangeAspect="1"/></wp:cNvGraphicFramePr><a:graphic xmlns:a="{A}"><a:graphicData uri="{PIC}">'
               f'<pic:pic xmlns:pic="{PIC}"><pic:nvPicPr><pic:cNvPr id="{100+k}" name="{name}"/><pic:cNvPicPr/>'
               f'</pic:nvPicPr><pic:blipFill><a:blip r:embed="{rid}"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>'
               f'<pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm><a:prstGeom prst="rect">'
               f'<a:avLst/></a:prstGeom></pic:spPr></pic:pic></a:graphicData></a:graphic></wp:inline></w:drawing>')
    body.append(f'<w:p><w:pPr><w:keepNext/><w:spacing w:before="6pt" w:after="0pt"/><w:jc w:val="center"/></w:pPr>'
                f'<w:r>{drawing}</w:r></w:p>')
    body.append(P('figurecaption', caption))

exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'paper_content.py'), encoding='utf8').read())

# ---------- assemble ----------
TITLE_SP = '<w:spacing w:before="5pt" w:beforeAutospacing="1" w:after="5pt" w:afterAutospacing="1"/>'
parts = [head]
parts.append(P('papertitle', TITLE, TITLE_SP + '<w:rPr><w:kern w:val="48"/></w:rPr>', '<w:kern w:val="48"/>'))
SZ = '<w:sz w:val="18"/><w:szCs w:val="18"/>'
CW = 504 // len(AUTHORS)
tbl = (f'<w:tbl><w:tblPr><w:tblW w:w="{CW*len(AUTHORS)}pt" w:type="dxa"/><w:jc w:val="center"/>'
       '<w:tblBorders><w:top w:val="nil"/><w:start w:val="nil"/><w:bottom w:val="nil"/><w:end w:val="nil"/>'
       '<w:insideH w:val="nil"/><w:insideV w:val="nil"/></w:tblBorders><w:tblLayout w:type="fixed"/></w:tblPr><w:tblGrid>'
       + ''.join(f'<w:gridCol w:w="{CW*20}"/>' for _ in AUTHORS) + '</w:tblGrid><w:tr>')
for name, lines in AUTHORS:
    txt = runs(name, SZ)
    for ln in lines:
        txt += f'<w:r><w:rPr>{SZ}</w:rPr><w:br/></w:r>' + runs(ln, SZ)
    tbl += (f'<w:tc><w:tcPr><w:tcW w:w="{CW}pt" w:type="dxa"/></w:tcPr><w:p><w:pPr><w:pStyle w:val="Author"/>'
            f'<w:spacing w:before="5pt" w:after="5pt"/></w:pPr>{txt}</w:p></w:tc>')
parts.append(tbl + '</w:tr></w:tbl>')
parts.append('<w:p><w:pPr><w:pStyle w:val="Author"/><w:spacing w:before="0pt" w:after="6pt" '
             'w:line="6pt" w:lineRule="auto"/>' + S_TITLE + '</w:pPr></w:p>')
parts.append(f'<w:p><w:pPr><w:pStyle w:val="Abstract"/></w:pPr>{runs("<i>Abstract</i>—" + ABSTRACT)}</w:p>')
parts.append(f'<w:p><w:pPr><w:pStyle w:val="Keywords"/></w:pPr>{runs("Keywords—" + KEYWORDS)}</w:p>')
parts += body
parts.append(S_BODY + '</w:body></w:document>')
open(doc_path, 'w', encoding='utf8').write(''.join(parts))

# images: media files, relationships, content type
if MEDIA:
    os.makedirs(os.path.join(TPL_DIR, 'word', 'media'), exist_ok=True)
    rp = os.path.join(TPL_DIR, 'word', '_rels', 'document.xml.rels')
    rels = open(rp, encoding='utf8').read()
    for rid, src_img, name in MEDIA:
        shutil.copyfile(src_img, os.path.join(TPL_DIR, 'word', 'media', name))
        rels = rels.replace('</Relationships>',
            f'<Relationship Id="{rid}" Type="http://purl.oclc.org/ooxml/officeDocument/relationships/image" '
            f'Target="media/{name}"/></Relationships>')
    open(rp, 'w', encoding='utf8').write(rels)
    ctp = os.path.join(TPL_DIR, '[Content_Types].xml')
    ct = open(ctp, encoding='utf8').read()
    if 'Extension="png"' not in ct:
        ct = ct.replace('<Default ', '<Default Extension="png" ContentType="image/png"/><Default ', 1)
    open(ctp, 'w', encoding='utf8').write(ct)

# docProps title
cp = os.path.join(TPL_DIR, 'docProps', 'core.xml')
c = open(cp, encoding='utf8').read()
c = re.sub(r'<dc:title>.*?</dc:title>|<dc:title/>', '<dc:title>' + esc(TITLE) + '</dc:title>', c)
open(cp, 'w', encoding='utf8').write(c)

if os.path.exists(OUT):
    os.remove(OUT)
with zipfile.ZipFile(OUT, 'w', zipfile.ZIP_DEFLATED) as z:
    for root, _, files in os.walk(TPL_DIR):
        for f in files:
            full = os.path.join(root, f)
            arc = os.path.relpath(full, TPL_DIR).replace(os.sep, '/')
            z.write(full, arc)
print('written', OUT)
