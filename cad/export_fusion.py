"""Export a hierarchical STEP assembly and a matching folder tree for Fusion.

Each physical leaf remains a separate solid/component. All files use the same
assembly coordinates in millimetres. No native sketches or motion joints implied.
"""
import argparse
import hashlib
import json
import shutil
from pathlib import Path

import cadquery as cq
from audit_step import ROOT, assembly_parts

FINGERS = {'index': '02_Index', 'middle': '03_Middle', 'ring': '04_Ring', 'little': '05_Little'}
ACTUATORS = {'index', 'middle', 'ring', 'little', 'thumb_flex', 'thumb_abd', 'spread'}
ROUTES = {f'{f}_{side}' for f in FINGERS for side in ('flex', 'ext')} | {
    'thumb_flex', 'thumb_ext', 'thumb_adduct', 'thumb_abduct', 'spread'}
PRINTED = 'printed_PETG'
SOFT = 'printed_TPU'
HARDWARE = 'purchased_simplified'
REFERENCE = 'supplier_case_reference'
COLORS = {PRINTED: (0.22, 0.48, 0.68), SOFT: (0.15, 0.17, 0.19),
          HARDWARE: (0.70, 0.72, 0.75), REFERENCE: (0.85, 0.42, 0.12),
          'purchased_silicone': (0.22, 0.23, 0.25)}


def classify(name):
    """Explicit assembly ownership; fail on new unclassified parts."""
    for prefix, kind in [('spool_adaptor_', PRINTED), ('spool_', PRINTED),
                         ('horn_spacer_', PRINTED), ('servo_horn_', HARDWARE),
                         ('servo_output_shaft_', HARDWARE),
                         *((f'case_screw_{i}_', HARDWARE) for i in range(4)),
                         ('servo_', REFERENCE)]:
        if name.startswith(prefix) and name[len(prefix):] in ACTUATORS:
            group = ['02_Forearm', '02_Actuators', name[len(prefix):]]
            if kind == REFERENCE:
                group.append('Reference_only')
            return group, kind
    for prefix, kind in [('bearing_', HARDWARE), ('screw_', HARDWARE), ('nut5_', HARDWARE),
                         ('adjuster_', HARDWARE), ('housing_', HARDWARE), ('sleeve_', PRINTED),
                         ('series_spring_', HARDWARE), ('lower_ferrule_', HARDWARE),
                         ('wrist_ferrule_', HARDWARE),
                         ('spring_seat_', PRINTED), ('tool_', PRINTED)]:
        if name.startswith(prefix) and not name.startswith('housing_comb'):
            route = name[len(prefix):]
            if route in ROUTES:
                return ['02_Forearm', '03_Tendon_routes', route], kind
            raise ValueError(f'Unknown tendon route: {name}')
    for f, group in FINGERS.items():
        if name.startswith(f + '_'):
            return ['01_Hand', group], SOFT if 'pad' in name else PRINTED
    if name.startswith('thumb_'):
        return ['01_Hand', '06_Thumb'], SOFT if 'pad' in name else PRINTED
    if name in ('palm_frame', 'palm_cover', 'wrist_plate', 'spread_bar', 'palm_pad'):
        return ['01_Hand', '01_Palm'], SOFT if name == 'palm_pad' else PRINTED
    if name.startswith('forearm_') or name.startswith('housing_comb'):
        return ['02_Forearm', '01_Frame'], PRINTED
    if name in ('arm_base_plate', 'gopro_connector'):
        return ['03_Mounts'], PRINTED
    if name in ('stand_tray', 'stand_lid'):
        return ['04_Optional_stand'], PRINTED
    raise ValueError(f'No assembly classification for {name}')


def make_assembly(parts, name='TDH7'):
    root = cq.Assembly(name=name)
    groups = {(): root}
    # Create each nested assembly before attaching it to its parent. CadQuery
    # copies the subassembly on add(), so attach bottom-up after populating it.
    for leaf, shape in parts:
        path, kind = classify(leaf)
        for i in range(1, len(path)+1):
            key = tuple(path[:i])
            groups.setdefault(key, cq.Assembly(name=key[-1]))
        groups[tuple(path)].add(shape, name=leaf, color=cq.Color(*COLORS[kind]))
    for key in sorted((k for k in groups if k), key=len, reverse=True):
        groups[key[:-1]].add(groups[key])
    return root


def export_package(source, output):
    assembly = cq.Assembly.load(str(source))
    parts = assembly_parts(assembly)
    names = [n for n, _ in parts]
    if any(Path(n).name != n or n in ('.', '..') for n in names):
        raise ValueError('Unsafe component name')
    entries = []
    # Validate all classifications before starting to write the package.
    for name, shape in parts:
        groups, kind = classify(name)
        if not shape.isValid() or not shape.Solids():
            raise ValueError(f'Invalid or non-solid part: {name}')
        entries.append(dict(name=name, groups=groups, kind=kind,
                            step='/'.join(groups + ['parts', name+'.step'])))
    output.mkdir(parents=True, exist_ok=True)
    target = output/'START_HERE.step'
    paths = {name for _, name, _, _ in assembly}
    expected = {'/'.join(['TDH7', *e['groups'], e['name']]) for e in entries}
    if paths == expected:
        # The main build is already nested. Preserve its original B-reps, as a
        # second STEP translation can approximate the swept comb bores again.
        if source.resolve() != target.resolve():
            shutil.copyfile(source, target)
    else:
        make_assembly(parts).save(str(target))
    subgroups = {}
    for (name, shape), entry in zip(parts, entries):
        target = output/entry['step']
        target.parent.mkdir(parents=True, exist_ok=True)
        cq.exporters.export(shape, str(target))
        groups = entry['groups']
        for i in range(1, len(groups)+1):
            subgroups.setdefault(tuple(groups[:i]), []).append((name, shape))
    for group, subset in subgroups.items():
        # Relative subtree without repeated top-level parents.
        subtree = make_assembly(subset)
        node = subtree
        for segment in group:
            node = next(child for child in node.children if child.name == segment)
        node.save(str(output.joinpath(*group)/'_assembly.step'))
    manifest = dict(schema_version=1, source=source.name,
                    source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
                    entry_sha256=hashlib.sha256((output/'START_HERE.step').read_bytes()).hexdigest(),
                    units='mm', coordinates='All parts retain source assembly coordinates',
                    native_timeline=False, motion_joints=False, components=entries,
                    limitations=['Servo cases, drive horns and exposed output shafts are supplier-derived; internal gears and unused rear idler horns omitted.',
                                 'Purchased hardware is simplified; threads and electrical connectors are incomplete.',
                                 'Contact, fastener access and motion are not certified by a nonintersecting pose.'])
    (output/'manifest.json').write_text(json.dumps(manifest, indent=2)+'\n')
    (output/'README.txt').write_text(
        'OPEN START_HERE.step in Fusion to load the nested component assembly.\n'
        'Each subfolder also has _assembly.step and a parts/ folder of separate solids.\n'
        'Do not import both a parent assembly and its children: that duplicates geometry.\n'
        'All files use mm and preserve assembled positions. Edit one component at a time.\n'
        'Orange Reference_only components are supplier-derived cases; do not print them.\n'
        'manifest.json identifies printed PETG/TPU, purchased hardware and reference bodies.\n'
        'Imported solids are editable B-reps, not a native parametric feature history.\n'
        'See ../../docs/fusion_assembly.md for Fusion archive creation and fit limitations.\n')
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, default=ROOT/'cad_out/robot_assembly.step')
    parser.add_argument('--output', type=Path, default=ROOT/'cad_out/FusionFactoryMount')
    args = parser.parse_args()
    manifest = export_package(args.input, args.output)
    print(f"Exported {len(manifest['components'])} components to {args.output}")


if __name__ == '__main__':
    main()
