import {
  ArrowRight,
  ArrowUpRight,
  BookOpen,
  Database,
  GitCompareArrows,
  ScanLine,
  Waves,
} from "lucide-react";
import { Chooser, External, Papers } from "./Common";
import {
  fmt,
  modelLabels,
  type Compared,
  type Entry,
  type Molecule,
} from "./data";
import { Viewer } from "./Viewer";

function CompoundCard({
  molecule,
  entries,
  onSelect,
  side,
  mode,
}: {
  molecule: Molecule;
  entries: Entry[];
  side: "reference" | "comparator";
  onSelect: (id: string) => void;
  mode: "2D" | "3D";
}) {
  return (
    <section className={"compound " + side}>
      <div className="compound-heading">
        <div>
          <p className="plate-label">
            <i />
            {side === "reference"
              ? "Reference compound"
              : "Comparison compound"}
          </p>
          <Chooser
            entries={entries}
            id={molecule.id}
            label={"Select " + side + " molecule"}
            onSelect={onSelect}
          />
        </div>
        <a
          className="cid"
          href={molecule.source_url}
          target="_blank"
          rel="noopener noreferrer"
          aria-label={"PubChem CID " + molecule.pubchem_cid}
        >
          CID {molecule.pubchem_cid}
          <ArrowUpRight size={12} />
        </a>
      </div>
      <div className="plate">
        <span className="corner tl" />
        <span className="corner tr" />
        <span className="corner bl" />
        <span className="corner br" />
        {mode === "2D" ? (
          <img
            className="molecule-svg"
            src={molecule.svg_url}
            alt={"2D structure of " + molecule.name}
          />
        ) : (
          <Viewer url={molecule.sdf_url} format="sdf" />
        )}
      </div>
      <div className="plate-footer">
        <div>
          <span>Mol. weight</span>
          <strong>
            {fmt(molecule.descriptors.molecular_weight, 2)} <small>g/mol</small>
          </strong>
        </div>
        <div>
          <span>Estimated logP</span>
          <strong>{fmt(molecule.descriptors.logp, 2)}</strong>
        </div>
        <div>
          <span>H-bond donors</span>
          <strong>{molecule.descriptors.hbd}</strong>
        </div>
      </div>
    </section>
  );
}
function Domain({ m }: { m: Molecule }) {
  const p = m.predictions;
  return (
    <div className="domain">
      <div>
        <i className={"series-dot " + (p.in_domain ? "" : "warning")} />
        <strong>{m.name}</strong>
      </div>
      <p>
        {p.in_domain ? "Within" : "Outside"} similarity domain · nearest
        training Tanimoto {fmt(p.nearest_train_tanimoto)} (threshold{" "}
        {fmt(p.domain_threshold)}).
      </p>
      <p>
        {p.benchmark_partition === "absent"
          ? "Absent from the benchmark."
          : "Benchmark partition: " + p.benchmark_partition + "."}
      </p>
    </div>
  );
}
export function Comparison({
  result,
  entries,
  leftChange,
  rightChange,
  mode,
  onEvidence,
  onEvaluation,
}: {
  result: Compared;
  entries: Entry[];
  leftChange: (id: string) => void;
  rightChange: (id: string) => void;
  mode: "2D" | "3D";
  onEvidence: () => void;
  onEvaluation: () => void;
}) {
  const { left, right } = result;
  return (
    <>
      <div className="compound-grid">
        <CompoundCard
          molecule={left}
          entries={entries}
          onSelect={leftChange}
          side="reference"
          mode={mode}
        />
        <CompoundCard
          molecule={right}
          entries={entries}
          onSelect={rightChange}
          side="comparator"
          mode={mode}
        />
      </div>
      <div className="figure-caption">
        <ScanLine size={14} />
        {mode === "2D"
          ? "Amber marks atoms outside one common substructure. Implicit hydrogens are hidden."
          : "Generated conformers. Drag to rotate and scroll to zoom."}
      </div>
      <div className="summary-grid">
        <section className="paper descriptor-panel">
          <div className="section-title">
            <span className="section-icon">
              <GitCompareArrows size={18} />
            </span>
            <h2>Descriptor comparison</h2>
          </div>
          <p className="subtext">
            Calculated from the standardized structures with RDKit.
          </p>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Descriptor</th>
                  <th>{left.name}</th>
                  <th>{right.name}</th>
                  <th>
                    Δ <span className="delta-legend">(right − left)</span>
                  </th>
                </tr>
              </thead>
              <tbody>
                {result.descriptors.map((r) => (
                  <tr key={r.key}>
                    <th>
                      {r.label}
                      {r.unit &&
                        !["count", "dimensionless"].includes(r.unit) && (
                          <small>{r.unit}</small>
                        )}
                    </th>
                    <td>{fmt(r.left, /^hb[ad]$/.test(r.key) ? 0 : 2)}</td>
                    <td>{fmt(r.right, /^hb[ad]$/.test(r.key) ? 0 : 2)}</td>
                    <td className="delta">
                      {r.delta > 0 ? "+" : ""}
                      {fmt(r.delta, /^hb[ad]$/.test(r.key) ? 0 : 2)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
        <aside className="interpretation">
          <div className="section-title">
            <BookOpen size={19} />
            <h2>Comparison notes</h2>
          </div>
          <div className="sim-summary">
            <p>Fingerprint similarity</p>
            <strong>{fmt(result.similarity, 3)}</strong>
            <span>Tanimoto coefficient</span>
          </div>
          <p>
            {result.notes[0] ??
              "The coefficient measures overlap between the two bit fingerprints."}
          </p>
          {result.notes.slice(1).map((t) => (
            <p key={t}>{t}</p>
          ))}
          <button className="text-button" onClick={onEvidence}>
            Explore the evidence <ArrowRight size={15} />
          </button>
        </aside>
      </div>
      <section className="paper block">
        <div className="section-top">
          <div>
            <div className="section-title">
              <span className="section-icon">
                <Waves size={18} />
              </span>
              <h2>Predicted aqueous solubility</h2>
            </div>
            <p className="subtext">
              Model estimates in log₁₀(mol/L) with nominal{" "}
              {Math.round(left.predictions.interval_level * 100)}% prediction
              intervals.
            </p>
          </div>
          <button className="quiet" onClick={onEvaluation}>
            Model evaluation <ArrowRight size={14} />
          </button>
        </div>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Model</th>
                <th>{left.name}</th>
                <th>{right.name}</th>
              </tr>
            </thead>
            <tbody>
              {["graph_gnn", "descriptor_ridge", "fingerprint_rf", "train_mean"]
                .filter(
                  (id) =>
                    left.predictions.models[id] && right.predictions.models[id],
                )
                .map((id) => (
                  <tr key={id}>
                    <th>{modelLabels[id]}</th>
                    {[left, right].map((m, i) => {
                      const v = m.predictions.models[id];
                      return (
                        <td key={i}>
                          <b>{fmt(v.value)}</b>{" "}
                          <span className="range">
                            [{fmt(v.lower)}, {fmt(v.upper)}]
                          </span>
                        </td>
                      );
                    })}
                  </tr>
                ))}
            </tbody>
          </table>
        </div>
        <div className="domain-grid">
          <Domain m={left} />
          <Domain m={right} />
        </div>
        {result.prediction_notes.map((t) => (
          <p className="fineprint" key={t}>
            {t}
          </p>
        ))}
      </section>
      <section className="paper block">
        <div className="section-title">
          <span className="section-icon">
            <Database size={18} />
          </span>
          <h2>Sources for this comparison</h2>
        </div>
        {result.evidence_warnings?.map((s) => (
          <p key={s} className="fineprint">
            {s}
          </p>
        ))}
        {result.evidence.length > 0 && <Papers items={result.evidence} />}
        <div className="source-links">
          {result.citations.map((c) => (
            <External key={c.url + c.title} url={c.url}>
              {c.title}
            </External>
          ))}
        </div>
      </section>
    </>
  );
}
