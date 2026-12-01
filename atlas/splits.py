"""Auditable grouping of parent structures into four chemically separated partitions."""
from collections import defaultdict
from itertools import combinations
import math
import random

import numpy as np
from rdkit import Chem, DataStructs
from rdkit.Chem.Scaffolds import MurckoScaffold

PARTITIONS = ("train", "validation", "calibration", "test")


def scaffold_key(smiles: str) -> str:
    mol = Chem.MolFromSmiles(smiles)
    scaffold = MurckoScaffold.MurckoScaffoldSmiles(mol=mol, includeChirality=False)
    # Acyclic compounds share the empty ring/linker framework.
    return scaffold or "[acyclic]"


class Components:
    def __init__(self, size):
        self.parents = list(range(size))

    def find(self, i):
        while i != self.parents[i]:
            self.parents[i] = self.parents[self.parents[i]]
            i = self.parents[i]
        return i

    def join(self, i, j):
        left, right = sorted((self.find(i), self.find(j)))
        self.parents[right] = left


def grouped_split(scaffolds, fingerprints, fractions, cutoff, seed):
    """Unite same-scaffold and high-Tanimoto pairs, then allocate whole components."""
    n = len(scaffolds)
    if n != len(fingerprints) or not 0 < cutoff <= 1:
        raise ValueError("Supply aligned inputs and a cutoff in (0, 1]")
    if set(fractions) != set(PARTITIONS) or any(v <= 0 for v in fractions.values()) or not math.isclose(sum(fractions.values()), 1.0):
        raise ValueError("Specify positive fractions for all four partitions summing to one")
    groups = Components(n)
    first = {}
    for i, scaffold in enumerate(scaffolds):
        groups.join(i, first.setdefault(scaffold, i))
        sims = DataStructs.BulkTanimotoSimilarity(fingerprints[i], fingerprints[:i])
        for j, value in enumerate(sims):
            if value >= cutoff:
                groups.join(i, j)

    components = defaultdict(list)
    for i in range(n):
        components[groups.find(i)].append(i)
    order = list(components)
    if len(order) < len(PARTITIONS):
        raise ValueError("Too few independent components for four partitions")
    random.Random(seed).shuffle(order)
    order.sort(key=lambda key: len(components[key]), reverse=True)
    counts = dict.fromkeys(PARTITIONS, 0)
    destinations = [""] * n
    for step, key in enumerate(order):
        empty = [part for part in PARTITIONS if counts[part] == 0]
        eligible = empty if len(order) - step == len(empty) else PARTITIONS
        destination = max(eligible, key=lambda part: n * fractions[part] - counts[part])
        for i in components[key]:
            destinations[i] = destination
        counts[destination] += len(components[key])
    return destinations, [groups.find(i) for i in range(n)]


def audit_pairs(scaffolds, fingerprints, assignments, cutoff):
    """Check every cross-partition pair; return maximum similarities by partition pair."""
    pairwise = {}
    for left, right in combinations(PARTITIONS, 2):
        left_ids = [i for i, part in enumerate(assignments) if part == left]
        right_ids = [i for i, part in enumerate(assignments) if part == right]
        if set(scaffolds[i] for i in left_ids).intersection(scaffolds[i] for i in right_ids):
            raise ValueError("Scaffold crosses partition boundary")
        refs = [fingerprints[i] for i in right_ids]
        maximum = max(max(DataStructs.BulkTanimotoSimilarity(fingerprints[i], refs)) for i in left_ids)
        if maximum >= cutoff:
            raise ValueError("Fingerprint leakage across partitions")
        pairwise[f"{left}/{right}"] = maximum
    return pairwise


def nearest_training(fingerprints, assignments):
    """Measure train novelty by withholding a training fingerprint from its own search."""
    indices = [i for i, part in enumerate(assignments) if part == "train"]
    if len(indices) < 2:
        raise ValueError("Need at least two training compounds for domain estimation")
    positions = {i: pos for pos, i in enumerate(indices)}
    reference = [fingerprints[i] for i in indices]
    nearest = []
    for i, fp in enumerate(fingerprints):
        sims = DataStructs.BulkTanimotoSimilarity(fp, reference)
        if i in positions:
            sims[positions[i]] = -1
        nearest.append(max(sims))
    return np.asarray(nearest)
