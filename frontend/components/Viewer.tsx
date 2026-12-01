"use client";
import { useEffect, useRef, useState } from "react";
import { RotateCcw } from "lucide-react";

type Selector = Record<string, string | number>;
interface Viewer3D {
  addModel(data: string, format: string): unknown;
  setStyle(selection: Selector, style: object): void;
  zoomTo(selection?: Selector): void;
  render(): void;
  resize(): void;
  clear(): void;
}
declare global {
  interface Window {
    $3Dmol?: { createViewer(element: HTMLElement, options: object): Viewer3D };
  }
}
let loader: Promise<void> | undefined;
function load3Dmol() {
  if (window.$3Dmol) return Promise.resolve();
  if (!loader)
    loader = new Promise<void>((resolve, reject) => {
      const script = document.createElement("script");
      script.src = "/vendor/3Dmol-min.js";
      script.async = true;
      script.onload = () => {
        if (window.$3Dmol) resolve();
        else {
          loader = undefined;
          reject(new Error("Viewer library failed to initialize"));
        }
      };
      script.onerror = () => {
        loader = undefined;
        script.remove();
        reject(new Error("Viewer library unavailable"));
      };
      document.head.appendChild(script);
    });
  return loader;
}
export function Viewer({
  url,
  format,
  ligand,
}: {
  url: string;
  format: "pdb" | "sdf";
  ligand?: Selector;
}) {
  const element = useRef<HTMLDivElement>(null),
    viewer = useRef<Viewer3D | null>(null);
  const [state, setState] = useState<"loading" | "ready" | "error">("loading");
  const ligandKey = JSON.stringify(ligand || {});
  useEffect(() => {
    const abort = new AbortController(),
      el = element.current;
    if (!el) return;
    let ro: ResizeObserver | undefined;
    setState("loading");
    async function render() {
      try {
        const [coords] = await Promise.all([
          fetch(url, { signal: abort.signal }).then((r) => {
            if (!r.ok) throw Error();
            return r.text();
          }),
          load3Dmol(),
        ]);
        if (abort.signal.aborted || !el || !window.$3Dmol) return;
        const gl = window.$3Dmol.createViewer(el, {
          backgroundColor: "#f6f8f4",
          antialias: true,
        });
        viewer.current = gl;
        gl.addModel(coords, format);
        if (format === "pdb") {
          gl.setStyle({}, { cartoon: { color: "#64958f" } });
          gl.setStyle(JSON.parse(ligandKey), {
            stick: { colorscheme: "orangeCarbon", radius: 0.25 },
            sphere: { scale: 0.3, colorscheme: "orangeCarbon" },
          });
        } else
          gl.setStyle(
            {},
            {
              stick: { radius: 0.16, colorscheme: "Jmol" },
              sphere: { scale: 0.29, colorscheme: "Jmol" },
            },
          );
        gl.zoomTo();
        gl.render();
        setState("ready");
        ro = new ResizeObserver(() => {
          gl.resize();
          gl.render();
        });
        ro.observe(el);
      } catch {
        if (!abort.signal.aborted) setState("error");
      }
    }
    render();
    return () => {
      abort.abort();
      ro?.disconnect();
      viewer.current?.clear();
      viewer.current = null;
      el.replaceChildren();
    };
  }, [url, format, ligandKey]);
  return (
    <div className="viewer">
      <div
        className="webgl"
        ref={element}
        role="img"
        aria-label={
          format === "pdb"
            ? "Interactive experimental protein structure"
            : "Interactive generated 3D conformer"
        }
      />
      {state === "loading" && (
        <p className="viewer-message">Loading coordinates…</p>
      )}
      {state === "error" && (
        <p className="viewer-message">
          3D view unavailable. <a href={url}>Open coordinates</a>
        </p>
      )}
      {state === "ready" && (
        <button
          className="reset"
          title="Reset 3D view"
          aria-label="Reset 3D view"
          onClick={() => {
            viewer.current?.zoomTo();
            viewer.current?.render();
          }}
        >
          <RotateCcw size={15} />
        </button>
      )}
    </div>
  );
}
