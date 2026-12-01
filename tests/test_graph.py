import pytest
import joblib

torch = pytest.importorskip("torch")
pytest.importorskip("torch_geometric")

from torch_geometric.data import Batch

from atlas.chemistry import CHEMISTRY_VERSION
from atlas.graph import BOND_WIDTH, GRAPH_VERSION, GraphRegressor, molecule_graph, predict_graph


def test_bond_encoding_bidirectionality_and_zero_edges():
    single = molecule_graph("CC")
    double = molecule_graph("C=C")
    assert set(map(tuple, single.edge_index.T.tolist())) == {(0, 1), (1, 0)}
    assert torch.equal(single.edge_attr[0], single.edge_attr[1])
    assert not torch.equal(single.edge_attr[0], double.edge_attr[0])
    methane = molecule_graph("C")
    assert methane.edge_index.shape == (2, 0)
    assert methane.edge_attr.shape == (0, BOND_WIDTH)
    model = GraphRegressor(16, 2, 0).eval()
    with torch.no_grad():
        first = model(Batch.from_data_list([methane]))
        mixed = model(Batch.from_data_list([methane, single]))
    assert mixed.shape == (2,)
    assert torch.isfinite(mixed).all()
    assert torch.allclose(mixed[:1], first, atol=1e-6)


def test_readout_invariant_to_renumbering():
    graph = molecule_graph("CC(O)F")
    perm = torch.tensor([2, 0, 3, 1])
    reordered = graph.clone()
    reordered.x = graph.x[perm]
    reordered.edge_index = torch.argsort(perm)[graph.edge_index]
    model = GraphRegressor(12, 3, 0).eval()
    with torch.no_grad():
        result = model(Batch.from_data_list([graph, reordered]))
    assert torch.allclose(result[0], result[1], atol=1e-6)


def test_graph_rejects_mismatched_report_and_domain_checkpoints(tmp_path):
    path = tmp_path / "graph.pt"
    architecture = {"hidden_channels": 12, "layers": 1, "dropout": 0}
    torch.save({"version": GRAPH_VERSION, "chemistry": CHEMISTRY_VERSION,
                "split_sha256": "first-split", "architecture": architecture,
                "state": GraphRegressor(**architecture).state_dict()}, path)
    joblib.dump({"chemistry_version": CHEMISTRY_VERSION, "split_sha256": "second-split"},
                tmp_path / "classical.joblib")
    with pytest.raises(ValueError, match="Graph checkpoint split"):
        predict_graph("CCO", path, expected_split_sha256="second-split")
    with pytest.raises(ValueError, match="Classical checkpoint split"):
        predict_graph("CCO", path)
