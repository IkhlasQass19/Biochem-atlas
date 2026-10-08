# Predicting aqueous solubility from structure

Aqueous solubility is the amount of a substance that can dissolve at equilibrium under specified conditions. For molar solubility $S$, the response here is the base-ten logarithm of the numerical value of $S$ in mol/L. Moving from −3 to −2 on this scale corresponds to a tenfold increase in solubility. The size and polarity of the solute affect hydration, while interactions in the solid influence the energetic cost of dissolution. Ionization, salt form, temperature, pH and solid form can change a measurement even when a parent structure looks similar. This experiment has no condition-specific inputs. [Delaney (2004)](https://doi.org/10.1021/ci034243x)

## Reproduce the experiment

From the project root, fetch the pinned benchmark, then run the two training stages in order.

```bash
python scripts/fetch_esol.py
python -m atlas.training --config configs/training.json
python -m atlas.graph
```

The classical trainer reads only the structure and the measured response. All descriptors and fingerprints are recomputed from the selected parent form. The source CSV also contains a published ESOL prediction. Using that prediction or derived response information as input would confound this comparison. SHA-256 verification ties the run to the documented snapshot. [Dataset provenance](data.md)

## Split design

1. Standardize structures and collapse duplicate canonical isomeric parents. Use the median of all finite log-scale measurements for each parent. The snapshot contained 1,128 source rows and 1,117 unique parents. Eleven excess rows were collapsed, and six parents had differing measurements. The median keeps a parent with conflicting labels in exactly one partition, at the cost of losing condition-specific variation. [Representation rules](chemistry.md)
2. Compute Bemis–Murcko ring/linker frameworks without chirality. All compounds without a ring share the acyclic group. Generate a 2,048-bit radius-two Morgan fingerprint with chirality for each parent. Join equal-scaffold pairs and every pair with fingerprint Tanimoto similarity at least 0.85. Take the transitive closure so a chain of analogues stays together. This process uses structures alone. [Murcko scaffolds in RDKit](https://www.rdkit.org/docs/source/rdkit.Chem.Scaffolds.MurckoScaffold.html)
3. Start from sorted canonical SMILES, shuffle connected components with seed 42, sort by descending group size and assign each whole group to the partition furthest below its target count. The shuffle resolves equal-size ties. The target fractions are 70%, 10%, 10% and 10%. Large components can shift realized sizes and chemical composition. [MoleculeNet](https://doi.org/10.1039/C7SC02664A)
4. Check all pairs across all four partitions. The 255 components produced 782 training, 112 validation, 112 calibration and 111 test compounds. The highest training–test Tanimoto was 0.824. The highest across any partition boundary was 0.842. A lower similarity cutoff, a different fingerprint, or a different scaffold convention would define a different evaluation. The pair audit scales quadratically in compound count.
5. Fit all transformations and estimators on training data. Classical hyperparameters are fixed in the configuration. The graph trainer chooses its checkpoint by validation RMSE. Calibration rows set interval widths, while test rows estimate generalization and interval coverage. Both families use the same split manifest and record its hash. [Graph architecture and experiment](graph.md)

## Classical models

| Regressor | Representation | Learning rule |
| --- | --- | --- |
| Training mean | Constant | Predict average training log solubility for every input. |
| Ridge | Molecular weight, estimated logP, H-bond donors, H-bond acceptors, TPSA | Standardize each feature using training statistics, then minimize squared error plus an L2 coefficient penalty with alpha 1. |
| Random forest | Morgan bit fingerprint | Average 128 regression trees. Each split considers up to half the fingerprint features. Each leaf contains at least two examples. |

A linear model on physical descriptors can exploit broad trends across chemical families. A fingerprint model can learn how combinations of local atom environments correlate with measurements. Neither representation describes crystal packing or experimental conditions. Two distinct structures can share all five global descriptors, giving identical ridge predictions.

## Measured reference run

One deterministic split supports a paired comparison, with uncertainty about how much the ranking would change under different chemical partitions or random seeds. MAE is the mean absolute test error. RMSE squares errors before averaging and weights larger misses more heavily. Both use log10 molar units. R² measures improvement in squared error relative to the test-set mean, and can be negative. The mean baseline here predicts the training mean (−2.79) while the test mean is −4.16.

| Model | Test MAE | Test RMSE | Test R² | Nominal 90% interval, empirical test coverage | Mean interval width |
| --- | ---: | ---: | ---: | ---: | ---: |
| Training mean | 2.061 | 2.628 | −0.374 | 83.8% | 7.562 |
| Descriptor ridge | 0.903 | 1.254 | 0.687 | 91.0% | 4.160 |
| Fingerprint random forest | 1.543 | 1.911 | 0.273 | 86.5% | 6.129 |
| Bond-aware graph network | 0.708 | 0.886 | 0.844 | 93.7% | 3.506 |

Descriptor ridge improved test MAE by 0.640 log units over the fingerprint forest in this run. The graph model improved it by another 0.195 log units. Full-precision metrics, sample counts, software versions and split checks are in the two machine-readable reports. Running training also generates one row per held-out compound and model predictions for error analysis. [Classical report](../reports/classical.json) · [Graph report](../reports/graph.json)

## Calibration and applicability

For each fitted regressor, order the calibration residuals by absolute size. With 112 calibration observations and alpha 0.10, the interval half-width is the 102nd smallest residual, using the finite-sample rank `ceil((n + 1) * (1 - alpha))`. An input with prediction $p$ receives the symmetric interval from $p-q$ to $p+q$. The width is constant within a model. The nominal coverage interpretation assumes exchangeability with calibration examples. Holding out scaffold groups can break this assumption. Empirical coverage and width describe this test set only. The calculation does not estimate a probability for any individual comparison or a calibrated interval for the difference between two predictions. [Angelopoulos and Bates](https://arxiv.org/abs/2107.07511)

For applicability, find the closest *other* training structure to each training compound. The fifth percentile of these nearest-neighbour similarities is 0.286. For a query, a maximum training Tanimoto below that value flags weak representation by this fingerprint. In the test set, 81 compounds met the threshold and 30 fell below it. Ridge MAE was 0.957 and 0.754 in these groups respectively, demonstrating that the flag alone cannot rank errors reliably. At inference an identical training entry can yield similarity 1.0, so the comparison exposes exact benchmark partition membership separately.

A model may output a physically implausible solubility for an individual structure. Intervals can span several orders of magnitude. Predictions, descriptor estimates and a cited measured result each answer different questions. Scientific validation would need independent measurements with comparable conditions.
