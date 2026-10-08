# Learning aqueous solubility from molecular graphs

A standardized parent becomes an undirected molecular graph with one node per explicit atom. Each bond contributes two directed edges with identical bond features. Node features encode element, hybridization, assigned stereochemistry, degree, attached hydrogen count, formal charge, atomic mass, aromaticity and ring membership. Edges encode bond type, RDKit bond stereochemistry, conjugation and ring membership. A separate category captures unsupported categorical values. The model handles a single-atom structure with an empty edge set.

## Message passing

Three GINE layers learn a vector at each atom. At a given layer, each atom receives the sum of its neighbors' messages. Each message combines the neighbor’s hidden vector with a learned projection of the bond attributes. A small neural network transforms the aggregated messages and the atom’s own vector. An outer residual connection, layer normalization and a SiLU activation complete each layer. After three steps, a node can incorporate information from atoms up to three bonds away. For the operator definition, see [PyG GINEConv](https://pytorch-geometric.readthedocs.io/en/2.6.1/generated/torch_geometric.nn.conv.GINEConv.html).

The network pools all atom vectors by their mean and by their sum divided by the square root of atom count. The readout receives those vectors along with log(1 + atom count). The mean represents average local chemistry, while the sum-based term and explicit count retain molecular-size information. Pooling makes the output independent of atom indexing. The network has no pretrained weights and uses neither 3D coordinates nor global RDKit descriptors.

## Reproduction and evaluation

From the repository root, run the classical experiment first and then run:

```sh
python -m atlas.graph
```

The graph trainer requires the byte-exact split manifest used in the classical report. Training minimizes mean squared error on log solubility standardized with the training mean and standard deviation. Configured defaults are 48 hidden channels, three layers, 0.1 readout dropout, batches of 48 graphs, AdamW with learning rate 0.0015 and weight decay 0.0001, gradient clipping at norm 5, and one CPU thread. The checkpoint with the lowest validation RMSE is retained, with an upper limit of 100 epochs and patience of 16 epochs. Seed and interval level come from the shared training configuration.

The calibration partition supplies the finite-sample absolute-residual quantile for symmetric prediction intervals. The held-out report gives test coverage and interval width alongside MAE, RMSE and R². Inference uses the same training-fingerprint applicability indicator as the classical models. Molecules outside the graph model's training chemistry can receive confidently wrong point estimates. A common interval radius cannot resolve differences in per-molecule uncertainty, and coverage can shift when scaffolds change.

Generated outputs include the CPU model in `artifacts/graph.pt`, aggregate metrics and validation history in `reports/graph.json`, and held-out predictions in `reports/graph_test_predictions.csv`. Results apply to this split and seed. More independent partitions would be needed to quantify variation in relative model performance. Temperature, pH, salt form, polymorph, assay protocol and solid-state interactions can affect solubility and are absent from these inputs. The target is a reported benchmark measurement in log10 mol/L. An inferred value is a prediction for the represented structure.

[Dataset background and limitations in MoleculeNet](https://doi.org/10.1039/C7SC02664A)

## Measured comparison on the bundled report

For seed 42, the model selected epoch 26 by validation RMSE (0.815), and training ended at epoch 42. The split contained 782 training, 112 validation, 112 calibration and 111 test parents. Each model below was scored on those same 111 test structures. Error and interval width are expressed in log10 mol/L units.

| Model | MAE | RMSE | R² | Coverage of nominal 90% interval | Mean width |
| --- | ---: | ---: | ---: | ---: | ---: |
| Training mean | 2.061 | 2.628 | −0.374 | 83.8% | 7.562 |
| Descriptor ridge | 0.903 | 1.254 | 0.687 | 91.0% | 4.160 |
| Morgan fingerprint random forest | 1.543 | 1.911 | 0.273 | 86.5% | 6.129 |
| Bond-aware GINE | 0.708 | 0.886 | 0.844 | 93.7% | 3.506 |

The graph model had the lowest error on this split. Its 0.708 MAE is an average absolute error on the logarithmic scale. Exponentiating gives a geometric mean absolute fold error of about 5.1. Its interval contained the benchmark target for 104 of 111 test structures. Each point estimate had an interval extending 1.753 log units on each side. The 30 test molecules outside the fingerprint-similarity domain had graph MAE 0.777, versus 0.682 for the other 81. This split contains too few out-of-domain structures to infer a reliable error function from similarity alone.

[Classical report](../reports/classical.json) · [Graph report and validation history](../reports/graph.json)
