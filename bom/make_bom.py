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
from urllib.parse import quote

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent


def print_schedule(parts):
    """Each mount replaces the other. Both schedules include shared parts."""
    result = []
    seen = set()
    for part in parts:
        name, qty = part['part'], part['qty']
        path = f'stl/{name}.stl'
        if name in seen or not part['valid'] or not (ROOT/path).is_file():
            raise ValueError(f'Duplicate, invalid or missing printable part: {name}')
        seen.add(name)
        arm = 0 if name in ('stand_lid', 'stand_tray') else qty
        stand = 0 if name in ('arm_base_plate', 'gopro_connector') else qty
        result.append([name, arm, part['material'], stand, path, part['grams_each']])
    return result


def main():
    rows = json.loads((HERE/'bom_items.json').read_text())
    parts = json.loads((ROOT/'docs/parts.json').read_text())
    prints = print_schedule(parts)
    (HERE/'printed_parts.json').write_text(json.dumps(prints, indent=2) + '\n')
    allowances = json.loads((HERE/'budget_allowances.json').read_text())
    names = [r[1] for r in rows]
    if len(names) != len(set(names)) or allowances.keys() - set(names):
        raise ValueError('Purchase names must be unique and match all budget allowances')
    guide = json.loads((HERE/'taobao.json').read_text())
    if set(names) != guide.keys():
        raise ValueError('Taobao guide must cover each BOM item')
    with (HERE/'TDH7_BOM.csv').open('w', newline='') as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(['Category','Item','Specification / part number','Qty',
                         'Unit cost (USD)','Line total (USD)','Supplier','Link','Price basis',
                         'Fallback per unit (USD)','Applied allowance (USD)',
                         'Taobao search','Selection notes','Reference'])
        for cat,item,spec,qty,unit,supplier,url,basis in rows:
            primary = guide[item][0]
            search = 'https://s.taobao.com/search?q=' + quote(primary['query'], safe='')
            if supplier == 'Taobao search' and url != search:
                raise ValueError(f'Outdated Taobao search for {item}')
            amount = 0 if qty == 0 else ('QUOTE' if unit is None else round(qty*unit, 2))
            fallback = allowances.get(item)
            applied = 0 if amount != 'QUOTE' else ('MISSING' if fallback is None else round(qty*fallback, 2))
            writer.writerow([cat,item,spec,qty,unit,amount,supplier,url,basis,fallback,applied,
                             search,primary['note'],primary.get('reference','')])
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
    (HERE/'TDH7_BOM.xlsx.inspect.ndjson').unlink(missing_ok=True)


if __name__ == '__main__':
    main()
