import { createFileRoute } from "@tanstack/react-router";
import { useEffect, useRef, useState } from "react";
import L from "leaflet";
import "leaflet/dist/leaflet.css";

export const Route = createFileRoute("/")({
  component: GeoShieldDashboard,
});

/* ---------- Theme toggle ---------- */
function useTheme() {
  const [theme, setTheme] = useState<"dark" | "light">("dark");
  useEffect(() => {
    const root = document.documentElement;
    if (theme === "dark") root.classList.add("dark");
    else root.classList.remove("dark");
  }, [theme]);
  return { theme, toggle: () => setTheme((t) => (t === "dark" ? "light" : "dark")) };
}

/* ---------- Data ---------- */
const ORIGINS = [
  "Persian Gulf (Ras Tanura, KSA)",
  "Basra Oil Terminal (Iraq)",
  "Kharg Island (Iran)",
  "Fujairah Port (UAE)",
  "Jebel Ali Port (UAE)",
  "Mina Al Ahmadi (Kuwait)",
  "Ruwais Terminal (Abu Dhabi)",
  "Ras Laffan Energy Terminal (Qatar)",
  "Yanbu Crude Terminal (Red Sea)",
  "Bonny Light Terminal (Nigeria)",
  "Ceyhan Crude Terminal (Black/Med Sea)",
  "Novorossiysk Terminal (Black Sea)",
];
const DESTINATIONS = [
  "Mumbai Port (Jawaharlal Nehru, India)",
  "Kochi Refinery (BPCL, India)",
  "Vadinar / Jamnagar (Reliance/Nayara, India)",
  "Paradip Port (IOCL, India)",
  "Visakhapatnam Port (HPCL, India)",
  "Chennai Port (CPCL, India)",
  "Rotterdam Europoort (Netherlands)",
  "Singapore (Jurong Energy Hub)",
  "Ningbo-Zhoushan Port (China)",
  "Yokohama Energy Gateway (Japan)",
  "Houston Oil Terminal (USA)",
  "Antwerp Gateway (Belgium)",
];
const VESSELS = [
  "VLCC (Very Large Crude Carrier)",
  "ULCC (Ultra Large Crude Carrier)",
  "Suezmax Tanker",
  "Aframax Tanker",
  "Panamax Tanker",
];

const NER_TAGS = [
  { label: "THREAT: Naval Blockade", tone: "danger" as const },
  { label: "LOCATION: Bab-el-Mandeb", tone: "danger" as const },
  { label: "ACTOR: Non-State Militia", tone: "amber" as const },
  { label: "ASSET: Crude Tanker", tone: "cyan" as const },
  { label: "TIMEFRAME: 72h", tone: "cyan" as const },
];

export interface AgentStep {
  id: string;
  name: string;
  code: string;
  icon: string;
  glowColor: string;
  activeBorder: string;
  activeBg: string;
  statusText: string;
  delay: number;
  subDetails: string;
}

const AGENT_STEPS: AgentStep[] = [
  {
    id: "geo",
    name: "GEO-INTEL",
    code: "NODE_01",
    icon: "radar",
    glowColor: "#f59e0b",
    activeBorder: "border-amber-500",
    activeBg: "bg-amber-950/40 dark:bg-amber-950/40",
    statusText: "Neo4j Threat Verified",
    subDetails: "Entities: [THREAT: Naval Blockade, LOC: Bab-el-Mandeb] · Confidence=0.94",
    delay: 400,
  },
  {
    id: "logistics",
    name: "LOGISTICS",
    code: "NODE_02",
    icon: "navigation",
    glowColor: "#2dd4bf",
    activeBorder: "border-teal-400",
    activeBg: "bg-teal-950/40 dark:bg-teal-950/40",
    statusText: "Direct Gemini API query executed. Alternative route mapped instantly.",
    subDetails: "Gemini API query completed in 140ms · Cape of Good Hope bypass selected",
    delay: 1100,
  },
  {
    id: "procurement",
    name: "PROCUREMENT",
    code: "NODE_03",
    icon: "file-check",
    glowColor: "#14b8a6",
    activeBorder: "border-teal-500",
    activeBg: "bg-teal-950/40 dark:bg-teal-950/40",
    statusText: "Gemini constraint analysis complete. Incoterms renegotiated.",
    subDetails: "Rule CORP-4A applied · CIF terms · Emergency PO Compiled",
    delay: 1900,
  },
  {
    id: "orchestrator",
    name: "ORCHESTRATOR",
    code: "NODE_04",
    icon: "zap",
    glowColor: "#06b6d4",
    activeBorder: "border-cyan-400",
    activeBg: "bg-cyan-950/40 dark:bg-cyan-950/40",
    statusText: "LangGraph Pipeline Resolved",
    subDetails: "State: RESOLVED · Automated Handoff to Ops Desk Complete",
    delay: 2600,
  },
];

const MANIFEST = `# GeoShield-Energy // Emergency Procurement Manifest
**PO ID:** GS-EO-2026-07-1187
**Issued At:** 2026-07-20T14:32:11Z
**Priority:** EMERGENCY TACTICAL REROUTE

---

### 1. Vessel & Asset Details
- **Vessel Type:** VLCC (Very Large Crude Carrier)
- **IMO Number:** 9873421
- **Capacity (DWT):** 318,000

### 2. Route Optimization Matrix
- **Origin Node:** Persian Gulf (Ras Tanura)
- **Destination Node:** Mumbai Port (Jawaharlal Nehru)
- **Baseline Corridor:** Hormuz → Bab-el-Mandeb → Suez (Risk Score: 8.7 / 10.0 - CRITICAL)
- **Reroute Corridor:** Hormuz → Cape of Good Hope → Arabian Sea (Risk Score: 0.2 / 10.0 - NOMINAL)
- **Delta ETA:** +336 Hours
- **Fuel Consumption Uplift:** +11,240 MT

### 3. Corporate Compliance & Financial Risk
- **Applied Rule:** CORP-4A (Autonomous Threat Reroute Handoff)
- **Incoterms:** CIF (Cost, Insurance & Freight)
- **Insurance Premium Uplift:** War Risk Clause +2.4%
- **Counterparty:** Bharat Petroleum Corp Ltd.

### 4. Authorizing Signatures & Hash
- **Ops Director:** ` + "`ops.director@geoshield`" + ` [VALIDATED]
- **CFO Approval:** ` + "`cfo@geoshield`" + ` [VALIDATED]
- **Graph Verification Hash:** ` + "`0x7f8a9b2c3d4e5f6a7b8c9d0e1f2a3b4c5d6e7f8a`" + `
`;

/* ---------- Component ---------- */
function GeoShieldDashboard() {
  const { theme, toggle } = useTheme();
  const [origin, setOrigin] = useState(ORIGINS[0]);
  const [destination, setDestination] = useState(DESTINATIONS[0]);
  const [vessel, setVessel] = useState("VLCC (Very Large Crude Carrier)");
  const [intel, setIntel] = useState(
    "BREAKING: Naval blockade reported in Bab-el-Mandeb chokepoint. Multiple crude tankers rerouted. Regional escalation likely within 72 hours."
  );
  const [loading, setLoading] = useState(false);
  const [activeStepIndex, setActiveStepIndex] = useState<number>(-1);
  const [hasResult, setHasResult] = useState(false);
  const [drawerOpen, setDrawerOpen] = useState(false);
  
  const [reroutedPath, setReroutedPath] = useState<string[]>([]);
  const [apiConnected, setApiConnected] = useState<boolean>(false);
  const [baselineRisk, setBaselineRisk] = useState<{score: string, status: string, summary: string} | null>(null);
  const [optimizedRisk, setOptimizedRisk] = useState<{risk: string, status: string, route: string, delay: string} | null>(null);
  const [nerTags, setNerTags] = useState<Array<{ label: string; tone: "danger" | "amber" | "cyan" }>>([]);
  const [manifestContent, setManifestContent] = useState<string>("");
  const [agentStepsData, setAgentStepsData] = useState<AgentStep[]>(AGENT_STEPS);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const API_BASE = import.meta.env.VITE_API_URL || "http://localhost:8000";

  useEffect(() => {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 2000);
    fetch(`${API_BASE}/api/alerts`, { signal: controller.signal })
      .then((res) => {
        if (!res.ok) throw new Error("API Offline");
        return res.json();
      })
      .then((data) => {
        setApiConnected(true);
        if (Array.isArray(data) && data.length > 0) {
          setIntel(data[0].summary || data[0].headline);
        }
      })
      .catch(() => {
        setApiConnected(false);
      })
      .finally(() => clearTimeout(timer));
  }, []);

  const execute = async () => {
    setLoading(true);
    setHasResult(false);
    setErrorMsg(null);
    setActiveStepIndex(0);

    const t1 = setTimeout(() => setActiveStepIndex(1), 500);
    const t2 = setTimeout(() => setActiveStepIndex(2), 1200);

    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 120000); // 120s — Gemini pipeline needs time

    try {
      const response = await fetch(`${API_BASE}/api/simulate-reroute`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        signal: controller.signal,
        body: JSON.stringify({
          origin_port: origin,
          destination_port: destination,
          vessel_type: vessel,
          intel_input: intel,
          commodity: "Crude Oil",
          volume_barrels: 1000000,
        }),
      });

      if (response.ok) {
        const rawResult = await response.json();
        console.log("Risk Assessment Response:", rawResult);
        setApiConnected(true);
        
        // Handle potential wrappers (e.g. { data: {...} } or { result: {...} })
        const result = rawResult?.data || rawResult?.result || rawResult || {};
        
        const bScore = result?.baseline_risk_score ?? 8.7;
        setBaselineRisk({
          score: String(bScore),
          status: bScore >= 8.0 ? "Critical" : bScore >= 5.0 ? "High" : "Moderate",
          summary: bScore >= 8.0 ? "Corridor Compromised" : "Elevated Risk Detected"
        });

        const altRisk = result?.alternative_route?.risk_score ?? 0.2;
        const altRoutePath = result?.alternative_route?.rerouted_path || [];
        const routeName = altRoutePath.length > 2 ? altRoutePath[altRoutePath.length - 2] : "Cape of Good Hope";
        setOptimizedRisk({
          risk: String(altRisk),
          status: altRisk < 3.0 ? "Nominal" : altRisk < 5.0 ? "Moderate" : "High",
          route: routeName,
          delay: `+${result?.alternative_route?.total_delay_hours ?? 336} Hours`
        });

        if (result?.alternative_route?.rerouted_path) {
          setReroutedPath(result.alternative_route.rerouted_path);
        }

        if (Array.isArray(result?.ner_tags)) {
          setNerTags(
            result.ner_tags.map((t: any) => ({
              label: t?.label || "Unknown",
              tone: (t?.tone as "danger" | "amber" | "cyan") || "cyan",
            }))
          );
        }

        if (result?.manifest_markdown) {
          setManifestContent(result.manifest_markdown);
        }

        if (Array.isArray(result?.agent_trace)) {
          setAgentStepsData((prev) =>
            prev.map((step, idx) => {
              const traceLine = result.agent_trace[idx];
              if (!traceLine) return step;
              const splitIdx = traceLine.indexOf(":");
              const text = splitIdx !== -1 ? traceLine.substring(0, splitIdx) : traceLine;
              const details = splitIdx !== -1 ? traceLine.substring(splitIdx + 1).trim() : "";
              return {
                ...step,
                statusText: text || step.statusText,
                subDetails: details || step.subDetails,
              };
            })
          );
        }
        setHasResult(true);
      } else {
        const errorText = await response.text();
        throw new Error(`HTTP Error: ${response.status} - ${errorText}`);
      }
    } catch (err: any) {
      console.error("Risk Assessment Error:", err);
      const errorMessage = err?.message || String(err);
      setErrorMsg(`Error: ${errorMessage}`);
      setApiConnected(false);
    } finally {
      clearTimeout(timer);
      clearTimeout(t1);
      clearTimeout(t2);
      setActiveStepIndex(3);
      setTimeout(() => {
        setLoading(false);
      }, 500);
    }
  };

  const downloadManifest = () => {
    const blob = new Blob([manifestContent], { type: "text/markdown" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "geoshield-procurement-manifest.md";
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="h-screen w-screen overflow-hidden bg-background text-foreground font-mono flex flex-col select-none">
      <TopBar theme={theme} onToggle={toggle} onMenu={() => setDrawerOpen((v) => !v)} apiConnected={apiConnected} />

      <div className="flex-1 flex overflow-hidden min-h-0 relative">
        {/* Sidebar — desktop */}
        <aside className="hidden lg:flex w-[320px] shrink-0 border-r border-border h-full bg-card/40">
          <Sidebar
            origin={origin} setOrigin={setOrigin}
            destination={destination} setDestination={setDestination}
            vessel={vessel} setVessel={setVessel}
            intel={intel} setIntel={setIntel}
            loading={loading} onExecute={execute}
          />
        </aside>

        {/* Drawer — mobile */}
        {drawerOpen && (
          <div className="lg:hidden fixed inset-0 z-50 bg-black/70 backdrop-blur-sm" onClick={() => setDrawerOpen(false)}>
            <div className="absolute left-0 top-0 h-full w-[85%] max-w-xs bg-card border-r border-border" onClick={(e) => e.stopPropagation()}>
              <Sidebar
                origin={origin} setOrigin={setOrigin}
                destination={destination} setDestination={setDestination}
                vessel={vessel} setVessel={setVessel}
                intel={intel} setIntel={setIntel}
                loading={loading} onExecute={() => { execute(); setDrawerOpen(false); }}
              />
            </div>
          </div>
        )}

        {/* Main Dashboard Panel */}
        <main className="flex-1 min-w-0 p-4 md:p-6 flex flex-col gap-4 overflow-y-auto lg:overflow-hidden h-full bg-slate-100 dark:bg-slate-950">
          {errorMsg ? (
            <div className="bg-rose-100 dark:bg-rose-900/30 border border-rose-300 dark:border-rose-800 text-rose-800 dark:text-rose-400 p-4 rounded-md font-mono whitespace-pre-line text-sm font-semibold">
              {errorMsg}
            </div>
          ) : (
            <MetricsGrid
              hasResult={hasResult}
              loading={loading}
              nerTags={nerTags}
              baselineRisk={baselineRisk}
              optimizedRisk={optimizedRisk}
            />
          )}

          {/* 50/50 Side-by-Side Split Grid */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4 md:gap-6 flex-1 min-h-0">
            <div className="h-full min-h-[420px] lg:min-h-0 flex flex-col">
              <Viewport
                origin={origin}
                destination={destination}
                reroutedPath={reroutedPath}
                hasResult={hasResult}
                loading={loading}
              />
            </div>
            <div className="h-full min-h-[420px] lg:min-h-0 flex flex-col">
              <AgentPipelineStepper
                activeStepIndex={activeStepIndex}
                hasResult={hasResult}
                loading={loading}
                agentSteps={agentStepsData}
                onDownload={downloadManifest}
              />
            </div>
          </div>
        </main>
      </div>
    </div>
  );
}

/* ---------- Top bar ---------- */
function TopBar({ theme, onToggle, onMenu, apiConnected }: { theme: string; onToggle: () => void; onMenu: () => void; apiConnected?: boolean }) {
  const [utcTime, setUtcTime] = useState<string>("");

  useEffect(() => {
    setUtcTime(new Date().toUTCString().slice(17, 25));
    const timer = setInterval(() => {
      setUtcTime(new Date().toUTCString().slice(17, 25));
    }, 1000);
    return () => clearInterval(timer);
  }, []);

  return (
    <header className="shrink-0 h-14 border-b border-slate-300 dark:border-slate-800 bg-white/95 dark:bg-slate-900/90 backdrop-blur flex items-center px-6 gap-4 relative z-30 shadow-sm">
      <button onClick={onMenu} className="lg:hidden p-1.5 rounded-md hover:bg-slate-100 dark:hover:bg-slate-800" aria-label="menu">
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
          <path d="M3 6h18M3 12h18M3 18h18" />
        </svg>
      </button>
      <div className="flex items-center gap-2.5">
        <span className={`w-2.5 h-2.5 rounded-full ${apiConnected ? "bg-teal-500 animate-pulse" : "bg-amber-500"}`} />
        <span className="text-xs font-semibold tracking-wider text-slate-600 dark:text-slate-400 uppercase">Backend API</span>
        <span className={`text-xs font-semibold tracking-wider uppercase ${apiConnected ? "text-teal-700 dark:text-teal-400" : "text-amber-600 dark:text-amber-400"}`}>
          {apiConnected ? "CONNECTED [PORT 8000]" : "STANDBY"}
        </span>
      </div>
      <div className="hidden md:flex items-center gap-2.5 ml-4 text-xs font-semibold tracking-wider text-slate-600 dark:text-slate-400">
        <span className="uppercase">Node</span>
        <span className="text-slate-900 dark:text-slate-200 font-bold">GS-ORCH-07</span>
        <span className="opacity-40">·</span>
        <span className="uppercase">Uplink</span>
        <span className="text-teal-800 dark:text-teal-400 font-bold">STARLINK/L3</span>
      </div>
      <div className="ml-auto flex items-center gap-4">
        <span className="hidden sm:block text-xs font-mono text-slate-600 dark:text-slate-400 tabular-nums font-medium">
          {utcTime || "00:00:00"} UTC
        </span>
        <button
          onClick={onToggle}
          className="h-8 px-3.5 rounded-md border border-slate-300 dark:border-slate-700 bg-slate-100 dark:bg-slate-800 text-slate-900 dark:text-slate-200 hover:bg-slate-200 dark:hover:bg-slate-700 transition text-xs tracking-wider font-semibold uppercase shadow-xs"
          aria-label="toggle theme"
        >
          {theme === "dark" ? "◐ LIGHT MODE" : "◑ DARK MODE"}
        </button>
      </div>
    </header>
  );
}

/* ---------- Sidebar ---------- */
function Sidebar(props: {
  origin: string; setOrigin: (v: string) => void;
  destination: string; setDestination: (v: string) => void;
  vessel: string; setVessel: (v: string) => void;
  intel: string; setIntel: (v: string) => void;
  loading: boolean; onExecute: () => void;
}) {
  const { origin, setOrigin, destination, setDestination, vessel, setVessel, intel, setIntel, loading, onExecute } = props;
  return (
    <div className="flex flex-col w-full h-full p-5 md:p-6 gap-4 overflow-hidden justify-between bg-white dark:bg-slate-900 border-r border-slate-300 dark:border-slate-800 shadow-md">
      <div className="space-y-4">
        <div className="flex items-center gap-3">
          <ShieldMark />
          <div>
            <h1 className="text-sm font-bold tracking-wider text-slate-900 dark:text-slate-100 uppercase">
              GEOSHIELD<span className="text-teal-700 dark:text-teal-400"> // </span>ENERGY
            </h1>
            <p className="text-[10px] uppercase tracking-wider font-semibold text-slate-600 dark:text-slate-400 mt-0.5">
              Autonomous Risk Orchestrator
            </p>
          </div>
        </div>
        <div className="h-px bg-slate-200 dark:bg-slate-800" />

        <Field label="Origin Node">
          <Select value={origin} onChange={setOrigin} options={ORIGINS} />
        </Field>
        <Field label="Destination Node">
          <Select value={destination} onChange={setDestination} options={DESTINATIONS} />
        </Field>
        <Field label="Vessel Type">
          <Select value={vessel} onChange={setVessel} options={VESSELS} />
        </Field>

        <Field label="Live Intel Feed (NER Trigger)">
          <textarea
            value={intel}
            onChange={(e) => setIntel(e.target.value)}
            rows={4}
            placeholder="Paste breaking news alert, sitrep, or intel bulletin…"
            className="w-full resize-none rounded-md border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-950 px-3 py-2 text-xs leading-relaxed text-slate-900 dark:text-slate-100 placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-teal-600 dark:focus:ring-teal-500 transition font-mono shadow-xs"
          />
        </Field>
      </div>

      <div className="space-y-4 pt-2">
        <button
          onClick={onExecute}
          disabled={loading}
          className="w-full h-11 rounded-md bg-slate-900 hover:bg-slate-800 dark:bg-teal-400 dark:hover:bg-teal-300 text-white dark:text-slate-950 font-bold text-xs tracking-wider uppercase flex items-center justify-center gap-2.5 transition active:scale-[0.99] disabled:opacity-75 disabled:cursor-not-allowed shadow-md"
        >
          {loading ? (
            <>
              <Spinner />
              <span>Orchestrating Pipeline…</span>
            </>
          ) : (
            <>
              <span className="text-teal-400 dark:text-slate-950">▶</span>
              <span>Execute Risk Assessment</span>
            </>
          )}
        </button>

        <div className="pt-3 border-t border-slate-200 dark:border-slate-800 text-[10px] font-semibold uppercase tracking-wider text-slate-600 dark:text-slate-400 space-y-1.5 font-mono">
          <div className="flex justify-between"><span>Engine</span><span className="text-slate-900 dark:text-slate-200 font-bold">v4.11.0</span></div>
          <div className="flex justify-between"><span>Graph DB</span><span className="text-slate-900 dark:text-slate-200 font-bold">Neo4j · 12.4k nodes</span></div>
          <div className="flex justify-between"><span>RAG Store</span><span className="text-slate-900 dark:text-slate-200 font-bold">ChromaDB · 3.2M vec</span></div>
        </div>
      </div>
    </div>
  );
}

function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <label className="block">
      <span className="block text-xs font-semibold tracking-wider uppercase text-slate-600 dark:text-slate-400 mb-1.5">{label}</span>
      {children}
    </label>
  );
}

function Select({ value, onChange, options }: { value: string; onChange: (v: string) => void; options: string[] }) {
  const [listId] = useState(() => "datalist-" + Math.random().toString(36).substring(2, 7));
  return (
    <div className="relative">
      <input
        list={listId}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        placeholder="Select or type custom port / node..."
        className="w-full rounded-md border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-950 px-3 py-2 text-xs text-slate-900 dark:text-slate-100 focus:outline-none focus:ring-2 focus:ring-teal-600 dark:focus:ring-teal-500 transition font-mono shadow-xs"
      />
      <datalist id={listId}>
        {options.map((o) => (
          <option key={o} value={o} />
        ))}
      </datalist>
    </div>
  );
}

function Spinner() {
  return (
    <svg className="animate-spin text-white dark:text-slate-950" width="14" height="14" viewBox="0 0 24 24" fill="none">
      <circle cx="12" cy="12" r="9" stroke="currentColor" strokeOpacity="0.25" strokeWidth="3" />
      <path d="M21 12a9 9 0 0 0-9-9" stroke="currentColor" strokeWidth="3" strokeLinecap="round" />
    </svg>
  );
}

function ShieldMark() {
  return (
    <div className="w-8 h-8 rounded-md border border-slate-300 dark:border-slate-700 bg-slate-100 dark:bg-slate-800 flex items-center justify-center shrink-0 shadow-xs">
      <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" className="text-teal-700 dark:text-teal-400">
        <path d="M12 2 4 5v7c0 5 3.5 8.5 8 10 4.5-1.5 8-5 8-10V5l-8-3z" />
        <path d="M9 12l2 2 4-4" />
      </svg>
    </div>
  );
}

/* ---------- Metrics Grid ---------- */
function MetricsGrid({
  hasResult,
  loading,
  nerTags,
  baselineRisk,
  optimizedRisk,
}: {
  hasResult: boolean;
  loading: boolean;
  nerTags?: Array<{ label: string; tone: "danger" | "amber" | "cyan" }>;
  baselineRisk?: {score: string, status: string, summary: string} | null;
  optimizedRisk?: {risk: string, status: string, route: string, delay: string} | null;
}) {
  const tagsToDisplay = nerTags || [];

  return (
    <section className="grid grid-cols-1 md:grid-cols-3 gap-4 shrink-0">
      <Panel title="NER Entities" subtitle="Extracted from live intel feed" loading={loading}>
        <div className="flex flex-wrap gap-2 items-center min-h-[44px]">
          {loading ? (
             <Spinner />
          ) : hasResult ? tagsToDisplay.map((t) => (
            <Tag key={t.label} tone={t.tone}>{t.label}</Tag>
          )) : (
            <span className="text-xs text-slate-600 dark:text-slate-400 italic font-mono">Awaiting NER execution trigger…</span>
          )}
        </div>
      </Panel>

      <Panel
        title="Baseline Risk"
        subtitle="Original path calculation"
        accent="danger"
        loading={loading}
      >
        {loading ? (
          <div className="flex items-center gap-2 text-slate-500 font-mono text-sm"><Spinner /> Calculating...</div>
        ) : (
          <ScoreCard
            value={hasResult && baselineRisk ? baselineRisk.score : "—"}
            unit="/ 10.0"
            label={hasResult && baselineRisk ? `${baselineRisk.status.toUpperCase()} · ${baselineRisk.summary.toUpperCase()}` : "Standby"}
            tone="danger"
          />
        )}
      </Panel>

      <Panel
        title="Optimized Reroute"
        subtitle="Alternative risk profile"
        accent="safe"
        loading={loading}
      >
        {loading ? (
          <div className="flex items-center gap-2 text-slate-500 font-mono text-sm"><Spinner /> Finding Route...</div>
        ) : (
          <ScoreCard
            value={hasResult && optimizedRisk ? optimizedRisk.risk : "—"}
            unit="/ 10.0"
            label={hasResult && optimizedRisk ? `${optimizedRisk.status.toUpperCase()} · ${optimizedRisk.route.toUpperCase()}` : "Standby"}
            tone="safe"
            extra={hasResult && optimizedRisk ? optimizedRisk.delay : undefined}
          />
        )}
      </Panel>
    </section>
  );
}

function Panel({
  title, subtitle, children, accent, loading, className = "",
}: {
  title: string; subtitle?: string; children: React.ReactNode;
  accent?: "danger" | "safe"; loading?: boolean; className?: string;
}) {
  const bar =
    accent === "danger" ? "bg-rose-600 dark:bg-rose-500" :
    accent === "safe"   ? "bg-teal-700 dark:bg-teal-400"   : "bg-teal-800 dark:bg-teal-400";
  const dotColor =
    accent === "danger" ? "bg-rose-600 dark:bg-rose-500" :
    accent === "safe"   ? "bg-teal-700 dark:bg-teal-400"   : "bg-teal-800 dark:bg-teal-400";

  return (
    <div className={`panel overflow-hidden transition-all duration-300 bg-white dark:bg-slate-900 border border-slate-300 dark:border-slate-800 rounded-lg shadow-md ${loading ? "scanner-sweep" : ""} ${className}`}>
      <div className={`h-1 w-full ${bar}`} />
      <div className="px-5 py-3 border-b border-slate-200 dark:border-slate-800/80 flex items-center justify-between">
        <div className="min-w-0">
          <h3 className="text-xs font-semibold tracking-wider uppercase text-slate-900 dark:text-slate-100 truncate">{title}</h3>
          {subtitle && <p className="text-[10px] font-medium uppercase tracking-wider text-slate-600 dark:text-slate-400 truncate mt-0.5">{subtitle}</p>}
        </div>
        <span className="flex items-center gap-1.5 text-[10px] font-mono font-semibold tracking-wider text-slate-600 dark:text-slate-400 shrink-0 uppercase">
          <span className={`w-2 h-2 rounded-full ${dotColor} animate-pulse`} />
          LIVE
        </span>
      </div>
      <div className="p-5">{children}</div>
    </div>
  );
}

function Tag({ children, tone }: { children: React.ReactNode; tone: "danger" | "amber" | "cyan" }) {
  const cls =
    tone === "danger"
      ? "border-rose-300 dark:border-rose-900/60 text-rose-800 dark:text-rose-400 bg-rose-50 dark:bg-rose-500/10"
      : tone === "amber"
      ? "border-amber-300 dark:border-amber-900/60 text-amber-900 dark:text-amber-400 bg-amber-50 dark:bg-amber-500/10"
      : "border-teal-300 dark:border-teal-900/60 text-teal-900 dark:text-teal-400 bg-teal-50 dark:bg-teal-500/10";

  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-md border px-2 py-1 text-[10px] font-bold tracking-wider uppercase font-mono ${cls}`}
    >
      <span className="w-1.5 h-1.5 rounded-full bg-current" />
      {children}
    </span>
  );
}

function ScoreCard({ value, unit, label, tone, extra }: { value: string; unit: string; label: string; tone: "danger" | "safe"; extra?: string }) {
  const valueColor = tone === "danger" ? "text-rose-700 dark:text-rose-400" : "text-teal-800 dark:text-teal-400";
  const badgeCls = tone === "danger"
    ? "border-rose-300 dark:border-rose-900/60 text-rose-800 dark:text-rose-400 bg-rose-50 dark:bg-rose-500/10"
    : "border-teal-300 dark:border-teal-900/60 text-teal-800 dark:text-teal-400 bg-teal-50 dark:bg-teal-500/10";

  return (
    <div className="flex items-center justify-between">
      <div>
        <div className="flex items-baseline gap-2">
          <span className={`text-4xl font-black tracking-tight tabular-nums ${valueColor}`}>
            {value}
          </span>
          <span className="text-xs font-semibold text-slate-600 dark:text-slate-400">{unit}</span>
        </div>
        <p className={`text-xs font-bold uppercase tracking-wider mt-1 ${valueColor}`}>{label}</p>
      </div>
      {extra && (
        <div className={`inline-flex items-center gap-1.5 rounded-md border px-2.5 py-1 text-xs font-bold tracking-wider uppercase shrink-0 font-mono ${badgeCls}`}>
          <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></svg>
          {extra}
        </div>
      )}
    </div>
  );
}

/* ---------- Real-World Interactive Map (Leaflet / OpenStreetMap) ---------- */
const PORT_COORDINATES: Record<string, [number, number]> = {
  // Middle East / Loading
  "Persian Gulf (Ras Tanura, KSA)": [26.65, 50.15],
  "Basra Oil Terminal (Iraq)": [29.98, 48.57],
  "Kharg Island (Iran)": [29.23, 50.31],
  "Fujairah Port (UAE)": [25.12, 56.36],
  "Jebel Ali Port (UAE)": [24.99, 55.06],
  "Mina Al Ahmadi (Kuwait)": [29.07, 48.15],
  "Ruwais Terminal (Abu Dhabi)": [24.11, 52.73],
  "Ras Laffan Energy Terminal (Qatar)": [25.93, 51.60],
  "Yanbu Crude Terminal (Red Sea)": [24.09, 38.06],
  "Bonny Light Terminal (Nigeria)": [4.44, 7.16],
  "Ceyhan Crude Terminal (Black/Med Sea)": [36.88, 35.82],
  "Novorossiysk Terminal (Black Sea)": [44.72, 37.77],

  // Destinations
  "Mumbai Port (Jawaharlal Nehru, India)": [18.95, 72.84],
  "Kochi Refinery (BPCL, India)": [9.96, 76.27],
  "Vadinar / Jamnagar (Reliance/Nayara, India)": [22.46, 69.72],
  "Paradip Port (IOCL, India)": [20.26, 86.67],
  "Visakhapatnam Port (HPCL, India)": [17.68, 83.21],
  "Chennai Port (CPCL, India)": [13.08, 80.29],
  "Rotterdam Europoort (Netherlands)": [51.95, 4.14],
  "Singapore (Jurong Energy Hub)": [1.27, 103.84],
  "Ningbo-Zhoushan Port (China)": [29.87, 121.55],
  "Yokohama Energy Gateway (Japan)": [35.44, 139.64],
  "Houston Oil Terminal (USA)": [29.76, -95.36],
  "Antwerp Gateway (Belgium)": [51.22, 4.40],

  // Sea Nodes
  "Strait of Hormuz": [26.56, 56.25],
  "Bab-el-Mandeb": [12.58, 43.33],
  "Suez Canal": [29.97, 32.56],
  "Cape of Good Hope": [-34.35, 18.47],
  "Malacca Strait": [2.5, 101.5],
  "Arabian Sea": [15.0, 65.0],
  "Indian Ocean": [-5.0, 75.0],
  "Atlantic Ocean": [10.0, -25.0],
  "Mediterranean Sea": [34.0, 18.0],
};

function Viewport({
  origin,
  destination,
  reroutedPath,
  hasResult,
  loading,
}: {
  origin: string;
  destination: string;
  reroutedPath: string[];
  hasResult: boolean;
  loading: boolean;
}) {
  return (
    <section className={`flex-1 min-h-0 panel overflow-hidden flex flex-col bg-white dark:bg-slate-900 border border-slate-300 dark:border-slate-800 rounded-lg shadow-md ${loading ? "scanner-sweep" : ""}`}>
      <div className="px-5 py-3 border-b border-slate-200 dark:border-slate-800/80 flex items-center justify-between gap-4 shrink-0">
        <div className="min-w-0">
          <h3 className="text-xs font-semibold tracking-wider uppercase text-slate-900 dark:text-slate-100">Live Real-World Maritime Navigation Map</h3>
          <p className="text-[10px] font-medium uppercase tracking-wider text-slate-600 dark:text-slate-400 mt-0.5">
            WGS84 Interactive OpenStreetMap · AIS Real-Time Projection
          </p>
        </div>
        <div className="flex items-center gap-4 text-xs font-semibold uppercase tracking-wider shrink-0 font-mono">
          <LegendDot color="bg-rose-600 dark:bg-rose-500" label="Baseline (Threat)" />
          <LegendDot color="bg-teal-700 dark:bg-teal-400" label="Optimized Path" />
          <LegendDot color="bg-amber-600 dark:bg-amber-500" label="Conflict Circle" pulse />
        </div>
      </div>
      <div className="relative flex-1 min-h-0 w-full overflow-hidden bg-slate-950">
        <RealWorldMap
          origin={origin}
          destination={destination}
          reroutedPath={reroutedPath}
          hasResult={hasResult}
        />
        <div className="absolute bottom-3 left-4 text-xs font-mono font-bold text-teal-400 bg-slate-900/90 px-3 py-1.5 rounded border border-slate-700 tracking-wider z-20 pointer-events-none shadow-md">
          {hasResult ? `STATE: OPTIMAL REROUTE ACTIVE (${reroutedPath.length ? reroutedPath.join(" → ") : "REROUTED"})` : "STATE: MONITORING CORRIDORS"}
        </div>
      </div>
    </section>
  );
}

function LegendDot({ color, label, pulse }: { color: string; label: string; pulse?: boolean }) {
  return (
    <div className="flex items-center gap-1.5 text-slate-600 dark:text-slate-400">
      <span className={`w-2 h-2 rounded-full ${color} ${pulse ? "animate-pulse" : ""}`} />
      <span>{label}</span>
    </div>
  );
}

function RealWorldMap({
  origin,
  destination,
  reroutedPath,
  hasResult,
}: {
  origin: string;
  destination: string;
  reroutedPath: string[];
  hasResult: boolean;
}) {
  const mapRef = useRef<HTMLDivElement>(null);
  const leafletMap = useRef<L.Map | null>(null);
  const layerGroup = useRef<L.LayerGroup | null>(null);

  useEffect(() => {
    if (!mapRef.current || leafletMap.current) return;

    const map = L.map(mapRef.current, {
      center: [20, 60],
      zoom: 3,
      zoomControl: true,
    });

    L.tileLayer("https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png", {
      attribution: '&copy; <a href="https://osm.org/copyright">OpenStreetMap</a> &copy; CartoDB',
      maxZoom: 18,
    }).addTo(map);

    layerGroup.current = L.layerGroup().addTo(map);
    leafletMap.current = map;

    return () => {
      map.remove();
      leafletMap.current = null;
    };
  }, []);

  useEffect(() => {
    if (!leafletMap.current || !layerGroup.current) return;
    layerGroup.current.clearLayers();

    const origCoords: [number, number] = PORT_COORDINATES[origin] || [26.65, 50.15];
    const destCoords: [number, number] = PORT_COORDINATES[destination] || [18.95, 72.84];
    const threatCoords: [number, number] = [12.58, 43.33]; // Bab-el-Mandeb

    // Conflict zone circle
    const threatCircle = L.circle(threatCoords, {
      color: "#f43f5e",
      fillColor: "#f43f5e",
      fillOpacity: 0.25,
      radius: 450000,
    });
    threatCircle.bindTooltip("<b>THREAT ZONE: Bab-el-Mandeb</b><br/>Naval Blockade Active");
    layerGroup.current.addLayer(threatCircle);

    // Origin marker
    const origMarker = L.circleMarker(origCoords, {
      radius: 9,
      color: "#f59e0b",
      fillColor: "#f59e0b",
      fillOpacity: 0.9,
    });
    origMarker.bindTooltip(`<b>ORIGIN: ${origin}</b>`, { permanent: true, direction: "top" });
    layerGroup.current.addLayer(origMarker);

    // Destination marker
    const destMarker = L.circleMarker(destCoords, {
      radius: 9,
      color: "#10b981",
      fillColor: "#10b981",
      fillOpacity: 0.9,
    });
    destMarker.bindTooltip(`<b>DESTINATION: ${destination}</b>`, { permanent: true, direction: "top" });
    layerGroup.current.addLayer(destMarker);

    // Baseline red dashed route
    const baselinePoints: [number, number][] = [
      origCoords,
      PORT_COORDINATES["Strait of Hormuz"],
      threatCoords,
      PORT_COORDINATES["Suez Canal"],
      destCoords,
    ];
    const baselinePoly = L.polyline(baselinePoints, {
      color: "#f43f5e",
      weight: 3,
      dashArray: "8, 8",
      opacity: 0.75,
    });
    layerGroup.current.addLayer(baselinePoly);

    // Dynamic reroute points
    let rerouteCoords: [number, number][] = [];
    if (reroutedPath && reroutedPath.length > 0) {
      rerouteCoords = reroutedPath
        .map((n) => PORT_COORDINATES[n] || PORT_COORDINATES[n.trim()])
        .filter((c): c is [number, number] => Boolean(c));
    }

    if (rerouteCoords.length < 2) {
      rerouteCoords = [
        origCoords,
        PORT_COORDINATES["Strait of Hormuz"],
        PORT_COORDINATES["Cape of Good Hope"],
        PORT_COORDINATES["Indian Ocean"],
        destCoords,
      ];
    }

    const reroutePoly = L.polyline(rerouteCoords, {
      color: "#2dd4bf",
      weight: 5,
      opacity: 0.95,
    });
    reroutePoly.bindTooltip(`<b>OPTIMIZED REROUTE PATH</b><br/>${reroutedPath.length ? reroutedPath.join(" → ") : "Rerouted Corridor"}`);
    layerGroup.current.addLayer(reroutePoly);

    // Add intermediate waypoint markers
    rerouteCoords.slice(1, -1).forEach((pt, idx) => {
      const name = reroutedPath[idx + 1] || "Waypoint";
      const wp = L.circleMarker(pt, {
        radius: 6,
        color: "#2dd4bf",
        fillColor: "#020617",
        fillOpacity: 1,
      });
      wp.bindTooltip(`<b>WAYPOINT: ${name}</b>`);
      layerGroup.current?.addLayer(wp);
    });

    // Fit map view to bounds of all points
    const allPts = [...baselinePoints, ...rerouteCoords];
    const bounds = L.latLngBounds(allPts);
    leafletMap.current.fitBounds(bounds, { padding: [50, 50] });
  }, [origin, destination, reroutedPath, hasResult]);

  return (
    <div className="relative w-full h-full min-h-[360px]">
      <div ref={mapRef} className="absolute inset-0 w-full h-full z-0" />
    </div>
  );
}

function Marker({ x, y, label }: { x: number; y: number; label: string }) {
  return (
    <g transform={`translate(${x},${y})`}>
      <circle r="12" fill="none" className="stroke-teal-600 dark:stroke-teal-400" strokeOpacity="0.4" strokeDasharray="2 3" />
      <circle r="8" fill="none" className="stroke-teal-600 dark:stroke-teal-400" strokeOpacity="0.7" />
      <circle r="4" className="fill-teal-600 dark:fill-teal-400" />
      <text x="12" y="4" className="fill-teal-700 dark:fill-teal-400 font-mono text-[9px] font-bold tracking-widest">
        {label}
      </text>
    </g>
  );
}

/* ---------- Agent Execution Console (Visual Node Activity Stepper) ---------- */
function AgentPipelineStepper({
  activeStepIndex,
  hasResult,
  loading,
  agentSteps,
  onDownload,
}: {
  activeStepIndex: number;
  hasResult: boolean;
  loading: boolean;
  agentSteps?: AgentStep[];
  onDownload: () => void;
}) {
  const stepsToRender = agentSteps && agentSteps.length > 0 ? agentSteps : AGENT_STEPS;

  return (
    <section className="h-full panel overflow-hidden flex flex-col justify-between p-5 md:p-6 bg-white dark:bg-slate-900 border border-slate-300 dark:border-slate-800 rounded-lg shadow-md">
      {/* Stepper Header */}
      <div className="flex items-center justify-between pb-3 border-b border-slate-200 dark:border-slate-800 shrink-0">
        <div className="flex items-center gap-2.5">
          <div className="flex gap-1">
            <span className="w-2 h-2 rounded-full bg-amber-500" />
            <span className="w-2 h-2 rounded-full bg-teal-600 dark:bg-teal-400" />
            <span className="w-2 h-2 rounded-full bg-emerald-600 dark:bg-emerald-500" />
          </div>
          <span className="text-xs font-semibold tracking-wider uppercase text-slate-900 dark:text-slate-100">
            LangGraph Multi-Agent Active Workflow Pipeline
          </span>
        </div>

        {/* Status Badge */}
        <div className="flex items-center gap-2 font-mono shrink-0">
          {loading ? (
            <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md text-[10px] uppercase font-bold bg-teal-100/70 dark:bg-teal-950/40 text-teal-800 dark:text-teal-400 border border-teal-300 dark:border-teal-500/30 animate-pulse">
              <span className="w-1.5 h-1.5 rounded-full bg-teal-600 dark:bg-teal-400 animate-ping" />
              Pipeline Active
            </span>
          ) : hasResult ? (
            <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md text-[10px] uppercase font-bold bg-teal-100/70 dark:bg-teal-950/40 text-teal-800 dark:text-teal-400 border border-teal-300 dark:border-teal-500/30">
              ✓ Pipeline Resolved
            </span>
          ) : (
            <span className="text-[10px] uppercase tracking-wider font-semibold text-slate-600 dark:text-slate-400">
              Standby · Ready for Trigger
            </span>
          )}
        </div>
      </div>

      {/* Stepper Nodes Vertical Workflow Stack */}
      <div className="flex-1 flex flex-col justify-evenly py-2 px-1 relative min-h-0 overflow-y-auto space-y-2 [&::-webkit-scrollbar]:hidden [-ms-overflow-style:none] [scrollbar-width:none]">
        {stepsToRender.map((step, index) => {
          const isActive = index === activeStepIndex && loading;
          const isCompleted = index <= activeStepIndex || hasResult;
          const isFinal = index === AGENT_STEPS.length - 1;

          return (
            <div key={step.id} className="flex items-start gap-3.5 relative z-10">
              {/* Icon Circle & Vertical Line */}
              <div className="relative flex flex-col items-center shrink-0">
                <div
                  className={`w-8 h-8 rounded-full flex items-center justify-center border-2 transition-all duration-300 relative shrink-0 ${
                    isActive
                      ? `${step.activeBorder} ${step.activeBg} scale-110 shadow-md`
                      : isCompleted
                      ? `${step.activeBorder} ${step.activeBg}`
                      : "border-slate-300 dark:border-slate-700 bg-slate-100 dark:bg-slate-800 text-slate-400 dark:text-slate-500"
                  }`}
                  style={{
                    boxShadow: isActive ? `0 0 16px ${step.glowColor}` : "none",
                  }}
                >
                  <AgentIcon icon={step.icon} color={isCompleted || isActive ? step.glowColor : "currentColor"} />

                  {/* Pulsing ring ONLY when active */}
                  {isActive && (
                    <span
                      className="absolute inset-0 rounded-full border-2 animate-ping opacity-75"
                      style={{ borderColor: step.glowColor }}
                    />
                  )}
                </div>

                {/* Connecting Line to next node */}
                {!isFinal && (
                  <div className="w-[2px] h-4 my-0.5 bg-slate-300 dark:bg-slate-800 relative overflow-hidden">
                    <div
                      className="w-full transition-all duration-500"
                      style={{
                        height: isCompleted ? "100%" : "0%",
                        backgroundColor: isCompleted ? step.glowColor : "transparent",
                      }}
                    />
                  </div>
                )}
              </div>

              {/* Node Details & Status */}
              <div className="flex-1 min-w-0 pt-0.5">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-bold tracking-wider uppercase text-slate-900 dark:text-slate-100">
                    {step.name}
                  </span>
                  <span className="text-[9px] font-mono font-bold tracking-wider text-slate-600 dark:text-slate-400 uppercase bg-slate-100 dark:bg-slate-800 px-1.5 py-0.5 rounded border border-slate-300 dark:border-slate-700 shrink-0">
                    {step.code}
                  </span>
                </div>
                <div className="mt-0.5">
                  {loading && index === activeStepIndex ? (
                     <div className="text-[10px] text-slate-500 uppercase font-mono font-semibold flex items-center gap-2"><Spinner /> Processing...</div>
                  ) : isCompleted ? (
                    <span className="text-xs font-bold uppercase tracking-tight font-mono block leading-snug" style={{ color: step.glowColor }}>
                      {step.statusText || step.name}
                    </span>
                  ) : (
                    <span className="text-[10px] text-slate-500 dark:text-slate-500 uppercase font-mono block font-semibold">Waiting for pipeline trigger...</span>
                  )}
                </div>
                {isCompleted && step.subDetails && (
                  <p className="text-[10px] text-slate-600 dark:text-slate-400 font-mono mt-0.5 truncate leading-relaxed">
                    {step.subDetails}
                  </p>
                )}
              </div>
            </div>
          );
        })}
      </div>

      {/* Bottom Footer Action & Sub-Details */}
      <div className="pt-3 border-t border-slate-200 dark:border-slate-800 flex flex-col gap-3 shrink-0">
        <div className="text-xs font-mono text-slate-600 dark:text-slate-400 truncate">
          {hasResult && activeStepIndex >= 0 ? (
            <span className="text-slate-900 dark:text-slate-100 font-semibold">
              <span className="text-teal-800 dark:text-teal-400 font-bold">LIVE TRACE: </span>
              {stepsToRender[activeStepIndex]?.subDetails || stepsToRender[activeStepIndex]?.statusText || "Pipeline processing"}
            </span>
          ) : (
            <span>Initiate assessment to stream autonomous multi-agent execution telemetry.</span>
          )}
        </div>

        {/* PROMINENT DOWNLOAD CTA BUTTON ANCHORED AT BOTTOM */}
        <button
          onClick={onDownload}
          disabled={!hasResult}
          className={`w-full h-10 px-5 rounded-md font-bold text-xs tracking-wider uppercase flex items-center justify-center gap-2 transition-all duration-300 ${
            hasResult
              ? "bg-teal-700 hover:bg-teal-800 text-white dark:bg-teal-400 dark:hover:bg-teal-300 dark:text-slate-950 shadow-md active:scale-[0.99]"
              : "bg-slate-200 dark:bg-slate-800 text-slate-500 dark:text-slate-600 border border-slate-300 dark:border-slate-700 cursor-not-allowed opacity-60"
          }`}
        >
          <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5">
            <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
            <polyline points="7 10 12 15 17 10" />
            <line x1="12" y1="15" x2="12" y2="3" />
          </svg>
          <span>DOWNLOAD FINAL PROCUREMENT MANIFEST (.MD)</span>
        </button>
      </div>
    </section>
  );
}

function AgentIcon({ icon, color }: { icon: string; color: string }) {
  if (icon === "radar") {
    return (
      <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke={color} strokeWidth="2">
        <path d="M12 20a8 8 0 1 0 0-16 8 8 0 0 0 0 16z" />
        <path d="M12 16a4 4 0 1 0 0-8 4 4 0 0 0 0 8z" />
        <path d="M12 12l4-4" />
      </svg>
    );
  }
  if (icon === "navigation") {
    return (
      <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke={color} strokeWidth="2">
        <polygon points="3 11 22 2 13 21 11 13 3 11" />
      </svg>
    );
  }
  if (icon === "file-check") {
    return (
      <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke={color} strokeWidth="2">
        <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" />
        <polyline points="14 2 14 8 20 8" />
        <path d="M9 15l2 2 4-4" />
      </svg>
    );
  }
  return (
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke={color} strokeWidth="2">
      <polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2" />
    </svg>
  );
}
