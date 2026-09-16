"use client";

import { useState } from "react";
import {
  ArrowDownUp,
  ArrowRight,
  ArrowUpRight,
  BookOpen,
  ChartNoAxesColumnIncreasing,
  ChevronDown,
  CirclePlay,
  GitCompareArrows,
  Layers3,
  Network,
} from "lucide-react";
import { Status } from "./Common";
import {
  modelLabels,
  useJson,
  type Entry,
  type ModelReport,
  type Neighbors,
} from "./data";
import "./overview.css";

const tools = [
  {
    id: "compare",
    title: "Compare molecules",
    description: "Inspect structures and solubility side by side.",
    action: "Compare",
    icon: GitCompareArrows,
    color: "violet",
  },
  {
    id: "similarity",
    title: "Structural similarity",
    description: "Find close neighbors by molecular fingerprint.",
    action: "Find neighbors",
    icon: Network,
    color: "mint",
  },
  {
    id: "evidence",
    title: "Evidence library",
    description: "Explore research papers and protein structures.",
    action: "View evidence",
    icon: BookOpen,
    color: "amber",
  },
  {
    id: "models",
    title: "Model evaluation",
    description: "Review prediction errors on held-out molecules.",
    action: "View models",
    icon: ChartNoAxesColumnIncreasing,
    color: "blue",
  },
] as const;

const partitions = [
  { id: "train", label: "Training", color: "#7155e8" },
  { id: "validation", label: "Validation", color: "#5288ed" },
  { id: "calibration", label: "Calibration", color: "#31b794" },
  { id: "test", label: "Test", color: "#efa43f" },
] as const;

type OverviewProps = {
  catalog: ReturnType<typeof useJson<{ molecules: Entry[] }>>;
  onNavigate: (view: (typeof tools)[number]["id"]) => void;
  onCompare: (a: string, b: string) => void;
};

function BenchmarkChart({ counts }: Pick<ModelReport, "counts">) {
  const total = partitions.reduce((sum, part) => sum + counts[part.id], 0);
  let angle = 0;
  const gradient = partitions.map(({ id, color }) => {
    const start = angle;
    angle += (counts[id] / total) * 360;
    return `${color} ${start}deg ${angle - 0.8}deg, white ${angle - 0.8}deg ${angle}deg`;
  });
  return (
    <div className="ov-split">
      <div
        className="ov-donut"
        style={{ background: `conic-gradient(${gradient.join(",")})` }}
        aria-hidden="true"
      >
        <div>
          <strong>{total.toLocaleString("en-US")}</strong>
          <span>molecules</span>
        </div>
      </div>
      <ul className="ov-key" aria-label={`${total} molecules in the benchmark`}>
        {partitions.map(({ id, label, color }) => (
          <li key={id}>
            <i style={{ background: color }} aria-hidden="true" />
            <span>{label}</span>
            <strong>{counts[id]}</strong>
            <small>{((counts[id] / total) * 100).toFixed(1)}%</small>
          </li>
        ))}
      </ul>
    </div>
  );
}

export default function Overview({
  onNavigate,
  onCompare,
  catalog,
}: OverviewProps) {
  const report = useJson<ModelReport>("/api/models");
  const neighbors = useJson<Neighbors>("/api/similarity/caffeine");
  const [showAll, setShowAll] = useState(false);
  const [metric, setMetric] = useState<"mae" | "rmse">("mae");
  const entries = catalog.data?.molecules ?? [];
  const ranked = [...(report.data?.models ?? [])].sort(
    (a, b) => a[metric] - b[metric],
  );
  const largestError = Math.max(...ranked.map((row) => row[metric]), 0.001);

  return (
    <div className="ov-workspace">
      <section className="ov-launchers" aria-label="Explore BioChem Atlas">
        <article className="ov-featured">
          <div className="ov-featured-content">
            <span className="ov-featured-label">
              <i aria-hidden="true" />
              Featured comparison
            </span>
            <h2>
              Molecular <br />
              explorer
            </h2>
            <p>
              Explore the structural differences between caffeine and
              theobromine.
            </p>
            <button
              type="button"
              onClick={() => onCompare("caffeine", "theobromine")}
            >
              <CirclePlay size={16} /> Open comparison
            </button>
          </div>
        </article>
        {tools.map(({ id, title, description, action, icon: Icon, color }) => (
          <button
            key={id}
            type="button"
            className={`ov-tool ov-${color}`}
            onClick={() => onNavigate(id)}
          >
            <span className="ov-tool-icon">
              <Icon size={23} strokeWidth={1.8} aria-hidden="true" />
            </span>
            <strong>{title}</strong>
            <span className="ov-tool-desc">{description}</span>
            <span className="ov-tool-action">
              {action}
              <ArrowRight size={13} aria-hidden="true" />
            </span>
          </button>
        ))}
      </section>
      <div className="ov-panels">
        <section className="ov-panel">
          <div className="ov-panel-heading">
            <div>
              <h2>Compound library</h2>
              <p>Curated molecules from PubChem</p>
            </div>
            {entries.length > 5 && (
              <button
                type="button"
                className="ov-small-btn"
                aria-expanded={showAll}
                aria-controls="ov-compounds"
                onClick={() => setShowAll(!showAll)}
              >
                {showAll ? "Show fewer" : `View all ${entries.length}`}{" "}
                <ChevronDown
                  size={13}
                  className={showAll ? "ov-flipped" : ""}
                />
              </button>
            )}
          </div>
          {!catalog.data ? (
            <Status error={catalog.error} retry={catalog.retry} />
          ) : (
            <table id="ov-compounds" className="ov-library">
              <thead>
                <tr>
                  <th scope="col">Compound</th>
                  <th scope="col">PubChem CID</th>
                  <th scope="col">
                    <span className="ov-sr">Open comparison</span>
                  </th>
                </tr>
              </thead>
              <tbody>
                {(showAll ? entries : entries.slice(0, 5)).map((molecule) => {
                  const peer =
                    molecule.id === "caffeine" ? "theobromine" : "caffeine";
                  return (
                    <tr key={molecule.id}>
                      <th scope="row">
                        <span className="ov-compound">
                          <img
                            alt=""
                            src={`/api/structures/molecule/${encodeURIComponent(molecule.id)}.svg`}
                          />
                          {molecule.name}
                        </span>
                      </th>
                      <td>
                        <a
                          href={molecule.source_url}
                          target="_blank"
                          rel="noreferrer"
                          aria-label={`PubChem record ${molecule.pubchem_cid} for ${molecule.name}`}
                        >
                          {molecule.pubchem_cid}
                          <ArrowUpRight size={10} aria-hidden="true" />
                        </a>
                      </td>
                      <td>
                        <button
                          type="button"
                          className="ov-row-action"
                          onClick={() => onCompare(molecule.id, peer)}
                          aria-label={`Compare ${molecule.name} with ${peer}`}
                        >
                          <ArrowRight size={15} />
                        </button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          )}
        </section>
        <section className="ov-panel ov-benchmark">
          <div className="ov-panel-heading">
            <div>
              <h2>Benchmark overview</h2>
              <p>ESOL dataset by evaluation partition</p>
            </div>
            <Layers3 className="ov-panel-icon" size={19} aria-hidden="true" />
          </div>
          {report.data ? (
            <>
              <BenchmarkChart counts={report.data.counts} />
              <div className="ov-panel-foot">
                <span>Split by scaffold and fingerprint</span>
                <button onClick={() => onNavigate("models")} type="button">
                  View details <ArrowRight size={12} />
                </button>
              </div>
            </>
          ) : (
            <Status error={report.error} retry={report.retry} />
          )}
        </section>
        <section className="ov-panel">
          <div className="ov-panel-heading">
            <div>
              <h2>Model performance</h2>
              <p>
                {metric === "mae"
                  ? "Mean absolute error"
                  : "Root mean squared error"}{" "}
                on held-out molecules · logS
              </p>
            </div>
            <div
              className="ov-metric-control"
              role="group"
              aria-label="Error metric"
            >
              {(["mae", "rmse"] as const).map((m) => (
                <button
                  key={m}
                  aria-pressed={metric === m}
                  type="button"
                  onClick={() => setMetric(m)}
                >
                  {m.toUpperCase()}
                </button>
              ))}
            </div>
          </div>
          {report.data ? (
            <ol className="ov-bars">
              {ranked.map((row) => (
                <li key={row.id}>
                  <span>{modelLabels[row.id] ?? row.label}</span>
                  <div className="ov-bar-track" aria-hidden="true">
                    <i
                      style={{
                        width: `${(row[metric] / largestError) * 100}%`,
                      }}
                    />
                  </div>
                  <strong>{row[metric].toFixed(3)}</strong>
                </li>
              ))}
            </ol>
          ) : (
            <Status error={report.error} retry={report.retry} />
          )}
        </section>
        <section className="ov-panel">
          <div className="ov-panel-heading">
            <div>
              <h2>Closest to caffeine</h2>
              <p>Catalog neighbors by fingerprint similarity</p>
            </div>
            <ArrowDownUp
              className="ov-panel-icon"
              size={18}
              aria-hidden="true"
            />
          </div>
          {neighbors.data ? (
            <ol className="ov-neighbors">
              {neighbors.data.neighbors.slice(0, 3).map((row) => (
                <li key={row.id}>
                  <button
                    type="button"
                    onClick={() => onCompare("caffeine", row.id)}
                    aria-label={`Compare caffeine with ${row.name}, similarity ${row.similarity.toFixed(3)}`}
                  >
                    <Network size={17} aria-hidden="true" />
                    <span>{row.name}</span>
                    <strong>{row.similarity.toFixed(3)}</strong>
                    <ArrowUpRight size={13} aria-hidden="true" />
                  </button>
                </li>
              ))}
            </ol>
          ) : (
            <Status error={neighbors.error} retry={neighbors.retry} />
          )}
        </section>
      </div>
    </div>
  );
}
