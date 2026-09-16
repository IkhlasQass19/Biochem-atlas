import { useEffect, useRef, useState } from "react";
import {
  ArrowRight,
  BookOpen,
  Check,
  Database,
  FlaskConical,
  Network,
  Search,
  Send,
} from "lucide-react";
import { Chooser, External, Papers, Status } from "./Common";
import {
  fmt,
  modelLabels,
  useJson,
  type Answer,
  type Entry,
  type ModelReport,
  type Neighbors,
  type Paper,
  type Protein,
} from "./data";
import { Viewer } from "./Viewer";

export function Neighborhood({
  entries,
  start,
  compare,
}: {
  entries: Entry[];
  start: string;
  compare: (a: string, b: string) => void;
}) {
  const [id, setId] = useState(start);
  const { data, error, retry } = useJson<Neighbors>(
    "/api/similarity/" + encodeURIComponent(id),
  );
  return (
    <section className="paper block">
      <div className="section-top">
        <div>
          <p className="plate-label">
            <i />
            Reference compound
          </p>
          <Chooser
            entries={entries}
            id={id}
            label="Select neighborhood reference"
            onSelect={setId}
          />
        </div>
        <Network size={30} strokeWidth={1.4} className="teal" />
      </div>
      {!data ? (
        <Status error={error} retry={retry} />
      ) : (
        <>
          <div className="list-title">
            <h2>Nearest structures</h2>
            <span>{data.neighbors.length} neighbors</span>
          </div>
          <p className="subtext">
            {data.metric}. A longer bar indicates more shared fingerprint bits.
          </p>
          <div className="neighbor-list">
            {data.neighbors.map((n) => (
              <button
                className="neighbor"
                key={n.id}
                onClick={() => compare(id, n.id)}
                aria-label={"Compare with " + n.name}
              >
                <img src={n.svg_url} alt="" loading="lazy" />
                <span>{n.name}</span>
                <div className="bar-track">
                  <i style={{ width: 100 * n.similarity + "%" }} />
                </div>
                <strong>{fmt(n.similarity, 3)}</strong>
                <ArrowRight size={16} />
              </button>
            ))}
          </div>
          <p className="fineprint">{data.limitation}</p>
        </>
      )}
    </section>
  );
}

export function Evaluation() {
  const { data, error, retry } = useJson<ModelReport>("/api/models");
  if (!data) return <Status error={error} retry={retry} />;
  const max = Math.max(...data.models.map((m) => m.rmse));
  return (
    <>
      <div className="split-stats">
        {Object.entries(data.counts).map(([name, n]) => (
          <div key={name}>
            <span>{name}</span>
            <strong>{n}</strong>
            <small>molecules</small>
          </div>
        ))}
      </div>
      <section className="paper block">
        <div className="section-title">
          <span className="section-icon">
            <FlaskConical size={18} />
          </span>
          <h2>Held-out model performance</h2>
        </div>
        <p className="subtext">
          Each model uses the same scaffold- and similarity-grouped ESOL split.
          MAE and RMSE use log₁₀(mol/L). Smaller errors indicate closer
          agreement with the held-out labels.
        </p>
        <div className="metric-bars">
          {data.models.map((m) => (
            <div key={m.id}>
              <span>{modelLabels[m.id] ?? m.label}</span>
              <div className="bar-track">
                <i style={{ width: (100 * m.rmse) / max + "%" }} />
              </div>
              <strong>{fmt(m.rmse, 3)}</strong>
            </div>
          ))}
          <small>Root mean squared error</small>
        </div>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Model</th>
                <th>MAE</th>
                <th>RMSE</th>
                <th>R²</th>
                <th>Interval coverage</th>
                <th>Mean width</th>
              </tr>
            </thead>
            <tbody>
              {data.models.map((m) => (
                <tr key={m.id}>
                  <th>{modelLabels[m.id] ?? m.label}</th>
                  <td>{fmt(m.mae, 3)}</td>
                  <td>{fmt(m.rmse, 3)}</td>
                  <td>{fmt(m.r2, 3)}</td>
                  <td>{fmt(100 * m.coverage, 1)}%</td>
                  <td>{fmt(m.mean_width, 3)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <div className="method-note">
          <h3>Calibration and split audit</h3>
          <p>
            Nominal coverage {Math.round(100 * data.nominal_coverage)}%. Largest
            training–test fingerprint similarity{" "}
            {fmt(data.max_train_test_similarity, 3)}.
          </p>
          {data.notes.map((n) => (
            <p key={n}>{n}</p>
          ))}
        </div>
      </section>
    </>
  );
}

type ProteinEntry = Protein & {
  ligand_code?: string;
  chain_id?: string;
  ligand_residue?: number;
  resolution_angstrom?: number;
  construct_note?: string;
  evidence_type?: string;
};
function ProteinPanel({ id }: { id: string }) {
  const { data, error, retry } = useJson<{
    records: ProteinEntry[];
    note: string;
  }>("/api/proteins/" + encodeURIComponent(id));
  const [show, setShow] = useState<string | null>(null);
  if (!data) return <Status error={error} retry={retry} />;
  return (
    <>
      <p className="subtext">{data.note}</p>
      {data.records.length === 0 && (
        <p className="empty">
          No curated structural relationship for this compound.
        </p>
      )}
      {data.records.map((r) => (
        <article className="protein" key={r.id}>
          <span className="source-id">
            PDB {r.pdb_id} · {r.accession}
          </span>
          <h3>{r.name}</h3>
          <p>
            {r.organism} · {r.method}{" "}
            {r.resolution_angstrom ? "· " + r.resolution_angstrom + " Å" : ""}
          </p>
          <p>{r.relationship}</p>
          {r.construct_note && <p className="fineprint">{r.construct_note}</p>}
          <div className="source-links">
            <External url={r.uniprot_url}>UniProt record</External>
            <External url={r.pdb_url}>PDB entry</External>
            <External url={r.evidence_url}>Primary evidence</External>
          </div>
          <button
            className="quiet"
            aria-expanded={show === r.id}
            onClick={() => setShow(show === r.id ? null : r.id)}
          >
            {show === r.id ? "Close 3D structure" : "View 3D structure"}{" "}
            <Network size={15} />
          </button>
          {show === r.id && (
            <>
              <div className="protein-view">
                <Viewer
                  url={r.structure_url}
                  format="pdb"
                  ligand={{
                    ...(r.chain_id ? { chain: r.chain_id } : {}),
                    ...(r.ligand_code ? { resn: r.ligand_code } : {}),
                    ...(r.ligand_residue ? { resi: r.ligand_residue } : {}),
                  }}
                />
              </div>
              <p className="fineprint">
                Teal cartoon shows the protein. Orange sticks show the selected
                ligand. Drag to rotate.
              </p>
            </>
          )}
        </article>
      ))}
    </>
  );
}
export function Evidence({
  entries,
  left,
  right,
}: {
  entries: Entry[];
  left: string;
  right: string;
}) {
  const [proteinId, setProteinId] = useState(left),
    [query, setQuery] = useState(""),
    [live, setLive] = useState(false);
  const [submitted, setSubmitted] = useState({ q: "", live: false });
  const params = new URLSearchParams({
    left,
    right,
    q: submitted.q,
    live: String(submitted.live),
  });
  const papers = useJson<{
    items: Paper[];
    status: string;
    warnings?: string[];
    mode?: string;
  }>("/api/literature?" + params);
  const [question, setQuestion] = useState(
      "Compare predicted solubility and its experimental context.",
    ),
    [answer, setAnswer] = useState<Answer | null>(null),
    [error, setError] = useState(""),
    [pending, setPending] = useState(false);
  const abort = useRef<AbortController | null>(null);
  useEffect(() => () => abort.current?.abort(), []);
  async function ask(e: React.FormEvent) {
    e.preventDefault();
    if (!question.trim() || pending) return;
    const controller = new AbortController();
    abort.current = controller;
    setPending(true);
    setError("");
    setAnswer(null);
    try {
      const res = await fetch("/api/ask", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          question: question.trim(),
          molecule_ids: [left, right],
        }),
        signal: controller.signal,
      });
      if (!res.ok) throw Error("Request failed (" + res.status + ").");
      setAnswer(await res.json());
    } catch (e) {
      if (!controller.signal.aborted)
        setError(
          e instanceof Error ? e.message : "Evidence request unavailable.",
        );
    } finally {
      if (!controller.signal.aborted) setPending(false);
    }
  }
  return (
    <div className="research-grid">
      <div>
        <section className="paper block">
          <div className="section-title">
            <span className="section-icon">
              <BookOpen size={18} />
            </span>
            <h2>Scientific literature</h2>
          </div>
          <p className="subtext">
            Search sources for {entries.find((x) => x.id === left)?.name} and{" "}
            {entries.find((x) => x.id === right)?.name}.
          </p>
          <form
            className="query-form"
            onSubmit={(e) => {
              e.preventDefault();
              setSubmitted({ q: query.trim(), live });
            }}
          >
            <label className="search-field">
              <Search size={17} />
              <input
                aria-label="Literature search"
                maxLength={160}
                placeholder="Filter by topic or source"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
              />
            </label>
            <button className="primary">Search</button>
            <label className="check">
              <input
                type="checkbox"
                checked={live}
                onChange={(e) => setLive(e.target.checked)}
              />{" "}
              Include live Europe PMC results
            </label>
          </form>
          {!papers.data ? (
            <Status error={papers.error} retry={papers.retry} />
          ) : (
            <>
              <p className="fineprint" role="status">
                {papers.data.items.length} sources returned ·{" "}
                {papers.data.mode === "pgvector"
                  ? "pgvector search"
                  : "local vector search"}
              </p>
              {papers.data.warnings?.map((s) => (
                <p key={s} className="fineprint">
                  {s}
                </p>
              ))}
              {papers.data.items.length ? (
                <Papers items={papers.data.items} />
              ) : (
                <p className="empty">No matching papers in this search.</p>
              )}
            </>
          )}
        </section>
        <section className="paper block">
          <div className="section-title">
            <span className="section-icon">
              <Database size={18} />
            </span>
            <h2>Ask the evidence</h2>
          </div>
          <form onSubmit={ask} className="ask-form">
            <label htmlFor="question">
              Research question about this compound pair
            </label>
            <textarea
              id="question"
              required
              minLength={3}
              maxLength={320}
              placeholder="Compare predicted solubility and its experimental context."
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
            />
            <button
              disabled={pending || question.trim().length < 3}
              className="primary"
            >
              {pending ? "Retrieving…" : "Retrieve answer"}
              <Send size={14} />
            </button>
          </form>
          {error && (
            <p className="status" role="alert">
              {error}
            </p>
          )}
          {answer && (
            <div className="answer" aria-live="polite">
              <p className="plate-label">
                <Check size={13} />
                {answer.mode === "llm-selection"
                  ? "Model-selected evidence"
                  : "Extracted evidence"}
              </p>
              {answer.warnings?.map((s) => (
                <p key={s} className="fineprint">
                  {s}
                </p>
              ))}
              <p className="preserve">{answer.answer}</p>
              <p className="fineprint">{answer.uncertainty}</p>
              <Papers items={answer.citations} />
            </div>
          )}
        </section>
      </div>
      <aside className="paper block protein-panel">
        <div className="section-title">
          <span className="section-icon">
            <Network size={18} />
          </span>
          <h2>Protein records</h2>
        </div>
        <label htmlFor="protein-select" className="control-label">
          Compound
        </label>
        <select
          id="protein-select"
          value={proteinId}
          onChange={(e) => setProteinId(e.target.value)}
        >
          {entries.map((m) => (
            <option key={m.id} value={m.id}>
              {m.name}
            </option>
          ))}
        </select>
        <ProteinPanel key={proteinId} id={proteinId} />
      </aside>
    </div>
  );
}
