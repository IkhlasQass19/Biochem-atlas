# 2027 roadmap

## BioChem Atlas · September–October 2027

The published graph model reached 0.708 MAE on 111 held-out ESOL compounds, with 93.7% empirical coverage for nominal 90% intervals. The benchmark uses a single grouped split and already audits structural similarity across partitions. Test whether the model ranking and uncertainty hold across different held-out chemical families. [Modeling and split design](https://github.com/IkhlasQass19/Biochem-atlas/blob/main/docs/modeling.md)

- **September.** Reproduce the existing CPU result, then define three additional seeded group-preserving splits. Verify separation for each split and compare all four models with the same preprocessing, partitions and scoring. Track MAE, interval coverage and interval width by similarity band, including sample counts.
- **October.** Compare the existing constant-width intervals with one locally scaled interval method using separate calibration data. Add an evaluation panel that shows each split, similarity band and uncertainty trade-off. Export a provenance manifest with dataset checksum, split seed and model configuration.
- **Release gate.** A CPU command regenerates the benchmark tables from pinned inputs. The dashboard links displayed numbers to the relevant split and report, and the report shows how results vary across splits.

[Full 2027 portfolio calendar](https://github.com/IkhlasQass19/IkhlasQass19/blob/main/ROADMAP.md)

After the release, review issues, CI failures, and dependency updates monthly. Re-run the demo or benchmark smoke test each quarter.
