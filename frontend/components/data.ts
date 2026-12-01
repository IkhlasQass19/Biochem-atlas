import { useEffect, useState } from "react";
export type Entry = {
  id: string;
  name: string;
  smiles: string;
  pubchem_cid: number;
  source_url: string;
};
export type Estimate = { value: number; lower: number; upper: number };
export type Molecule = Entry & {
  descriptors: Record<string, number>;
  svg_url: string;
  sdf_url: string;
  predictions: {
    models: Record<string, Estimate>;
    nearest_train_tanimoto: number;
    domain_threshold: number;
    in_domain: boolean;
    benchmark_partition: string;
    interval_level: number;
  };
};
export type Paper = {
  id: string;
  title: string;
  text: string;
  url: string;
  origin?: string;
  kind?: string;
  license?: string;
};
export type Compared = {
  left: Molecule;
  right: Molecule;
  descriptors: {
    key: string;
    label: string;
    unit: string;
    left: number;
    right: number;
    delta: number;
  }[];
  similarity: number;
  notes: string[];
  citations: { title: string; url: string; kind: string }[];
  evidence: Paper[];
  prediction_notes: string[];
  evidence_warnings?: string[];
};
export type Metric = {
  id: string;
  label: string;
  mae: number;
  rmse: number;
  r2: number;
  coverage: number;
  mean_width: number;
};
export type ModelReport = {
  models: Metric[];
  counts: Record<string, number>;
  nominal_coverage: number;
  notes: string[];
  max_train_test_similarity: number;
};
export type Protein = {
  id: string;
  name: string;
  organism: string;
  accession: string;
  pdb_id: string;
  method: string;
  relationship: string;
  uniprot_url: string;
  pdb_url: string;
  structure_url: string;
  evidence_url: string;
};
export type Answer = {
  answer: string;
  citations: Paper[];
  uncertainty: string;
  mode: string;
  warnings?: string[];
};
export type Neighbors = {
  query: string;
  neighbors: {
    id: string;
    name: string;
    similarity: number;
    svg_url: string;
  }[];
  metric: string;
  limitation: string;
};

export function useJson<T>(url: string | null) {
  const [state, setState] = useState<{
    url: string;
    data?: T;
    error?: string;
  } | null>(null);
  const [retryId, setRetry] = useState(0);
  useEffect(() => {
    if (!url) return;
    const controller = new AbortController();
    setState({ url });
    fetch(url, { signal: controller.signal })
      .then(async (res) => {
        if (!res.ok) throw new Error("Request failed (" + res.status + ").");
        return res.json() as Promise<T>;
      })
      .then((data) => {
        if (!controller.signal.aborted) setState({ url, data });
      })
      .catch((e) => {
        if (!controller.signal.aborted)
          setState({ url, error: e.message ?? "Could not load this view." });
      });
    return () => controller.abort();
  }, [url, retryId]);
  return {
    ...(state?.url === url ? state : {}),
    retry: () => setRetry((x) => x + 1),
  };
}
export const modelLabels: Record<string, string> = {
  graph_gnn: "Graph neural network",
  descriptor_ridge: "Descriptor ridge",
  fingerprint_rf: "Fingerprint forest",
  train_mean: "Training mean",
};
export const fmt = (n: number, digits = 2) =>
  Number.isFinite(n) ? n.toFixed(digits).replace(/^-/, "−") : "Unknown";
