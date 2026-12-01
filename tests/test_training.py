import hashlib

import numpy as np
import pandas as pd
import pytest
from rdkit import DataStructs

from atlas.splits import audit_pairs, grouped_split, nearest_training, scaffold_key
from atlas.training import TARGET, conformal_radius, interval_metrics, prepare_benchmark, regression_metrics


def test_deduplicate_before_split_and_only_use_measured_target(tmp_path):
    source = tmp_path / "tiny.csv"
    pd.DataFrame({
        "smiles": ["OCC", "CCO", "not_smiles", "CC", "C"],
        TARGET: [-1.0, 1.0, 2.0, "inf", 0.5],
        "ESOL predicted log solubility in mols per litre": [99] * 5,
    }).to_csv(source, index=False)
    sha = hashlib.sha256(source.read_bytes()).hexdigest()
    table, audit = prepare_benchmark(source, sha)
    assert table.set_index("smiles").loc["CCO", "target"] == 0.0
    assert audit == {
        "raw_rows": 5, "unique_parents": 2,
        "excluded_by_reason": {"unsupported_structure": 1, "invalid_target": 1},
        "duplicate_rows_collapsed": 1, "parents_with_conflicting_targets": 1,
    }
    with pytest.raises(ValueError, match="digest"):
        prepare_benchmark(source, "wrong")


def test_murcko_scaffold_ignores_pendants_and_groups_acyclic_graphs():
    assert scaffold_key("COc1ccccc1") == scaffold_key("Cc1ccccc1")
    assert scaffold_key("CCC") == scaffold_key("CC(O)CC") == "[acyclic]"


def test_scaffold_and_similarity_edges_form_transitive_components():
    scaffolds = ["A", "A", "B", "C", "D", "E", "F", "G"]
    bitstrings = ["10000000", "01000000", "01000000", "00100000", "00010000", "00001000", "00000100", "00000001"]
    fps = [DataStructs.CreateFromBitString(bits) for bits in bitstrings]
    fractions = {"train": .625, "validation": .125, "calibration": .125, "test": .125}
    split, group = grouped_split(scaffolds, fps, fractions, .85, 41)
    assert split[:3] == [split[0]] * 3
    assert group[:3] == [group[0]] * 3
    assert set(split) == set(fractions)
    assert grouped_split(scaffolds, fps, fractions, .85, 41) == (split, group)
    assert max(audit_pairs(scaffolds, fps, split, .85).values()) < .85
    split[2] = "test" if split[0] != "test" else "validation"
    with pytest.raises(ValueError, match="leakage"):
        audit_pairs(scaffolds, fps, split, .85)


def test_nearest_train_excludes_self_and_fits_only_to_train():
    fps = [DataStructs.CreateFromBitString(bits) for bits in ["1000", "1100", "1110", "0001"]]
    scores = nearest_training(fps, ["train", "train", "test", "calibration"])
    np.testing.assert_allclose(scores, [.5, .5, 2 / 3, 0])


def test_finite_sample_conformal_order_statistic_and_metrics():
    pred = np.zeros(10)
    assert conformal_radius(np.arange(10), pred, .2) == 8.0  # ceil(11*.8)th residual
    assert interval_metrics([-3, -2, 1], [0, 0, 0], 2) == {"coverage": 2 / 3, "mean_width": 4.0}
    with pytest.raises(ValueError, match="Too few"):
        conformal_radius([.1, .2], [0, 0], .1)
    out = regression_metrics([0, 2], [1, 1])
    assert out == {"mae": 1.0, "rmse": 1.0, "r2": 0.0}


def test_cpu_training_artifacts_match_inference(tmp_path):
    from atlas.training import domain_info, predict, run

    # Regression fixture only; arbitrary labels exercise the pipeline end to end.
    smiles = ["CCO", "CCCO", "CO", "CCC", "C1CC1", "C1CCC1", "C1CCCC1",
              "C1CCCCC1", "c1ccccc1", "c1ccncc1", "c1cncnc1", "c1ccoc1",
              "c1ccsc1", "C1CCOC1", "C1CCNC1", "C1CCSCC1", "c1nccs1",
              "C1CNCCN1", "C1COCCO1", "C1COCCN1", "C1CCNS1", "c1csnn1"]
    source = tmp_path / "fixture.csv"
    pd.DataFrame({"smiles": smiles, TARGET: np.arange(len(smiles), dtype=float)}).to_csv(source, index=False)
    reports, artifacts = tmp_path / "reports", tmp_path / "artifacts"
    config = {
        "dataset": str(source), "sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
        "seed": 42, "fractions": {"train": .4, "validation": .2, "calibration": .2, "test": .2},
        "similarity_cutoff": .85, "domain_quantile": .05, "alpha": .5, "ridge_alpha": 1,
        "forest": {"n_estimators": 3, "n_jobs": 1}, "reports": str(reports), "artifacts": str(artifacts),
    }
    report = run(config)
    assert report["split_sha256"] == hashlib.sha256((reports / "split.csv").read_bytes()).hexdigest()
    heldout = pd.read_csv(reports / "test_predictions.csv").iloc[0]
    artifact = artifacts / "classical.joblib"
    assert report["checkpoint_sha256"] == hashlib.sha256(artifact.read_bytes()).hexdigest()
    response = predict(heldout["smiles"], artifact, expected_split_sha256=report["split_sha256"])
    for infer in (predict, domain_info):
        with pytest.raises(ValueError, match="split"):
            infer(heldout["smiles"], artifact, expected_split_sha256="incorrect")
    assert response["benchmark_membership"] == "test"
    assert response["interval_level"] == .5
    for key in report["models"]:
        pred = response["models"][key]
        assert pred["lower"] <= pred["value"] <= pred["upper"]
        assert pred["value"] == pytest.approx(heldout[key])
