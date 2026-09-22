"""Fetch or verify the exact MoleculeNet ESOL benchmark snapshot."""
import argparse
import csv
import hashlib
import io
import json
import math
import os
import tempfile
from pathlib import Path
from urllib.request import urlopen


DATA = Path(__file__).resolve().parents[1] / "data"
MANIFEST = json.loads((DATA / "esol.manifest.json").read_text())


def validate(raw: bytes) -> list[dict[str, str]]:
    digest = hashlib.sha256(raw).hexdigest()
    if digest != MANIFEST["sha256"] or len(raw) != MANIFEST["bytes"]:
        raise ValueError(f"ESOL snapshot integrity check failed (sha256={digest})")
    rows = list(csv.DictReader(io.StringIO(raw.decode("utf-8"))))
    if len(rows) != MANIFEST["rows"]:
        raise ValueError("Unexpected number of ESOL records")
    for row in rows:
        if not row[MANIFEST["structure"]].strip() or not math.isfinite(float(row[MANIFEST["target"]])):
            raise ValueError(f"Invalid raw benchmark row for {row[MANIFEST['identifier']]}")
    return rows


def load_snapshot(path: Path, check_only: bool) -> list[dict[str, str]]:
    if path.exists() or check_only:
        return validate(path.read_bytes())
    errors = []
    for url in (MANIFEST["url"], MANIFEST["pinned_mirror"]):
        try:
            with urlopen(url, timeout=45) as response:
                raw = response.read(MANIFEST["bytes"] + 1)
            rows = validate(raw)
            break
        except (OSError, ValueError) as exc:
            errors.append(f"{url}: {exc}")
    else:
        raise ValueError("Could not obtain the pinned ESOL snapshot. " + " | ".join(errors))
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        tmp_path = Path(tmp.name)
        try:
            tmp.write(raw)
            tmp.flush()
            os.fsync(tmp.fileno())
        except BaseException:
            tmp_path.unlink(missing_ok=True)
            raise
    try:
        os.replace(tmp_path, path)
    finally:
        tmp_path.unlink(missing_ok=True)
    return rows


def check_deepchem(path: Path, rows: list[dict[str, str]]) -> None:
    import deepchem as dc
    import numpy as np

    if dc.__version__ != "2.8.0":
        raise ValueError("This audit uses deepchem==2.8.0")
    loader = dc.data.CSVLoader(
        tasks=[MANIFEST["target"]],
        id_field=MANIFEST["identifier"],
        feature_field=MANIFEST["structure"],
        featurizer=dc.feat.DummyFeaturizer(),
    )
    with tempfile.TemporaryDirectory() as output:
        dataset = loader.create_dataset(str(path), data_dir=output)
        np.testing.assert_array_equal(dataset.ids, [row[MANIFEST["identifier"]] for row in rows])
        np.testing.assert_array_equal(dataset.X.reshape(-1), [row[MANIFEST["structure"]] for row in rows])
        expected = [float(row[MANIFEST["target"]]) for row in rows]
        np.testing.assert_allclose(dataset.y[:, 0], expected, rtol=0, atol=1e-7)
        np.testing.assert_array_equal(dataset.w[:, 0], np.ones(len(rows)))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DATA / MANIFEST["filename"])
    parser.add_argument("--check", action="store_true", help="Validate an existing file offline")
    parser.add_argument("--deepchem", action="store_true", help="Cross-check raw rows via DeepChem 2.8.0")
    args = parser.parse_args()
    try:
        rows = load_snapshot(args.output, check_only=args.check)
        if args.deepchem:
            check_deepchem(args.output, rows)
    except (ValueError, OSError, ImportError, AssertionError) as exc:
        parser.exit(1, f"ESOL verification failed: {exc}\n")
    print(f"Verified {len(rows)} ESOL records at {args.output} (SHA-256 {MANIFEST['sha256']})")
    if args.deepchem:
        print("DeepChem agreed on identifiers, SMILES, raw labels, and label weights in source order.")


if __name__ == "__main__":
    main()
