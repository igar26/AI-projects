"""Build a Google-Docs-importable Word document using only Python's standard library."""
from pathlib import Path
from xml.sax.saxutils import escape
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'demo' / 'PROJECT_WRITEUP.md'
OUTPUT = ROOT / 'demo' / 'Little-Plans-Project-Writeup.docx'
NS = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'


def paragraph(text, style=None):
    props = f'<w:pPr><w:pStyle w:val="{style}"/></w:pPr>' if style else ''
    return f'<w:p>{props}<w:r><w:t xml:space="preserve">{escape(text)}</w:t></w:r></w:p>'


def build():
    blocks, table = [], []
    def flush_table():
        if not table:
            return
        rows = []
        for index, cells in enumerate(table):
            columns = []
            for cell in cells:
                shading = '<w:shd w:fill="E8F0E5"/>' if index == 0 else ''
                columns.append(f'<w:tc><w:tcPr><w:tcW w:w="4680" w:type="dxa"/>{shading}</w:tcPr>{paragraph(cell)}</w:tc>')
            rows.append('<w:tr>' + ''.join(columns) + '</w:tr>')
        blocks.append('<w:tbl><w:tblPr><w:tblW w:w="9360" w:type="dxa"/><w:tblBorders>' + ''.join(f'<w:{edge} w:val="single" w:sz="4" w:color="D5DFD2"/>' for edge in ('top','left','bottom','right','insideH','insideV')) + '</w:tblBorders></w:tblPr>' + ''.join(rows) + '</w:tbl>')
        table.clear()
    for line in SOURCE.read_text().splitlines():
        line = line.strip()
        if line.startswith('|'):
            cells = [part.strip() for part in line.strip('|').split('|')]
            if not all(set(cell) <= set('-: ') for cell in cells):
                table.append(cells)
            continue
        flush_table()
        if not line:
            continue
        if line.startswith('# '):
            blocks.append(paragraph(line[2:], 'Title'))
        elif line.startswith('## '):
            blocks.append(paragraph(line[3:], 'Heading1'))
        elif line.startswith('- '):
            blocks.append(paragraph('• ' + line[2:]))
        else:
            blocks.append(paragraph(line))
    flush_table()
    document = f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:document xmlns:w="{NS}"><w:body>' + ''.join(blocks) + '<w:sectPr><w:pgSz w:w="12240" w:h="15840"/><w:pgMar w:top="1080" w:right="1440" w:bottom="1080" w:left="1440"/></w:sectPr></w:body></w:document>'
    files = {
        '[Content_Types].xml': '''<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/><Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/><Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/></Types>''',
        '_rels/.rels': '''<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/><Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/></Relationships>''',
        'word/document.xml': document,
        'word/_rels/document.xml.rels': '''<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/></Relationships>''',
        'word/styles.xml': f'''<?xml version="1.0" encoding="UTF-8"?><w:styles xmlns:w="{NS}"><w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="Arial" w:hAnsi="Arial"/><w:sz w:val="22"/></w:rPr></w:rPrDefault><w:pPrDefault><w:pPr><w:spacing w:after="140" w:line="276" w:lineRule="auto"/></w:pPr></w:pPrDefault></w:docDefaults><w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/></w:style><w:style w:type="paragraph" w:styleId="Title"><w:name w:val="Title"/><w:basedOn w:val="Normal"/><w:pPr><w:keepNext/><w:spacing w:after="300"/></w:pPr><w:rPr><w:b/><w:color w:val="245C49"/><w:sz w:val="40"/></w:rPr></w:style><w:style w:type="paragraph" w:styleId="Heading1"><w:name w:val="heading 1"/><w:basedOn w:val="Normal"/><w:pPr><w:keepNext/><w:spacing w:before="260" w:after="160"/></w:pPr><w:rPr><w:b/><w:color w:val="245C49"/><w:sz w:val="28"/></w:rPr></w:style></w:styles>''',
        'docProps/core.xml': '''<?xml version="1.0" encoding="UTF-8"?><cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:title>Little Plans — AI Playdate Coordinator</dc:title><dc:creator>Little Plans</dc:creator><cp:lastModifiedBy>Little Plans</cp:lastModifiedBy></cp:coreProperties>''',
    }
    with ZipFile(OUTPUT, 'w') as archive:
        for name, value in files.items():
            info = ZipInfo(name, (2026, 1, 1, 0, 0, 0))
            info.compress_type = ZIP_DEFLATED
            archive.writestr(info, value.encode())
    print(f'Created {OUTPUT.name}')


if __name__ == '__main__':
    build()
