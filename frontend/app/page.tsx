"use client";

import { useEffect, useRef, useState } from "react";
import {
  Activity,
  ArrowLeftRight,
  ArrowUpRight,
  Atom,
  BookOpen,
  Box,
  ChevronRight,
  CircleDot,
  FlaskConical,
  GitCompareArrows,
  LayoutDashboard,
  Network,
  ScanLine,
  Search,
  X,
} from "lucide-react";
import { Comparison } from "../components/Comparison";
import { Evidence, Evaluation, Neighborhood } from "../components/Research";
import { Status } from "../components/Common";
import Overview from "../components/Overview";
import { useJson, type Compared, type Entry } from "../components/data";

const views = [
  {
    id: "dashboard",
    name: "Dashboard",
    icon: LayoutDashboard,
    title: "Research dashboard",
    description:
      "Explore the molecular catalog and the models behind its solubility predictions.",
  },
  {
    id: "compare",
    name: "Comparison",
    icon: GitCompareArrows,
    title: "Comparison explorer",
    description:
      "Compare molecular structures, calculated properties, and predicted solubility.",
  },
  {
    id: "similarity",
    name: "Similarity",
    icon: Network,
    title: "Molecular neighborhood",
    description:
      "Find the closest structural neighbors for a molecule in the catalog.",
  },
  {
    id: "evidence",
    name: "Evidence & proteins",
    icon: BookOpen,
    title: "Evidence library",
    description:
      "Explore literature and experimental protein structures for the selected molecules.",
  },
  {
    id: "models",
    name: "Model evaluation",
    icon: Activity,
    title: "Model evaluation",
    description:
      "See how four solubility models perform on the held-out ESOL molecules.",
  },
] as const;
type View = (typeof views)[number]["id"];

export default function Page() {
  const [tab, setTab] = useState<View>("dashboard");
  const [left, setLeft] = useState("caffeine");
  const [right, setRight] = useState("theobromine");
  const [mode, setMode] = useState<"2D" | "3D">("2D");
  const [query, setQuery] = useState("");
  const searchDialog = useRef<HTMLDialogElement>(null);
  const searchButton = useRef<HTMLButtonElement>(null);
  const catalog = useJson<{ molecules: Entry[] }>("/api/catalog");
  const cmp = useJson<Compared>(
    tab === "compare"
      ? "/api/compare?" + new URLSearchParams({ left, right })
      : null,
  );
  const view = views.find((item) => item.id === tab)!;
  const entries = catalog.data?.molecules ?? [];
  const matches = entries.filter((entry) =>
    [entry.name, String(entry.pubchem_cid), entry.smiles].some((value) =>
      value.toLowerCase().includes(query.toLowerCase().trim()),
    ),
  );

  function navigate(next: View) {
    setTab(next);
    window.scrollTo({ top: 0, behavior: "instant" });
  }
  function compare(a: string, b: string) {
    setLeft(a);
    setRight(b);
    navigate("compare");
  }
  function openSearch() {
    if (searchDialog.current?.open) return;
    setQuery("");
    searchDialog.current?.showModal();
  }
  useEffect(() => {
    function shortcut(event: KeyboardEvent) {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        openSearch();
      }
    }
    window.addEventListener("keydown", shortcut);
    return () => window.removeEventListener("keydown", shortcut);
  }, []);
  function renderView() {
    if (tab === "dashboard")
      return (
        <Overview onNavigate={navigate} onCompare={compare} catalog={catalog} />
      );
    if (!catalog.data)
      return <Status error={catalog.error} retry={catalog.retry} />;
    switch (tab) {
      case "compare":
        if (!cmp.data) return <Status error={cmp.error} retry={cmp.retry} />;
        return (
          <Comparison
            result={cmp.data}
            entries={entries}
            mode={mode}
            leftChange={(id) =>
              id === right ? compare(right, left) : setLeft(id)
            }
            rightChange={(id) =>
              id === left ? compare(right, left) : setRight(id)
            }
            onEvidence={() => navigate("evidence")}
            onEvaluation={() => navigate("models")}
          />
        );
      case "similarity":
        return (
          <Neighborhood start={left} entries={entries} compare={compare} />
        );
      case "models":
        return <Evaluation />;
      case "evidence":
        return (
          <Evidence
            key={left + ":" + right}
            entries={entries}
            left={left}
            right={right}
          />
        );
    }
  }
  return (
    <div className="atlas-shell">
      <a className="skip" href="#main">
        Skip to workspace
      </a>
      <aside className="atlas-side">
        <button
          className="atlas-brand"
          onClick={() => navigate("dashboard")}
          aria-label="BioChem Atlas home"
        >
          <span className="atlas-mark">
            <Atom size={26} strokeWidth={1.7} />
          </span>
          <span>
            BioChem <b>Atlas</b>
          </span>
        </button>
        <nav aria-label="Research workspace" className="atlas-nav">
          {views.map((item, i) => (
            <div key={item.id} className="atlas-nav-item">
              {(i === 0 || i === 1 || i === 4) && (
                <span className="atlas-nav-label">
                  {i === 0
                    ? "Workspace"
                    : i === 1
                      ? "Molecular research"
                      : "Benchmark"}
                </span>
              )}
              <button
                onClick={() => navigate(item.id)}
                aria-current={tab === item.id ? "page" : undefined}
              >
                <item.icon size={17} strokeWidth={1.7} />
                {item.name}
              </button>
            </div>
          ))}
        </nav>
        <div className="atlas-side-bottom">
          <FlaskConical size={19} />
          <span>
            BioChem Atlas AI<small>Research workspace</small>
          </span>
        </div>
      </aside>
      <div className="atlas-work">
        <header className="atlas-topbar">
          <div className="atlas-crumb">
            <LayoutDashboard size={15} />
            <span>Workspace</span>
            <ChevronRight size={13} />
            <strong>{view.name}</strong>
          </div>
          <button
            ref={searchButton}
            className="atlas-search-button"
            onClick={openSearch}
            aria-haspopup="dialog"
          >
            <Search size={15} />
            <span>Find a molecule</span>
            <kbd>⌘ / Ctrl K</kbd>
          </button>
        </header>
        <main className="atlas-main" id="main">
          <header className="atlas-page-head">
            <div>
              <h1>{view.title}</h1>
              <p>{view.description}</p>
            </div>
            {tab === "dashboard" && catalog.data && (
              <span className="atlas-catalog-count">
                <CircleDot size={14} />
                {entries.length} catalog molecules
              </span>
            )}
            {tab === "compare" && (
              <div className="hero-tools">
                <div
                  className="segment"
                  aria-label="Structure visualization mode"
                >
                  {(["2D", "3D"] as const).map((m) => (
                    <button
                      key={m}
                      className={mode === m ? "selected" : ""}
                      aria-pressed={mode === m}
                      onClick={() => setMode(m)}
                    >
                      {m === "2D" ? <ScanLine size={14} /> : <Box size={14} />}
                      {m}
                    </button>
                  ))}
                </div>
                <button
                  className="quiet swap"
                  onClick={() => compare(right, left)}
                >
                  <ArrowLeftRight size={15} /> Swap
                </button>
              </div>
            )}
          </header>
          {renderView()}
        </main>
      </div>
      <dialog
        className="atlas-search-dialog"
        ref={searchDialog}
        aria-labelledby="atlas-search-heading"
        onClick={(event) => {
          if (event.target === searchDialog.current)
            searchDialog.current.close();
        }}
        onClose={() => searchButton.current?.focus()}
      >
        <section>
          <div className="atlas-dialog-head">
            <h2 id="atlas-search-heading">Find a molecule</h2>
            <button
              onClick={() => searchDialog.current?.close()}
              aria-label="Close search"
            >
              <X size={19} />
            </button>
          </div>
          <label className="atlas-dialog-field">
            <Search size={17} />
            <input
              autoFocus
              aria-label="Search catalog by name, CID or SMILES"
              placeholder="Name, PubChem CID or SMILES"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
          </label>
          <div className="atlas-dialog-results">
            {!catalog.data ? (
              <Status error={catalog.error} retry={catalog.retry} />
            ) : matches.length ? (
              matches.map((entry) => (
                <button
                  key={entry.id}
                  aria-label={"Compare " + entry.name}
                  onClick={() => {
                    searchDialog.current?.close();
                    compare(entry.id, entry.id === right ? left : right);
                  }}
                >
                  <span>
                    {entry.name}
                    <small>PubChem CID {entry.pubchem_cid}</small>
                  </span>
                  <ArrowUpRight size={15} />
                </button>
              ))
            ) : (
              <p>No matching molecules.</p>
            )}
          </div>
        </section>
      </dialog>
    </div>
  );
}
