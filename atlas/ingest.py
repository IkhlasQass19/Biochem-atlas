"""Ingest a CSV or the curated PubChem snapshot into reproducible, auditable tables."""
import argparse
import csv
import hashlib
import json
import tempfile
from contextlib import ExitStack
from pathlib import Path

from rdkit import rdBase

from .catalog import CATALOG_PATH, load_catalog
from .chemistry import CHEMISTRY_VERSION, DESCRIPTOR_UNITS, FP_RADIUS, FP_SIZE, descriptors, fingerprint, standardize


def write_dataset(rows, output: Path, *, smiles_column: str, provenance: dict) -> dict:
    """Preserve every source record and write unique calculated structures once."""
    output = Path(output)
    if output.exists():
        raise FileExistsError(f'Dataset directory already exists: {output}')
    output.parent.mkdir(parents=True, exist_ok=True)
    counts = {'accepted': 0, 'duplicate': 0, 'invalid': 0}
    first_rows: dict[str, int] = {}
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        stage = Path(tmp) / 'dataset'
        stage.mkdir()
        with ExitStack() as stack:
            def open_file(name):
                return stack.enter_context((stage / name).open('w', encoding='utf-8', newline=''))

            audit = open_file('audit.jsonl')
            table = csv.DictWriter(open_file('structures.csv'), fieldnames=[
                'record', 'parent_smiles', *DESCRIPTOR_UNITS, 'morgan_on_bits',
            ])
            table.writeheader()
            for record, row in enumerate(rows, 1):
                if None in row or smiles_column not in row:
                    raise ValueError(f'Malformed input table at data record {record}')
                log = {'record': record, 'input': row}
                try:
                    canon = standardize(row[smiles_column])
                    log['parent_smiles'] = canon
                    if canon in first_rows:
                        log.update(status='duplicate', first_record=first_rows[canon])
                    else:
                        calculated = descriptors(canon)
                        bits = list(fingerprint(canon).GetOnBits())
                        table.writerow({'record': record, 'parent_smiles': canon, **calculated,
                                        'morgan_on_bits': json.dumps(bits)})
                        first_rows[canon] = record
                        log['status'] = 'accepted'
                except ValueError as exc:
                    log.update(status='invalid', reason=str(exc))
                counts[log['status']] += 1
                audit.write(json.dumps(log, ensure_ascii=False) + '\n')

        manifest = {
            'source': provenance,
            'chemistry_version': CHEMISTRY_VERSION,
            'rdkit_version': rdBase.rdkitVersion,
            'counts': counts,
            'units': DESCRIPTOR_UNITS,
            'fingerprint': {'algorithm': 'Morgan bit vector', 'radius': FP_RADIUS,
                            'bits': FP_SIZE, 'chirality': True},
        }
        (stage / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
        stage.rename(output)
    return manifest


def digest(path: Path) -> str:
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    catalog = commands.add_parser('catalog', help='Import the versioned PubChem snapshot')
    catalog.add_argument('output', type=Path)
    file = commands.add_parser('csv', help='Import a CSV with one structure per source record')
    file.add_argument('input', type=Path)
    file.add_argument('output', type=Path)
    file.add_argument('--smiles-column', default='smiles')
    file.add_argument('--source', required=True, help='Upstream dataset citation, DOI, or URL')
    file.add_argument('--license', required=True, help='License or upstream terms applying to this file')
    args = parser.parse_args(argv)
    if args.command == 'catalog':
        result = write_dataset(load_catalog(), args.output, smiles_column='smiles', provenance={
            'name': 'PubChem curated structure snapshot', 'version': '2026-12-01',
            'sha256': digest(CATALOG_PATH), 'url': 'https://pubchem.ncbi.nlm.nih.gov/',
            'terms': 'https://pubchem.ncbi.nlm.nih.gov/docs/downloads',
        })
    else:
        with args.input.open(encoding='utf-8-sig', newline='') as stream:
            rows = csv.DictReader(stream, strict=True)
            fields = rows.fieldnames or []
            if args.smiles_column not in fields or len(set(fields)) != len(fields):
                parser.error('Input needs unique column names including the specified SMILES column')
            result = write_dataset(rows, args.output, smiles_column=args.smiles_column, provenance={
                'name': args.input.name, 'source': args.source, 'terms': args.license,
                'sha256': digest(args.input),
            })
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
