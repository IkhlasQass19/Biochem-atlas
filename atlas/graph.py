"""A bond-aware graph regressor and a CPU training entry point for the frozen ESOL split."""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import math
import random
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd
import torch
import torch_geometric
from rdkit import Chem
from torch import nn
from torch_geometric.data import Batch, Data
from torch_geometric.loader import DataLoader
from torch_geometric.nn import GINEConv, global_add_pool, global_mean_pool

from .chemistry import CHEMISTRY_VERSION, standardize

GRAPH_VERSION = "gine-v1"
ATOM_ELEMENTS = (5, 6, 7, 8, 9, 14, 15, 16, 17, 35, 53)
HYBRIDIZATIONS = ("SP", "SP2", "SP3", "SP3D", "SP3D2")
BOND_TYPES = ("SINGLE", "DOUBLE", "TRIPLE", "AROMATIC")
BOND_STEREO = ("STEREONONE", "STEREOZ", "STEREOE", "STEREOANY")


def _category(value, choices) -> list[float]:
    """Keep an explicit last category for values outside the vocabulary."""
    return [float(value == choice) for choice in choices] + [float(value not in choices)]


def _atom_features(atom) -> list[float]:
    cip = atom.GetProp("_CIPCode") if atom.HasProp("_CIPCode") else "unspecified"
    return (
        _category(atom.GetAtomicNum(), ATOM_ELEMENTS)
        + _category(str(atom.GetHybridization()), HYBRIDIZATIONS)
        + _category(cip, ("R", "S", "unspecified"))
        + [atom.GetDegree() / 4, atom.GetTotalNumHs() / 4, atom.GetFormalCharge() / 2,
           atom.GetMass() / 100, float(atom.GetIsAromatic()), float(atom.IsInRing())]
    )


def _bond_features(bond) -> list[float]:
    return (_category(str(bond.GetBondType()), BOND_TYPES)
            + _category(str(bond.GetStereo()), BOND_STEREO)
            + [float(bond.GetIsConjugated()), float(bond.IsInRing())])


ATOM_WIDTH = len(ATOM_ELEMENTS) + 1 + len(HYBRIDIZATIONS) + 1 + 4 + 6
BOND_WIDTH = len(BOND_TYPES) + 1 + len(BOND_STEREO) + 1 + 2


def molecule_graph(smiles: str) -> Data:
    mol = Chem.MolFromSmiles(standardize(smiles))
    Chem.AssignStereochemistry(mol, cleanIt=True, force=True)
    edges, attributes = [], []
    for bond in mol.GetBonds():
        i, j = bond.GetBeginAtomIdx(), bond.GetEndAtomIdx()
        features = _bond_features(bond)
        edges.extend(((i, j), (j, i)))
        attributes.extend((features, features))
    return Data(
        x=torch.tensor([_atom_features(atom) for atom in mol.GetAtoms()], dtype=torch.float32),
        edge_index=torch.tensor(edges, dtype=torch.long).reshape(-1, 2).T.contiguous(),
        edge_attr=torch.tensor(attributes, dtype=torch.float32).reshape(-1, BOND_WIDTH),
    )


class GraphRegressor(nn.Module):
    def __init__(self, hidden_channels: int, layers: int, dropout: float):
        super().__init__()
        h = hidden_channels
        self.encode = nn.Linear(ATOM_WIDTH, h)
        self.layers = nn.ModuleList([
            GINEConv(nn.Sequential(nn.Linear(h, h), nn.SiLU(), nn.Linear(h, h)),
                     edge_dim=BOND_WIDTH, train_eps=True)
            for _ in range(layers)
        ])
        self.norms = nn.ModuleList([nn.LayerNorm(h) for _ in range(layers)])
        self.readout = nn.Sequential(nn.Linear(2 * h + 1, h), nn.SiLU(), nn.Dropout(dropout),
                                     nn.Linear(h, 1))

    def forward(self, batch: Batch) -> torch.Tensor:
        x = self.encode(batch.x)
        for layer, norm in zip(self.layers, self.norms):
            message = layer(x, batch.edge_index, batch.edge_attr)
            x = nn.functional.silu(norm(x + message))
        sizes = (batch.ptr[1:] - batch.ptr[:-1]).to(x.dtype).unsqueeze(-1)
        mean = global_mean_pool(x, batch.batch, size=batch.num_graphs)
        total = global_add_pool(x, batch.batch, size=batch.num_graphs)
        pooled = torch.cat([mean, total / sizes.sqrt(), sizes.log1p()], dim=1)
        return self.readout(pooled).reshape(-1)


@torch.inference_mode()
def _outputs(model, loader):
    model.eval()
    return torch.cat([model(batch) for batch in loader]).numpy().astype(np.float64)


def _graphs_and_loaders(frame, batch_size, seed):
    loaders = {}
    for name in ("train", "validation", "calibration", "test"):
        part = frame.loc[frame["split"] == name]
        if part.empty:
            raise ValueError(f"Missing {name} partition")
        graphs = []
        for row in part.itertuples(index=False):
            graph = molecule_graph(row.smiles)
            graph.y = torch.tensor([float(row.target)], dtype=torch.float32)
            graphs.append(graph)
        loaders[name] = DataLoader(graphs, batch_size=batch_size, shuffle=name == "train",
                                   generator=torch.Generator().manual_seed(seed))
    return loaders


def train(split_path, classical_report, common_config, graph_config, report_dir, artifact_dir):
    from .training import conformal_radius, interval_metrics, regression_metrics

    cfg = json.loads(graph_config.read_text())
    common = json.loads(common_config.read_text())
    baseline = json.loads(classical_report.read_text())
    digest = hashlib.sha256(split_path.read_bytes()).hexdigest()
    if baseline["split_sha256"] != digest:
        raise ValueError("Split manifest differs from the classical evaluation")
    frame = pd.read_csv(split_path, keep_default_na=False)
    if frame["smiles"].duplicated().any() or not np.isfinite(frame["target"]).all():
        raise ValueError("Manifest contains duplicate structures or invalid labels")
    seed, alpha = common["seed"], common["alpha"]
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    torch.set_num_threads(cfg["threads"])
    torch.use_deterministic_algorithms(True)
    loaders = _graphs_and_loaders(frame, cfg["batch_size"], seed)
    target = {name: frame.loc[frame["split"] == name, "target"].to_numpy() for name in loaders}
    center, scale = float(target["train"].mean()), float(target["train"].std())
    if scale <= 0:
        raise ValueError("Training labels must have positive standard deviation")

    architecture = {name: cfg[name] for name in ("hidden_channels", "layers", "dropout")}
    model = GraphRegressor(**architecture)
    optimizer = torch.optim.AdamW(model.parameters(), lr=cfg["learning_rate"],
                                  weight_decay=cfg["weight_decay"])
    best_rmse, best_epoch, best_state = math.inf, 0, None
    history = []
    for epoch in range(1, cfg["max_epochs"] + 1):
        model.train()
        for batch in loaders["train"]:
            optimizer.zero_grad(set_to_none=True)
            guess = model(batch)
            loss = nn.functional.mse_loss(guess, (batch.y - center) / scale)
            loss.backward()
            nn.utils.clip_grad_norm_(model.parameters(), 5.0)
            optimizer.step()
        val_pred = center + scale * _outputs(model, loaders["validation"])
        rmse = float(np.sqrt(np.mean((val_pred - target["validation"]) ** 2)))
        if not np.isfinite(rmse):
            raise ValueError("Validation error became nonfinite")
        history.append(rmse)
        if rmse < best_rmse:
            best_rmse, best_epoch = rmse, epoch
            best_state = copy.deepcopy(model.state_dict())
        if epoch - best_epoch >= cfg["patience"]:
            break

    model.load_state_dict(best_state)
    pred_cal = center + scale * _outputs(model, loaders["calibration"])
    radius = float(conformal_radius(target["calibration"], pred_cal, alpha))
    pred_test = center + scale * _outputs(model, loaders["test"])
    test = frame.loc[frame["split"] == "test", ["smiles", "target", "nearest_train_tanimoto", "in_domain"]].copy()
    test["prediction"], test["lower"], test["upper"] = pred_test, pred_test - radius, pred_test + radius
    by_domain = {}
    for inside, subset in test.groupby("in_domain"):
        y, p = subset["target"].to_numpy(), subset["prediction"].to_numpy()
        by_domain["inside" if inside else "outside"] = {
            "n": len(y), "mae": float(np.mean(np.abs(y - p))),
            **interval_metrics(y, p, radius),
        }
    report = {
        "model": GRAPH_VERSION, "seed": seed, "config": cfg, "best_epoch": best_epoch,
        "epochs_run": epoch, "validation_rmse_history": history, "best_validation_rmse": best_rmse,
        "split_sha256": digest, "counts": {name: len(y) for name, y in target.items()},
        "test_metrics": regression_metrics(target["test"], pred_test),
        "interval": {"nominal_coverage": 1 - alpha, "radius": radius,
                     **interval_metrics(target["test"], pred_test, radius)},
        "by_domain": by_domain, "domain_threshold": baseline["domain_threshold"],
        "target": "log10(mol/L)", "software": {"torch": str(torch.__version__),
                                               "torch_geometric": torch_geometric.__version__},
    }
    checkpoint = {"version": GRAPH_VERSION, "chemistry": CHEMISTRY_VERSION, "architecture": architecture,
                  "state": model.state_dict(), "target_mean": center, "target_sd": scale,
                  "radius": radius, "nominal_coverage": 1 - alpha, "split_sha256": digest}
    artifact_dir.mkdir(parents=True, exist_ok=True)
    report_dir.mkdir(parents=True, exist_ok=True)
    temporary = artifact_dir / "graph.pt.tmp"
    torch.save(checkpoint, temporary)
    temporary.replace(artifact_dir / "graph.pt")
    report["checkpoint_sha256"] = hashlib.sha256((artifact_dir / "graph.pt").read_bytes()).hexdigest()
    test.to_csv(report_dir / "graph_test_predictions.csv", index=False)
    (report_dir / "graph.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    return report


@lru_cache(maxsize=2)
def _load_model(path: str, mtime: int):
    checkpoint = torch.load(path, map_location="cpu", weights_only=True)
    if checkpoint["version"] != GRAPH_VERSION or checkpoint["chemistry"] != CHEMISTRY_VERSION:
        raise ValueError("Graph checkpoint feature version mismatch")
    model = GraphRegressor(**checkpoint["architecture"])
    model.load_state_dict(checkpoint.pop("state"))
    model.eval()
    return model, checkpoint


@torch.inference_mode()
def predict_graph(smiles: str, artifact=Path("artifacts/graph.pt"), classical_artifact=None, *,
                  expected_split_sha256=None):
    from .training import domain_info

    path = Path(artifact).resolve()
    model, metadata = _load_model(str(path), path.stat().st_mtime_ns)
    split_digest = metadata["split_sha256"]
    if expected_split_sha256 is not None and split_digest != expected_split_sha256:
        raise ValueError("Graph checkpoint split does not match the expected split")
    domain = domain_info(smiles, classical_artifact or path.with_name("classical.joblib"),
                         expected_split_sha256=split_digest)
    graph = Batch.from_data_list([molecule_graph(smiles)])
    value = float(model(graph).item()) * metadata["target_sd"] + metadata["target_mean"]
    radius = metadata["radius"]
    return {"model": GRAPH_VERSION, "unit": "log10(mol/L)", "value": value,
            "interval": [value - radius, value + radius],
            "nominal_coverage": metadata["nominal_coverage"], **domain}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--split", type=Path, default=Path("reports/split.csv"))
    p.add_argument("--classical-report", type=Path, default=Path("reports/classical.json"))
    p.add_argument("--config", type=Path, default=Path("configs/training.json"))
    p.add_argument("--graph-config", type=Path, default=Path("configs/graph.json"))
    p.add_argument("--reports", type=Path, default=Path("reports"))
    p.add_argument("--artifacts", type=Path, default=Path("artifacts"))
    args = p.parse_args()
    report = train(args.split, args.classical_report, args.config, args.graph_config,
                   args.reports, args.artifacts)
    print(json.dumps({"test_metrics": report["test_metrics"], "interval": report["interval"]}, indent=2))


if __name__ == "__main__":
    main()
