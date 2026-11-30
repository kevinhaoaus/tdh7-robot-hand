"""Split an existing named assembly into editable STEP solids for Fusion.

Parts retain assembly coordinates so inserting at the origin preserves placement.
These are imported B-reps, not native Fusion sketches, joints, or a feature timeline.
"""
import argparse
from pathlib import Path

import cadquery as cq
from audit_step import ROOT, load_parts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, default=ROOT/'cad_out/assembly.step')
    parser.add_argument('--output', type=Path, default=ROOT/'cad_out/fusion')
    args = parser.parse_args()
    parts = load_parts(args.input)
    args.output.mkdir(parents=True, exist_ok=True)
    for name, shape in parts:
        if Path(name).name != name or name in ('.', '..'):
            raise ValueError(f'Unsafe component name: {name}')
        cq.exporters.export(shape, str(args.output / f'{name}.step'))
    print(f'Exported {len(parts)} named component STEP files to {args.output}')


if __name__ == '__main__':
    main()
