"""Render the paired holdout comparison. Optional dependency: matplotlib 3.10."""
import argparse
import csv
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / 'reports'


def read_csv(path):
    rows = {}
    with path.open(newline='', encoding='utf-8') as stream:
        for row in csv.DictReader(stream):
            key = row['smiles']
            if key in rows:
                raise ValueError(f'Duplicate structure in {path}: {key}')
            rows[key] = row
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reports', type=Path, default=REPORTS)
    args = parser.parse_args()

    baseline = read_csv(args.reports / 'test_predictions.csv')
    graph = read_csv(args.reports / 'graph_test_predictions.csv')
    if baseline.keys() != graph.keys():
        raise ValueError('The held-out structures must match')
    reports = [json.loads((args.reports / f'{name}.json').read_text(encoding='utf-8')) for name in ['classical', 'graph']]
    if reports[0]['split_sha256'] != reports[1]['split_sha256']:
        raise ValueError('The evaluation split hashes must match')
    y = np.array([float(row['target']) for row in baseline.values()])
    np.testing.assert_allclose(y, [float(graph[key]['target']) for key in baseline])
    columns = [('Descriptor ridge', baseline, 'descriptor_ridge'), ('Fingerprint forest', baseline, 'fingerprint_rf'),
               ('Graph network', graph, 'prediction')]
    estimates = [np.array([float(data[k][field]) for k in baseline]) for _, data, field in columns]
    lo, hi = np.floor(min(y.min(), *(p.min() for p in estimates))) - .1, np.ceil(max(y.max(), *(p.max() for p in estimates))) + .1
    fig, axes = plt.subplots(1, 3, figsize=(9.6, 3.65), sharex=True, sharey=True)
    for ax, (label, _, _), p, color in zip(axes, columns, estimates, ['#56778d', '#aa6840', '#127463']):
        ax.set_axisbelow(True)
        ax.grid(color='#e5e8e5', linewidth=.7)
        ax.plot([lo, hi], [lo, hi], linestyle='--', linewidth=1, color='#62675f')
        ax.scatter(y, p, s=17, alpha=.66, facecolors=color, edgecolors='white', linewidths=.3)
        ax.set(xlim=(lo, hi), ylim=(lo, hi), aspect='equal', xlabel='Measured logS')
        ax.set_title(f'{label}\nRMSE  {np.sqrt(np.mean((p-y)**2)):.3f}', fontsize=10, loc='left', color='#263c35')
        ax.spines[['top', 'right']].set_visible(False)
        ax.spines[['bottom', 'left']].set_color('#c5ccc5')
    axes[0].set_ylabel('Predicted logS')
    fig.suptitle(f'Aqueous solubility on {len(y)} held-out structures', x=.07, ha='left', fontsize=16, fontfamily='serif')
    seed = reports[0]['config']['seed']
    fig.text(.07, .02, f'ESOL · seed {seed} · both axes in log₁₀(mol/L) · dashed line indicates perfect prediction',
             fontsize=8, color='#454d48')
    fig.subplots_adjust(left=.07, right=.985, bottom=.19, top=.74, wspace=.18)
    fig.savefig(args.reports / 'heldout-comparison.png', dpi=175, facecolor='white')
    plt.close(fig)


if __name__ == '__main__':
    main()
