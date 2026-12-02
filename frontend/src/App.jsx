import { useCallback, useEffect, useState } from "react";
import { API_BASE, apiFetch, errorMessage, journeyLine, jsonBody, STATUS_LABELS } from "./api.js";
import PackageMap from "./PackageMap.jsx";
import { Link } from "./router.jsx";

function NewPackageForm({ cities, onCreated }) {
  const [trackingNumber, setTrackingNumber] = useState("");
  const [description, setDescription] = useState("");
  const [origin, setOrigin] = useState("");
  const [destination, setDestination] = useState("");
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);

  async function handleSubmit(event) {
    event.preventDefault();
    setSaving(true);
    setError("");
    try {
      const response = await apiFetch("/api/packages", jsonBody("POST", {
        tracking_number: trackingNumber.trim(),
        description: description.trim() || null,
        origin,
        destination,
      }));
      if (!response.ok) throw new Error(await errorMessage(response));
      onCreated(await response.json());
      setTrackingNumber("");
      setDescription("");
      setOrigin("");
      setDestination("");
    } catch (err) {
      setError(err.message === "Failed to fetch" ? "Could not reach the API" : err.message);
    } finally {
      setSaving(false);
    }
  }

  return (
    <form className="new-package" onSubmit={handleSubmit}>
      <label>
        <span>Tracking number</span>
        <input value={trackingNumber} onChange={(e) => setTrackingNumber(e.target.value)}
          placeholder="e.g. PKG-1042" required minLength={3} maxLength={80} />
      </label>
      <label>
        <span>Description <em>(optional)</em></span>
        <input value={description} onChange={(e) => setDescription(e.target.value)}
          placeholder="e.g. Books for Anna" maxLength={255} />
      </label>
      <label>
        <span>From</span>
        <select value={origin} required onChange={(e) => {
          setOrigin(e.target.value);
          if (e.target.value === destination) setDestination("");
        }}>
          <option value="" disabled>Choose city</option>
          {cities.map((c) => <option key={c} value={c}>{c}</option>)}
        </select>
      </label>
      <label>
        <span>To</span>
        <select value={destination} onChange={(e) => setDestination(e.target.value)} required>
          <option value="" disabled>Choose city</option>
          {cities.filter((c) => c !== origin).map((c) => <option key={c} value={c}>{c}</option>)}
        </select>
      </label>
      <button type="submit" className="btn-primary" disabled={saving}>
        {saving ? "Planning route…" : "Add package"}
      </button>
      {error && <p className="form-error" role="alert">{error}</p>}
    </form>
  );
}

export default function App({ user, onSignOut }) {
  const [connection, setConnection] = useState("connecting"); // connecting | live | offline
  const [packages, setPackages] = useState([]);
  const [tracks, setTracks] = useState({});
  const [selectedId, setSelectedId] = useState(null);
  const [simulatingId, setSimulatingId] = useState(null);
  const [simulateError, setSimulateError] = useState("");
  const [cities, setCities] = useState([]);
  const [simulation, setSimulation] = useState({ running: false, interval_seconds: 2 });
  const [togglingSimulation, setTogglingSimulation] = useState(false);
  const [routes, setRoutes] = useState({}); // package id -> road legs with coordinates
  const [follow, setFollow] = useState(false);

  // Add a new package or replace an existing one with fresher data.
  const upsertPackage = useCallback((pkg) => {
    setPackages((current) => (current.some((p) => p.id === pkg.id)
      ? current.map((p) => (p.id === pkg.id ? pkg : p))
      : [pkg, ...current]));
  }, []);

  // Append a GPS fix once, even if it arrives both as an API response and as a live event.
  const addLocation = useCallback((location) => {
    setTracks((current) => {
      const track = current[location.package_id] ?? [];
      if (track.some((l) => l.id === location.id)) return current;
      return { ...current, [location.package_id]: [...track, location] };
    });
  }, []);

  // Full snapshot: used on first load and after every reconnect, to catch up on missed events.
  const loadAll = useCallback(async () => {
    try {
      const response = await apiFetch("/api/packages");
      if (!response.ok) throw new Error("Could not load packages");
      const items = await response.json();
      const entries = await Promise.all(items.map((item) =>
        apiFetch(`/api/tracking/${item.id}/locations`)
          .then((r) => (r.ok ? r.json() : []))
          .then((locations) => [item.id, locations])
          .catch(() => [item.id, []])
      ));
      setPackages(items);
      setTracks(Object.fromEntries(entries));
    } catch {
      /* the connection indicator already shows the API is unreachable */
    }
  }, []);

  useEffect(() => {
    apiFetch("/api/cities")
      .then((response) => (response.ok ? response.json() : []))
      .then(setCities)
      .catch(() => setCities([]));

    // Live updates via Server-Sent Events. EventSource reconnects by itself after an error.
    // withCredentials: send the session cookie to the API (a different port = cross-origin).
    const source = new EventSource(`${API_BASE}/api/events`, { withCredentials: true });
    source.onopen = () => {
      setConnection("live");
      loadAll();
    };
    source.onerror = () => {
      setConnection("offline");
      // A rejected stream (e.g. signed out elsewhere) is not retried by the browser: check why.
      if (source.readyState === EventSource.CLOSED) apiFetch("/api/auth/me");
    };
    source.addEventListener("simulation", (e) => setSimulation(JSON.parse(e.data)));
    source.addEventListener("package", (e) => {
      const pkg = JSON.parse(e.data);
      upsertPackage(pkg);
      setTracks((current) => (current[pkg.id] ? current : { ...current, [pkg.id]: [] }));
    });
    source.addEventListener("location", (e) => {
      const { package: pkg, location } = JSON.parse(e.data);
      upsertPackage(pkg);
      addLocation(location);
    });
    return () => source.close();
  }, [loadAll, upsertPackage, addLocation]);

  function handleCreated(pkg) {
    upsertPackage(pkg);
    setTracks((current) => (current[pkg.id] ? current : { ...current, [pkg.id]: [] }));
    setSelectedId(pkg.id);
  }

  async function simulate(pkg) {
    setSimulatingId(pkg.id);
    setSimulateError("");
    try {
      const response = await apiFetch(`/api/tracking/${pkg.id}/simulate`, { method: "POST" });
      if (!response.ok) throw new Error(await errorMessage(response));
      const { package: updated, location } = await response.json();
      upsertPackage(updated);
      addLocation(location);
      setSelectedId(pkg.id);
    } catch (err) {
      setSimulateError(`${pkg.tracking_number}: ${err.message === "Failed to fetch" ? "could not reach the API" : err.message}`);
    } finally {
      setSimulatingId(null);
    }
  }

  async function toggleSimulation() {
    setTogglingSimulation(true);
    setSimulateError("");
    try {
      const response = await apiFetch("/api/simulation", jsonBody("PUT", { running: !simulation.running }));
      if (!response.ok) throw new Error(await errorMessage(response));
      setSimulation(await response.json());
    } catch (err) {
      setSimulateError(`Auto-simulation: ${err.message === "Failed to fetch" ? "could not reach the API" : err.message}`);
    } finally {
      setTogglingSimulation(false);
    }
  }

  // Load the selected package's roads once (they never change).
  useEffect(() => {
    if (!selectedId || routes[selectedId]) return;
    apiFetch(`/api/packages/${selectedId}/route`)
      .then((response) => (response.ok ? response.json() : []))
      .then((legs) => setRoutes((current) => ({ ...current, [selectedId]: legs })))
      .catch(() => {});
  }, [selectedId, routes]);

  const activeCount = packages.filter((p) => p.status !== "DELIVERED").length;
  const connectionLabel = { connecting: "Connecting…", live: "Live", offline: "Offline · reconnecting" }[connection];

  return (
    <main className="page">
      <header className="topbar">
        <div className="brand-mark">PT</div>
        <div><p className="eyebrow">LOGISTICS DEMO</p><h1>Package Tracker</h1></div>
        <nav className="topnav">
          <Link to="/track">Track a package</Link>
          <span className="user-chip" title="Signed in">{user.username}</span>
          <button type="button" className="link-button" onClick={onSignOut}>Sign out</button>
        </nav>
        <span className={`status-pill ${connection === "live" ? "online" : ""}`} role="status">
          <span className="status-dot" aria-hidden="true" />{connectionLabel}
        </span>
      </header>
      <section className="intro">
        <p className="eyebrow">SHIPMENT OVERVIEW</p>
        <h2>Track packages in one place.</h2>
        <p>Send a package between German cities, simulate GPS updates and follow it through the sorting hubs on the map.</p>
      </section>
      <section className="panel">
        <div className="section-heading">
          <div><p className="eyebrow">YOUR SHIPMENTS</p><h2>Packages</h2></div>
          <span className="count">{packages.length} total</span>
        </div>
        <NewPackageForm cities={cities} onCreated={handleCreated} />
        {simulateError && <p className="form-error" role="alert">{simulateError}</p>}
        {packages.length === 0 ? (
          <div className="empty-state">
            <div className="empty-icon">⌖</div><h3>No packages yet</h3>
            <p>Add your first package with the form above.</p>
          </div>
        ) : (
          <ul className="package-list">
            {packages.map((item) => {
              const isSelected = item.id === selectedId;
              const delivered = item.status === "DELIVERED";
              const percent = Math.min(100, Math.round((item.route_progress_km / item.route_length_km) * 100));
              return (
                <li key={item.id} className={isSelected ? "selected" : ""}>
                  <button type="button" className="package-row" aria-pressed={isSelected}
                    onClick={() => setSelectedId(isSelected ? null : item.id)}>
                    <div className="package-info">
                      <strong>{item.tracking_number}</strong>
                      <p>{item.origin} → {item.destination}{item.description ? ` · ${item.description}` : ""}</p>
                      <p className="journey-line">{journeyLine(item)}</p>
                      <div className="progress" title={`${Math.round(item.route_progress_km)} of ${Math.round(item.route_length_km)} km`}>
                        <div className="progress-bar" style={{ width: `${percent}%` }} />
                      </div>
                      <p className="progress-label">{Math.round(item.route_progress_km)} / {Math.round(item.route_length_km)} km</p>
                    </div>
                    <span className={`package-status status-${item.status.toLowerCase()}`}>{STATUS_LABELS[item.status] ?? item.status}</span>
                  </button>
                  <button type="button" className="btn-secondary" disabled={delivered || simulatingId === item.id}
                    onClick={() => simulate(item)}>
                    {delivered ? "Delivered" : simulatingId === item.id ? "Simulating…" : "Simulate GPS"}
                  </button>
                </li>
              );
            })}
          </ul>
        )}
      </section>
      <section className="panel map-panel">
        <div className="section-heading">
          <div><p className="eyebrow">LIVE MAP</p><h2>Package locations</h2></div>
          <div className="sim-controls">
            <span className="count">
              {simulation.running
                ? `Moving ${activeCount} ${activeCount === 1 ? "package" : "packages"} every ${simulation.interval_seconds} s`
                : selectedId ? "Showing route · click again to clear" : "Select a package to see its route"}
            </span>
            <button type="button" className={simulation.running ? "btn-secondary" : "btn-primary"}
              onClick={toggleSimulation} disabled={togglingSimulation || connection !== "live"}
              aria-pressed={simulation.running}>
              {simulation.running ? "Pause auto-simulation" : "Start auto-simulation"}
            </button>
          </div>
        </div>
        {selectedId && (
          <label className="follow-toggle">
            <input type="checkbox" checked={follow} onChange={(e) => setFollow(e.target.checked)} />
            Follow vehicle
          </label>
        )}
        <PackageMap packages={packages} tracks={tracks} selectedId={selectedId} onSelect={setSelectedId}
          routeLegs={selectedId ? routes[selectedId] : null} follow={follow && Boolean(selectedId)} />
      </section>
    </main>
  );
}
