import { useEffect, useState } from "react";
import { API_BASE, STATUS_LABELS } from "./api.js";
import PackageMap from "./PackageMap.jsx";
import { Link, navigate } from "./router.jsx";

const STATUS_HEADLINES = {
  CREATED: "Waiting for pickup",
  PICKED_UP: "Picked up",
  IN_TRANSIT: "On its way",
  AT_HUB: "At a sorting centre",
  OUT_FOR_DELIVERY: "Out for delivery",
  DELIVERED: "Delivered",
};

// The public API doesn't expose internal stage fields; work out what the map needs from events.
function publicStage(tracking, legs) {
  if (tracking.status === "DELIVERED") return { stage: "DONE", current_leg: (legs?.length ?? 1) - 1 };
  const last = [...tracking.events].reverse().find((e) => e.vehicle);
  const legIndex = Math.max(0, legs?.findIndex((leg) => last && last.vehicle.endsWith(leg.vehicle_id)) ?? 0);
  const kind = tracking.events.at(-1)?.kind;
  const stage = { ARRIVED_FACILITY: "ARRIVED", SORTED: "SORTED", LOADED: "LOADED" }[kind] ?? "DRIVING";
  return { stage, current_leg: legIndex };
}

const sameSpot = (a, b) => Math.abs(a.latitude - b.latitude) < 1e-6 && Math.abs(a.longitude - b.longitude) < 1e-6;
const formatTime = (iso) => new Date(iso).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });

function SearchForm({ initial }) {
  const [value, setValue] = useState(initial);
  useEffect(() => setValue(initial), [initial]);
  return (
    <form className="track-search" role="search" onSubmit={(e) => {
      e.preventDefault();
      const number = value.trim();
      if (number) navigate(`/track/${encodeURIComponent(number)}`);
    }}>
      <label htmlFor="tracking-input" className="visually-hidden">Tracking number</label>
      <input id="tracking-input" value={value} onChange={(e) => setValue(e.target.value)}
        placeholder="Enter tracking number, e.g. DEMO-001" autoComplete="off" spellCheck={false} />
      <button type="submit" className="btn-primary">Track</button>
    </form>
  );
}

function RouteSteps({ tracking }) {
  // A stop counts as reached once a GPS fix was recorded exactly there.
  return (
    <ol className="route-steps">
      {tracking.planned_route.map((stop) => {
        const reached = tracking.events.some((e) => sameSpot(e, stop));
        return (
          <li key={stop.name} className={reached ? "reached" : ""}>
            <span className="step-dot" aria-hidden="true" />
            <span className="step-name">{stop.is_hub ? `Sorting centre ${stop.name.replace("Hub ", "")}` : stop.name}</span>
            <span className="visually-hidden">{reached ? "(reached)" : "(not yet)"}</span>
          </li>
        );
      })}
    </ol>
  );
}

function TrackingResult({ tracking, live, routeLegs }) {
  const [follow, setFollow] = useState(false);
  const percent = Math.min(100, Math.round((tracking.route_progress_km / tracking.route_length_km) * 100));
  const latest = tracking.events.at(-1);
  // Shape the public data like dashboard data so the shared map component can draw it.
  const pkg = { ...tracking, id: tracking.tracking_number, ...publicStage(tracking, routeLegs) };
  const track = tracking.events.map((e, i) => ({ ...e, id: i, label: e.message }));

  return (
    <>
      <section className="panel track-summary">
        <div className="track-head">
          <div>
            <p className="eyebrow">TRACKING NUMBER</p>
            <h2 className="track-number">{tracking.tracking_number}</h2>
          </div>
          <span className={`status-pill ${live ? "online" : ""}`} role="status">
            <span className="status-dot" aria-hidden="true" />{live ? "Live updates" : "Reconnecting…"}
          </span>
        </div>
        <p className={`track-status status-text-${tracking.status.toLowerCase()}`}>{STATUS_HEADLINES[tracking.status] ?? tracking.status}</p>
        <p className="track-route">{tracking.origin} → {tracking.destination}</p>
        {latest && <p className="track-latest">{latest.message} · {formatTime(latest.recorded_at)}</p>}
        {(tracking.current_vehicle || tracking.next_stop) && (
          <dl className="track-facts">
            {tracking.current_vehicle && (
              <div><dt>Vehicle</dt><dd>{tracking.current_vehicle.replace(/^./, (c) => c.toUpperCase())}</dd></div>
            )}
            {tracking.next_stop && (
              <div><dt>Next stop</dt><dd>{tracking.next_stop.replace(/^./, (c) => c.toUpperCase())}</dd></div>
            )}
            {tracking.km_to_next_stop != null && (
              <div><dt>Distance</dt><dd>{Math.round(tracking.km_to_next_stop)} km by road</dd></div>
            )}
          </dl>
        )}
        <div className="progress progress-lg" role="progressbar" aria-valuemin={0} aria-valuemax={100} aria-valuenow={percent}
          aria-label="Journey progress">
          <div className="progress-bar" style={{ width: `${percent}%` }} />
        </div>
        <p className="progress-label">{Math.round(tracking.route_progress_km)} of {Math.round(tracking.route_length_km)} km</p>
        <RouteSteps tracking={tracking} />
      </section>

      <div className="track-grid">
        <section className="panel">
          <p className="eyebrow">HISTORY</p>
          <h2 className="section-title">Shipment updates</h2>
          {tracking.events.length === 0 ? (
            <p className="muted">No updates yet. The package hasn’t been picked up.</p>
          ) : (
            <ol className="timeline">
              {[...tracking.events].reverse().map((e, i) => (
                <li key={`${e.recorded_at}-${i}`} className={`timeline-item kind-${e.kind.toLowerCase()}`}>
                  <span className="timeline-dot" aria-hidden="true" />
                  <div>
                    <p className="timeline-message">{e.message}</p>
                    {e.vehicle && e.kind !== "LOADED" && <p className="timeline-vehicle">{e.vehicle}</p>}
                    <p className="timeline-time">{formatTime(e.recorded_at)}</p>
                  </div>
                </li>
              ))}
            </ol>
          )}
        </section>
        <section className="panel">
          <p className="eyebrow">ROUTE</p>
          <h2 className="section-title">Where it is now</h2>
          {tracking.status !== "DELIVERED" && tracking.events.length > 0 && (
            <label className="follow-toggle">
              <input type="checkbox" checked={follow} onChange={(e) => setFollow(e.target.checked)} />
              Follow vehicle
            </label>
          )}
          <PackageMap packages={[pkg]} tracks={{ [pkg.id]: track }} selectedId={pkg.id} onSelect={() => {}}
            routeLegs={routeLegs} follow={follow && tracking.status !== "DELIVERED"} />
        </section>
      </div>
    </>
  );
}

export default function TrackingPage({ trackingNumber }) {
  const [state, setState] = useState({ phase: trackingNumber ? "loading" : "idle" });
  const [live, setLive] = useState(false);
  const [routeLegs, setRouteLegs] = useState(null);

  useEffect(() => {
    if (!trackingNumber) {
      setState({ phase: "idle" });
      return undefined;
    }
    let cancelled = false;
    setState({ phase: "loading" });
    const encoded = encodeURIComponent(trackingNumber);
    let source;

    fetch(`${API_BASE}/api/track/${encoded}`)
      .then(async (response) => {
        if (cancelled) return;
        if (response.status === 404) return setState({ phase: "not-found" });
        if (!response.ok) throw new Error();
        setState({ phase: "found", tracking: await response.json() });
        if (cancelled) return;
        fetch(`${API_BASE}/api/track/${encoded}/route`)
          .then((r) => (r.ok ? r.json() : []))
          .then((legs) => !cancelled && setRouteLegs(legs))
          .catch(() => {});
        // Only this package's updates are streamed to the public page.
        source = new EventSource(`${API_BASE}/api/track/${encoded}/events`);
        source.onopen = () => setLive(true);
        source.onerror = () => setLive(false);
        source.addEventListener("tracking", (e) => setState({ phase: "found", tracking: JSON.parse(e.data) }));
      })
      .catch(() => !cancelled && setState({ phase: "error" }));

    return () => {
      cancelled = true;
      source?.close();
      setRouteLegs(null);
      setLive(false);
    };
  }, [trackingNumber]);

  useEffect(() => {
    document.title = trackingNumber ? `${trackingNumber} · Package Tracker` : "Track a package · Package Tracker";
  }, [trackingNumber]);

  return (
    <main className="page">
      <header className="topbar">
        <Link to="/" className="brand-link">
          <div className="brand-mark">PT</div>
          <div><p className="eyebrow">LOGISTICS DEMO</p><h1>Package Tracker</h1></div>
        </Link>
        <nav className="topnav"><Link to="/">Dashboard</Link></nav>
      </header>
      <section className="intro track-intro">
        <p className="eyebrow">PUBLIC TRACKING</p>
        <h2>Where is my package?</h2>
        <SearchForm initial={trackingNumber} />
      </section>

      {state.phase === "loading" && <p className="muted" aria-live="polite">Looking up {trackingNumber}…</p>}
      {state.phase === "not-found" && (
        <section className="panel empty-state" role="alert">
          <div className="empty-icon">?</div>
          <h3>No package found for “{trackingNumber}”</h3>
          <p>Check the number for typos. Tracking numbers look like DEMO-001.</p>
        </section>
      )}
      {state.phase === "error" && (
        <section className="panel empty-state" role="alert">
          <h3>Tracking is unavailable right now</h3>
          <p>We couldn’t reach the tracking service. Try again in a moment.</p>
        </section>
      )}
      {state.phase === "found" && <TrackingResult tracking={state.tracking} live={live} routeLegs={routeLegs} />}
    </main>
  );
}
