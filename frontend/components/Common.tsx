import { useEffect, useRef, useState } from "react";
import { ArrowUpRight, Check, ChevronDown, Search } from "lucide-react";
import type { Entry, Paper } from "./data";

export function External({
  url,
  children,
}: {
  url: string;
  children: React.ReactNode;
}) {
  return (
    <a
      className="external"
      href={url}
      target="_blank"
      rel="noopener noreferrer"
    >
      {children}
      <ArrowUpRight size={13} aria-hidden="true" />
    </a>
  );
}
export function Status({
  error,
  retry,
  message = "Loading research data…",
}: {
  error?: string;
  retry?: () => void;
  message?: string;
}) {
  return (
    <div className="status" role={error ? "alert" : "status"}>
      {error ? (
        <>
          <strong>Data unavailable.</strong> {error}{" "}
          {retry && <button onClick={retry}>Retry</button>}
        </>
      ) : (
        <>
          <span className="loading-dot" />
          {message}
        </>
      )}
    </div>
  );
}
export function Chooser({
  entries,
  id,
  label,
  onSelect,
}: {
  entries: Entry[];
  id: string;
  label: string;
  onSelect: (s: string) => void;
}) {
  const [open, setOpen] = useState(false),
    [query, setQuery] = useState("");
  const root = useRef<HTMLDivElement>(null),
    trigger = useRef<HTMLButtonElement>(null),
    input = useRef<HTMLInputElement>(null);
  const entry = entries.find((x) => x.id === id);
  useEffect(() => {
    if (!open) return;
    input.current?.focus();
    const outside = (e: PointerEvent) => {
      if (!root.current?.contains(e.target as Node)) setOpen(false);
    };
    const key = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        setOpen(false);
        trigger.current?.focus();
      }
    };
    document.addEventListener("pointerdown", outside);
    document.addEventListener("keydown", key);
    return () => {
      document.removeEventListener("pointerdown", outside);
      document.removeEventListener("keydown", key);
    };
  }, [open]);
  const filtered = entries.filter((x) =>
    (x.name + " " + x.pubchem_cid + " " + x.smiles)
      .toLowerCase()
      .includes(query.trim().toLowerCase()),
  );
  return (
    <div className="chooser" ref={root}>
      <button
        ref={trigger}
        className="chooser-trigger"
        aria-expanded={open}
        aria-label={label + ", " + (entry?.name ?? id)}
        onClick={() => {
          setOpen(!open);
          setQuery("");
        }}
      >
        {entry?.name ?? id}
        <ChevronDown size={19} strokeWidth={1.6} />
      </button>
      {open && (
        <div className="chooser-pop">
          <label className="search-field">
            <Search size={16} />
            <input
              ref={input}
              aria-label="Search molecules by name, CID or SMILES"
              placeholder="Name, CID or SMILES"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
          </label>
          <div className="chooser-list">
            {filtered.map((x) => (
              <button
                key={x.id}
                onClick={() => {
                  onSelect(x.id);
                  setOpen(false);
                  trigger.current?.focus();
                }}
              >
                <span>
                  {x.name}
                  <small>PubChem {x.pubchem_cid}</small>
                </span>
                {x.id === id && <Check size={16} />}
              </button>
            ))}
            {!filtered.length && <p>No matching molecules.</p>}
          </div>
        </div>
      )}
    </div>
  );
}
export function Papers({ items }: { items: Paper[] }) {
  return (
    <div className="papers">
      {items.map((p, i) => (
        <article key={p.id + "-" + i}>
          <span className="source-id">
            {p.id}
            {p.origin ? " · " + p.origin : ""}
            {p.kind ? " · " + p.kind : ""}
          </span>
          <h4>
            <External url={p.url}>{p.title}</External>
          </h4>
          {p.text && <p>{p.text}</p>}
        </article>
      ))}
    </div>
  );
}
