import { useEffect, useState, useCallback } from "react";
import axios from "axios";

const API_BASE = "http://localhost:8000";

const RISK_STYLES = {
  CRITICAL: {
    text: "text-rose-400",
    dot: "bg-rose-500",
    ring: "ring-rose-500/30",
    badge: "bg-rose-500/10 text-rose-400 border-rose-500/30",
  },
  HIGH: {
    text: "text-amber-400",
    dot: "bg-amber-500",
    ring: "ring-amber-500/30",
    badge: "bg-amber-500/10 text-amber-400 border-amber-500/30",
  },
  MODERATE: {
    text: "text-cyan-400",
    dot: "bg-cyan-500",
    ring: "ring-cyan-500/30",
    badge: "bg-cyan-500/10 text-cyan-400 border-cyan-500/30",
  },
  LOW: {
    text: "text-slate-400",
    dot: "bg-slate-500",
    ring: "ring-slate-500/30",
    badge: "bg-slate-500/10 text-slate-400 border-slate-500/30",
  },
};

function StatusDot({ level }) {
  const style = RISK_STYLES[level] ?? RISK_STYLES.LOW;
  return (
    <span className="relative flex h-2 w-2">
      {(level === "CRITICAL" || level === "HIGH") && (
        <span
          className={`absolute inline-flex h-full w-full animate-ping rounded-full ${style.dot} opacity-75`}
        />
      )}
      <span className={`relative inline-flex h-2 w-2 rounded-full ${style.dot}`} />
    </span>
  );
}

function AlertCard({ alert }) {
  const style = RISK_STYLES[alert.risk_level] ?? RISK_STYLES.LOW;
  return (
    <div className="rounded-md border border-slate-800 bg-slate-900/60 p-3 hover:border-slate-700 transition-colors">
      <div className="flex items-start justify-between gap-2">
        <div className="flex items-center gap-2">
          <StatusDot level={alert.risk_level} />
          <span className={`text-[10px] font-mono uppercase tracking-wider px-1.5 py-0.5 rounded border ${style.badge}`}>
            {alert.risk_level}
          </span>
        </div>
        <span className="text-[10px] font-mono text-slate-500">
          {new Date(alert.timestamp).toLocaleTimeString()}
        </span>
      </div>

      <p className="mt-2 text-sm font-medium text-slate-200 leading-snug">
        {alert.headline}
      </p>
      <p className="mt-1 text-xs text-slate-500 leading-relaxed line-clamp-2">
        {alert.summary}
      </p>

      <div className="mt-2 flex items-center justify-between text-[10px] font-mono text-slate-500">
        <span>{alert.entity_type} · {alert.entity_name}</span>
        <span className={style.text}>
          P(disrupt) {Math.round(alert.disruption_probability * 100)}%
        </span>
      </div>
    </div>
  );
}

function MapPlaceholder({ activeRoute }) {
  return (
    <div className="relative h-full w-full overflow-hidden rounded-lg border border-slate-800 bg-slate-900">
      {/* grid backdrop */}
      <div
        className="absolute inset-0 opacity-[0.15]"
        style={{
          backgroundImage:
            "linear-gradient(to right, #334155 1px, transparent 1px), linear-gradient(to bottom, #334155 1px, transparent 1px)",
          backgroundSize: "32px 32px",
        }}
      />
      {/* scanning sweep */}
      <div className="absolute inset-0 overflow-hidden">
        <div className="absolute top-0 h-full w-24 bg-gradient-to-r from-transparent via-cyan-500/10 to-transparent animate-[scan_5s_linear_infinite]" />
      </div>

      <div className="relative z-10 flex h-full flex-col items-center justify-center gap-3 text-center px-6">
        <span className="rounded-full border border-slate-700 bg-slate-950/60 px-3 py-1 text-[11px] font-mono uppercase tracking-widest text-slate-400">
          Map viewport
        </span>
        <p className="max-w-sm text-sm text-slate-500">
          Mount <code className="font-mono text-slate-400">react-leaflet</code> here — plot
          {" "}<code className="font-mono text-slate-400">original_path</code> vs{" "}
          <code className="font-mono text-slate-400">rerouted_path</code> from the simulation response.
        </p>

        {activeRoute && (
          <div className="mt-2 flex flex-wrap items-center justify-center gap-2 text-xs font-mono">
            {activeRoute.rerouted_path.map((stop, i) => (
              <span key={`${stop}-${i}`} className="flex items-center gap-2">
                <span className="rounded border border-cyan-500/30 bg-cyan-500/10 px-2 py-1 text-cyan-300">
                  {stop}
                </span>
                {i < activeRoute.rerouted_path.length - 1 && (
                  <span className="text-slate-600">→</span>
                )}
              </span>
            ))}
          </div>
        )}
      </div>

      <style>{`
        @keyframes scan {
          0% { left: -10%; }
          100% { left: 110%; }
        }
      `}</style>
    </div>
  );
}

function ResultPanel({ result, onClose }) {
  if (!result) return null;
  const { alternative_route: route, purchase_order: po, agent_trace: trace } = result;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/70 backdrop-blur-sm px-4">
      <div className="w-full max-w-2xl rounded-lg border border-slate-800 bg-slate-900 shadow-2xl shadow-black/50">
        <div className="flex items-center justify-between border-b border-slate-800 px-5 py-4">
          <div>
            <h3 className="text-sm font-semibold text-slate-100">Reroute simulation complete</h3>
            <p className="text-xs font-mono text-slate-500">request_id: {result.request_id}</p>
          </div>
          <button
            onClick={onClose}
            className="rounded-md border border-slate-700 px-2 py-1 text-xs text-slate-400 hover:bg-slate-800 hover:text-slate-200 transition-colors"
          >
            Close
          </button>
        </div>

        <div className="max-h-[70vh] overflow-y-auto px-5 py-4 space-y-5">
          {/* Agent trace */}
          <div>
            <h4 className="text-[11px] font-mono uppercase tracking-widest text-slate-500 mb-2">
              Agent trace
            </h4>
            <ol className="space-y-1.5">
              {trace.map((step, i) => (
                <li key={i} className="flex gap-2 text-xs text-slate-400">
                  <span className="font-mono text-cyan-500">{String(i + 1).padStart(2, "0")}</span>
                  <span>{step}</span>
                </li>
              ))}
            </ol>
          </div>

          {/* Route summary */}
          <div>
            <h4 className="text-[11px] font-mono uppercase tracking-widest text-slate-500 mb-2">
              Alternative route
            </h4>
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
              <Stat label="Distance" value={`${route.total_distance_nm} nm`} />
              <Stat label="Delay" value={`${route.total_delay_hours} hrs`} />
              <Stat label="Risk score" value={route.risk_score} accent="text-amber-400" />
              <Stat label="Cost delta" value={`$${route.cost_delta_usd.toLocaleString()}`} />
            </div>
          </div>

          {/* Purchase order */}
          <div>
            <h4 className="text-[11px] font-mono uppercase tracking-widest text-slate-500 mb-2">
              Drafted purchase order
            </h4>
            <div className="rounded-md border border-slate-800 bg-slate-950/60 p-4">
              <div className="flex items-center justify-between">
                <span className="font-mono text-xs text-slate-500">PO ID</span>
                <span className="font-mono text-xs text-slate-300">{po.po_id}</span>
              </div>
              <div className="mt-3 grid grid-cols-2 gap-y-2 text-xs sm:grid-cols-3">
                <Field label="Supplier" value={po.supplier} />
                <Field label="Commodity" value={po.commodity} />
                <Field label="Volume" value={`${po.volume_barrels.toLocaleString()} bbl`} />
                <Field label="Unit price" value={`$${po.unit_price_usd}`} />
                <Field label="Total value" value={`$${po.total_value_usd.toLocaleString()}`} />
                <Field label="Incoterms" value={po.incoterms} />
                <Field label="Delivery window" value={po.delivery_window} />
                <Field
                  label="Status"
                  value={po.status}
                  valueClass="text-amber-400"
                />
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

function Stat({ label, value, accent = "text-slate-200" }) {
  return (
    <div className="rounded-md border border-slate-800 bg-slate-950/60 px-3 py-2">
      <p className="text-[10px] font-mono uppercase tracking-wider text-slate-500">{label}</p>
      <p className={`mt-0.5 text-sm font-semibold ${accent}`}>{value}</p>
    </div>
  );
}

function Field({ label, value, valueClass = "text-slate-300" }) {
  return (
    <div>
      <p className="text-[10px] font-mono uppercase tracking-wider text-slate-500">{label}</p>
      <p className={`text-xs font-medium ${valueClass}`}>{value}</p>
    </div>
  );
}

export default function Dashboard() {
  const [alerts, setAlerts] = useState([]);
  const [alertsLoading, setAlertsLoading] = useState(true);
  const [alertsError, setAlertsError] = useState(null);

  const [simLoading, setSimLoading] = useState(false);
  const [simError, setSimError] = useState(null);
  const [result, setResult] = useState(null);

  const fetchAlerts = useCallback(async () => {
    setAlertsLoading(true);
    setAlertsError(null);
    try {
      const { data } = await axios.get(`${API_BASE}/api/alerts`);
      setAlerts(data);
    } catch (err) {
      setAlertsError(err.message ?? "Failed to load alerts.");
    } finally {
      setAlertsLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchAlerts();
  }, [fetchAlerts]);

  const triggerReroute = async () => {
    setSimLoading(true);
    setSimError(null);
    try {
      const { data } = await axios.post(`${API_BASE}/api/simulate-reroute`, {
        origin_port: "Jebel Ali, UAE",
        destination_port: "Jawaharlal Nehru Port, India",
        commodity: "Crude Oil",
        volume_barrels: 1_000_000,
      });
      setResult(data);
    } catch (err) {
      setSimError(err.message ?? "Simulation failed.");
    } finally {
      setSimLoading(false);
    }
  };

  const criticalCount = alerts.filter((a) => a.risk_level === "CRITICAL").length;

  return (
    <div className="flex h-screen flex-col">
      {/* Top bar */}
      <header className="flex items-center justify-between border-b border-slate-800 bg-slate-950/80 px-5 py-3">
        <div className="flex items-center gap-2.5">
          <span className="h-2 w-2 rounded-full bg-cyan-400 animate-pulse" />
          <h1 className="text-sm font-semibold tracking-wide text-slate-100">
            GeoShield<span className="text-cyan-400">-Energy</span>
          </h1>
          <span className="text-[10px] font-mono uppercase tracking-widest text-slate-600 border-l border-slate-800 pl-2.5 ml-0.5">
            Command Center
          </span>
        </div>
        <div className="flex items-center gap-4 text-[11px] font-mono text-slate-500">
          {criticalCount > 0 && (
            <span className="flex items-center gap-1.5 text-rose-400">
              <StatusDot level="CRITICAL" /> {criticalCount} critical
            </span>
          )}
          <span>{new Date().toUTCString().slice(5, 22)} UTC</span>
        </div>
      </header>

      <div className="flex flex-1 gap-4 overflow-hidden p-4">
        {/* Sidebar: Live Alerts */}
        <aside className="flex w-80 shrink-0 flex-col rounded-lg border border-slate-800 bg-slate-950/40">
          <div className="flex items-center justify-between border-b border-slate-800 px-4 py-3">
            <h2 className="text-xs font-semibold uppercase tracking-widest text-slate-400">
              Live alerts
            </h2>
            <button
              onClick={fetchAlerts}
              className="text-[10px] font-mono text-cyan-500 hover:text-cyan-400 transition-colors"
            >
              refresh
            </button>
          </div>

          <div className="flex-1 space-y-2 overflow-y-auto p-3">
            {alertsLoading && (
              <p className="text-xs font-mono text-slate-600 px-1 py-4 text-center">
                Loading feed…
              </p>
            )}
            {alertsError && (
              <p className="text-xs text-rose-400 px-1 py-4 text-center">{alertsError}</p>
            )}
            {!alertsLoading && !alertsError && alerts.length === 0 && (
              <p className="text-xs font-mono text-slate-600 px-1 py-4 text-center">
                No active threats detected.
              </p>
            )}
            {alerts.map((alert) => (
              <AlertCard key={alert.id} alert={alert} />
            ))}
          </div>
        </aside>

        {/* Main: Map + Control panel */}
        <main className="flex flex-1 flex-col gap-4 overflow-hidden">
          <div className="flex-1 min-h-0">
            <MapPlaceholder activeRoute={result?.alternative_route} />
          </div>

          <div className="rounded-lg border border-slate-800 bg-slate-900/60 p-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h2 className="text-xs font-semibold uppercase tracking-widest text-slate-400">
                  Reroute control
                </h2>
                <p className="mt-1 text-xs text-slate-500">
                  Dispatches the Intel → Logistics → Procurement agent chain against current threat data.
                </p>
              </div>

              <button
                onClick={triggerReroute}
                disabled={simLoading}
                className="rounded-md bg-cyan-500 px-4 py-2 text-xs font-semibold uppercase tracking-wider text-slate-950 hover:bg-cyan-400 disabled:cursor-not-allowed disabled:bg-slate-700 disabled:text-slate-400 transition-colors"
              >
                {simLoading ? "Simulating…" : "Trigger autonomous reroute"}
              </button>
            </div>

            {simError && (
              <p className="mt-3 text-xs text-rose-400">{simError}</p>
            )}
          </div>
        </main>
      </div>

      <ResultPanel result={result} onClose={() => setResult(null)} />
    </div>
  );
}
