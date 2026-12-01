"""CPU reference experiment on the measured ESOL response, with shared evaluation helpers."""
import argparse
from collections import Counter
from functools import lru_cache
import hashlib
import io
import json
import math
import os
from pathlib import Path
import platform
import tempfile

import joblib
import numpy as np
import pandas as pd
from rdkit import DataStructs, rdBase
import sklearn
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from .chemistry import CHEMISTRY_VERSION, descriptors, fingerprint, fingerprint_array, standardize
from .splits import PARTITIONS, audit_pairs, grouped_split, nearest_training, scaffold_key

TARGET = "measured log solubility in mols per litre"
DESCRIPTORS = ("molecular_weight", "logp", "hbd", "hba", "tpsa")
ARTIFACT = Path("artifacts/classical.joblib")


def prepare_benchmark(path, expected_digest):
    """Read only the structure and measurement from a checksum-verified snapshot."""
    payload = Path(path).read_bytes()
    if hashlib.sha256(payload).hexdigest() != expected_digest:
        raise ValueError("Dataset digest mismatch; verify the pinned benchmark")
    raw = pd.read_csv(io.BytesIO(payload), usecols=["smiles", TARGET], keep_default_na=False)
    rows = []
    reasons = Counter()
    for smiles, label in zip(raw["smiles"], raw[TARGET]):
        try:
            parent = standardize(smiles)
        except ValueError:
            reasons["unsupported_structure"] += 1
            continue
        try:
            target = float(label)
            if not np.isfinite(target):
                raise ValueError
        except (ValueError, TypeError):
            reasons["invalid_target"] += 1
            continue
        rows.append((parent, target))
    observations = pd.DataFrame(rows, columns=["smiles", "target"])
    grouped = observations.groupby("smiles", sort=True)["target"]
    frame = grouped.agg(target="median", source_rows="count").reset_index()
    audit = {
        "raw_rows": len(raw),
        "unique_parents": len(frame),
        "excluded_by_reason": dict(reasons),
        "duplicate_rows_collapsed": len(rows) - len(frame),
        "parents_with_conflicting_targets": int((grouped.nunique() > 1).sum()),
    }
    return frame, audit


def regression_metrics(y_true, y_pred):
    if len(y_true) < 2 or np.ptp(np.asarray(y_true)) == 0:
        raise ValueError("R-squared requires at least two observations with differing targets")
    return {
        "mae": float(mean_absolute_error(y_true, y_pred)),
        "rmse": float(mean_squared_error(y_true, y_pred) ** 0.5),
        "r2": float(r2_score(y_true, y_pred)),
    }


def conformal_radius(y_cal, pred_cal, alpha):
    residuals = np.abs(np.asarray(y_cal) - np.asarray(pred_cal))
    if not 0 < alpha < 1 or not np.all(np.isfinite(residuals)):
        raise ValueError("Supply finite calibration residuals and alpha in (0, 1)")
    rank = math.ceil((len(residuals) + 1) * (1 - alpha))
    if rank > len(residuals):
        raise ValueError("Too few calibration records for a finite interval at this level")
    return float(np.partition(residuals, rank - 1)[rank - 1])


def interval_metrics(y_test, pred_test, radius):
    errors = np.abs(np.asarray(y_test) - np.asarray(pred_test))
    return {"coverage": float(np.mean(errors <= radius)), "mean_width": float(2 * radius)}


def _desc_row(smiles):
    values = descriptors(smiles)
    return [values[key] for key in DESCRIPTORS]


def _atomic_file(path, writer):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        staging = Path(tmp.name)
    try:
        writer(staging)
        os.replace(staging, path)
    finally:
        staging.unlink(missing_ok=True)


def _write_json(path, data):
    _atomic_file(path, lambda dest: dest.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n"))


def run(config):
    frame, audit = prepare_benchmark(config["dataset"], config["sha256"])
    smiles = frame["smiles"].tolist()
    fps = [fingerprint(s) for s in smiles]
    scaffolds = [scaffold_key(s) for s in smiles]
    assignments, components = grouped_split(scaffolds, fps, config["fractions"], config["similarity_cutoff"], config["seed"])
    cross = audit_pairs(scaffolds, fps, assignments, config["similarity_cutoff"])
    nearest = nearest_training(fps, assignments)
    masks = {part: np.asarray(assignments) == part for part in PARTITIONS}
    threshold = float(np.quantile(nearest[masks["train"]], config["domain_quantile"]))
    frame = frame.assign(split=assignments, component=components, scaffold=scaffolds,
                         nearest_train_tanimoto=nearest, in_domain=nearest >= threshold)
    reports = Path(config["reports"])
    artifacts = Path(config["artifacts"])
    manifest = frame.to_csv(index=False, lineterminator="\n").encode()
    split_digest = hashlib.sha256(manifest).hexdigest()
    _atomic_file(reports / "split.csv", lambda dest: dest.write_bytes(manifest))
    print(f"Audited {len(frame)} parents; split manifest {split_digest}", flush=True)

    desc = np.asarray([_desc_row(s) for s in smiles])
    bits = np.stack([fingerprint_array(s) for s in smiles])
    y = frame["target"].to_numpy()
    train, valid, cal, test = (masks[part] for part in PARTITIONS)
    estimators = {
        "train_mean": (DummyRegressor(strategy="mean"), desc),
        "descriptor_ridge": (make_pipeline(StandardScaler(), Ridge(alpha=config["ridge_alpha"])), desc),
        "fingerprint_rf": (RandomForestRegressor(random_state=config["seed"], **config["forest"]), bits),
    }
    predictions = frame.loc[test, ["smiles", "target", "nearest_train_tanimoto", "in_domain"]].copy()
    models, metrics, radii = {}, {}, {}
    for key, (estimator, features) in estimators.items():
        estimator.fit(features[train], y[train])
        validation = estimator.predict(features[valid])
        calibration = estimator.predict(features[cal])
        radius = conformal_radius(y[cal], calibration, config["alpha"])
        estimates = estimator.predict(features[test])
        predictions[key] = estimates
        predictions[key + "_lower"] = estimates - radius
        predictions[key + "_upper"] = estimates + radius
        domain_metrics = {}
        for label, mask in (("inside", nearest[test] >= threshold), ("outside", nearest[test] < threshold)):
            if mask.any():
                domain_metrics[label] = {"n": int(mask.sum()), "mae": float(mean_absolute_error(y[test][mask], estimates[mask])),
                                         **interval_metrics(y[test][mask], estimates[mask], radius)}
        models[key] = estimator
        radii[key] = radius
        metrics[key] = {
            "validation": regression_metrics(y[valid], validation),
            "test": regression_metrics(y[test], estimates),
            "calibration_radius": radius,
            "interval": interval_metrics(y[test], estimates, radius),
            "test_by_domain": domain_metrics,
        }
    versions = {"python": platform.python_version(), "rdkit": rdBase.rdkitVersion, "sklearn": sklearn.__version__,
                "numpy": np.__version__, "pandas": pd.__version__}
    report = {
        "target": "log10(S / (mol/L))", "chemistry_version": CHEMISTRY_VERSION,
        "versions": versions, "config": config, "split_sha256": split_digest, "preprocessing": audit,
        "counts": {part: int(mask.sum()) for part, mask in masks.items()},
        "components": len(set(components)), "max_cross_partition_tanimoto": cross,
        "domain_threshold": threshold, "interval_level": 1 - config["alpha"], "models": metrics,
    }
    bundle = {
        "chemistry_version": CHEMISTRY_VERSION, "versions": versions, "split_sha256": split_digest,
        "models": models, "radii": radii, "interval_level": 1 - config["alpha"], "domain_threshold": threshold,
        "train_fps": [fp for fp, is_train in zip(fps, train) if is_train],
        "membership": {hashlib.sha256(s.encode()).hexdigest(): part for s, part in zip(smiles, assignments)},
    }
    checkpoint = artifacts / "classical.joblib"
    _atomic_file(checkpoint, lambda dest: joblib.dump(bundle, dest, compress=3))
    report["checkpoint_sha256"] = hashlib.sha256(checkpoint.read_bytes()).hexdigest()
    _atomic_file(reports / "test_predictions.csv", lambda dest: predictions.to_csv(dest, index=False))
    _write_json(reports / "classical.json", report)
    return report


@lru_cache(maxsize=2)
def _load(path, modified_ns):
    # joblib is executable serialization. Only load artifacts created by the local trainer.
    bundle = joblib.load(path)
    if bundle["chemistry_version"] != CHEMISTRY_VERSION:
        raise ValueError("Model was trained with a different chemical representation")
    return bundle


def _bundle(path, expected_split_sha256=None):
    path = Path(path)
    bundle = _load(str(path.resolve()), path.stat().st_mtime_ns)
    if expected_split_sha256 is not None and bundle["split_sha256"] != expected_split_sha256:
        raise ValueError("Classical checkpoint split does not match the expected split")
    return bundle


def _domain(smiles, bundle):
    similarity = max(DataStructs.BulkTanimotoSimilarity(fingerprint(smiles), bundle["train_fps"]))
    threshold = bundle["domain_threshold"]
    return {"nearest_train_tanimoto": similarity, "domain_threshold": threshold, "in_domain": similarity >= threshold}


def domain_info(smiles, artifact=ARTIFACT, *, expected_split_sha256=None):
    return _domain(smiles, _bundle(artifact, expected_split_sha256))


def predict(smiles, artifact=ARTIFACT, *, expected_split_sha256=None):
    parent = standardize(smiles)
    bundle = _bundle(artifact, expected_split_sha256)
    desc, bits = [_desc_row(parent)], [fingerprint_array(parent)]
    predictions = {}
    for key, estimator in bundle["models"].items():
        value = float(estimator.predict(bits if key == "fingerprint_rf" else desc)[0])
        radius = bundle["radii"][key]
        predictions[key] = {"value": value, "lower": value - radius, "upper": value + radius}
    return {
        "models": predictions, "interval_level": bundle["interval_level"],
        "benchmark_membership": bundle["membership"].get(hashlib.sha256(parent.encode()).hexdigest(), "absent"),
        **_domain(parent, bundle),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path("configs/training.json"))
    config = json.loads(parser.parse_args().config.read_text())
    report = run(config)
    for name, metrics in report["models"].items():
        print(name, json.dumps(metrics["test"]))


if __name__ == "__main__":
    main()
