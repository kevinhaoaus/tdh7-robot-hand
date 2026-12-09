"""Rebuild the arm BOM from bom_items.json using Artifact Tool.

Purchase quantities are packs unless specified. Optional rows default to zero.
None prices mean unquoted, never free. Printed parts are separately scheduled.
"""
import csv
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent


def repair_links(path, rows):
    """Update native hyperlinks unsupported by Artifact Tool's exposed API.

    Only hyperlink records are patched; formulas, values and styles are kept.
    """
    main = 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'
    rel = 'http://schemas.openxmlformats.org/package/2006/relationships'
    office = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
    with zipfile.ZipFile(path) as z:
        files = {n: z.read(n) for n in z.namelist()}
    sheet = ET.fromstring(files['xl/worksheets/sheet1.xml'])
    old = sheet.find(f'{{{main}}}hyperlinks')
    if old is not None:
        sheet.remove(old)
    relpath = 'xl/worksheets/_rels/sheet1.xml.rels'
    relationships = ET.fromstring(files[relpath]) if relpath in files else ET.Element(f'{{{rel}}}Relationships')
    for item in list(relationships):
        if item.get('Type', '').endswith('/hyperlink'):
            relationships.remove(item)
    hyperlinks = ET.Element(f'{{{main}}}hyperlinks')
    for i, row in enumerate(rows, 4):
        if row[6]:
            rid = f'tdh7Link{i}'
            ET.SubElement(hyperlinks, f'{{{main}}}hyperlink', {'ref': f'I{i}', f'{{{office}}}id': rid})
            ET.SubElement(relationships, f'{{{rel}}}Relationship',
                          {'Id': rid, 'Type': office+'/hyperlink', 'Target': row[6], 'TargetMode': 'External'})
    following = {'printOptions','pageMargins','pageSetup','headerFooter','rowBreaks',
                 'colBreaks','customProperties','cellWatches','ignoredErrors','drawing',
                 'legacyDrawing','legacyDrawingHF','picture','oleObjects','controls',
                 'webPublishItems','tableParts','extLst'}
    index = next((i for i, n in enumerate(sheet) if n.tag.split('}')[-1] in following), len(sheet))
    sheet.insert(index, hyperlinks)
    files['xl/worksheets/sheet1.xml'] = ET.tostring(sheet, encoding='utf-8', xml_declaration=True)
    files[relpath] = ET.tostring(relationships, encoding='utf-8', xml_declaration=True)
    with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED) as z:
        for name, data in files.items():
            z.writestr(name, data)


def main():
    rows = json.loads((HERE/'bom_items.json').read_text())
    with (HERE/'TDH7_BOM.csv').open('w', newline='') as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(['Category','Item','Specification / part number','Qty',
                         'Unit cost (USD)','Line total (USD)','Supplier','Link','Price basis'])
        for cat,item,spec,qty,unit,supplier,url,basis in rows:
            amount = 0 if qty == 0 else ('QUOTE' if unit is None else round(qty*unit, 2))
            writer.writerow([cat,item,spec,qty,unit,amount,supplier,url,basis])
    deps = Path.home()/'.cache/codex-runtimes/codex-primary-runtime/dependencies/node'
    modules = Path(os.environ.get('TDH7_NODE_MODULES', str(deps/'node_modules')))
    node = str(deps/'bin/node') if (deps/'bin/node').exists() else shutil.which('node')
    if not node or not (modules/'@oai/artifact-tool').exists():
        raise RuntimeError('CSV updated. To build XLSX, install Artifact Tool and set TDH7_NODE_MODULES.')
    with tempfile.TemporaryDirectory(prefix='tdh7-bom-') as folder:
        run = Path(folder)
        (run/'node_modules').symlink_to(modules, target_is_directory=True)
        shutil.copyfile(HERE/'write_bom.mjs', run/'write_bom.mjs')
        subprocess.run([node, str(run/'write_bom.mjs'), str(ROOT)], check=True)
    repair_links(HERE/'TDH7_BOM.xlsx', rows)
    (HERE/'TDH7_BOM.xlsx.inspect.ndjson').unlink(missing_ok=True)


if __name__ == '__main__':
    main()
