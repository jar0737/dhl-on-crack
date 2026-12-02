import { useEffect, useState } from "react";
import PackageMap from "./PackageMap.jsx";

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000";

// Turns a FastAPI error response into a readable message.
async function errorMessage(response) {
  try {
    const body = await response.json();
    if (typeof body.detail === "string") return body.detail;
    if (Array.isArray(body.detail)) return body.detail.map((d) => d.msg).join(", ");
  } catch { /* not JSON */ }
  return `Request failed (${response.status})`;
}

const STATUS_LABELS = {
  CREATED: "Created",
  PICKED_UP: "Picked up",
  IN_TRANSIT: "In transit",
  AT_HUB: "At hub",
  DELIVERED: "Delivered",
};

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
      const response = await fetch(`${API_BASE}/api/packages`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          tracking_number: trackingNumber.trim(),
          description: description.trim() || null,
          origin,
          destination,
        }),
      });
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
        {saving ? "Adding…" : "Add package"}
      </button>
      {error && <p className="form-error" role="alert">{error}</p>}
    </form>
  );
}

export default function App() {
  const [apiStatus, setApiStatus] = useState("Checking...");
  const [packages, setPackages] = useState([]);
  const [tracks, setTracks] = useState({});
  const [selectedId, setSelectedId] = useState(null);
  const [simulatingId, setSimulatingId] = useState(null);
  const [simulateError, setSimulateError] = useState("");
  const [cities, setCities] = useState([]);

  useEffect(() => {
    fetch(`${API_BASE}/health`)
      .then((response) => {
        if (!response.ok) throw new Error("API request failed");
        return response.json();
      })
      .then((data) => setApiStatus(data.status))
      .catch(() => setApiStatus("Unavailable"));

    fetch(`${API_BASE}/api/cities`)
      .then((response) => (response.ok ? response.json() : []))
      .then(setCities)
      .catch(() => setCities([]));

    fetch(`${API_BASE}/api/packages`)
      .then((response) => {
        if (!response.ok) throw new Error("Could not load packages");
        return response.json();
      })
      .then(async (items) => {
        setPackages(items);
        const entries = await Promise.all(items.map((item) =>
          fetch(`${API_BASE}/api/tracking/${item.id}/locations`)
            .then((response) => (response.ok ? response.json() : []))
            .then((locations) => [item.id, locations])
            .catch(() => [item.id, []])
        ));
        setTracks(Object.fromEntries(entries));
      })
      .catch(() => setPackages([]));
  }, []);

  function handleCreated(pkg) {
    setPackages((current) => [pkg, ...current]);
    setTracks((current) => ({ ...current, [pkg.id]: [] }));
    setSelectedId(pkg.id);
  }

  async function simulate(pkg) {
    setSimulatingId(pkg.id);
    setSimulateError("");
    try {
      const response = await fetch(`${API_BASE}/api/tracking/${pkg.id}/simulate`, { method: "POST" });
      if (!response.ok) throw new Error(await errorMessage(response));
      const { package: updated, location } = await response.json();
      setTracks((current) => ({ ...current, [pkg.id]: [...(current[pkg.id] ?? []), location] }));
      setPackages((current) => current.map((p) => (p.id === pkg.id ? updated : p)));
      setSelectedId(pkg.id);
    } catch (err) {
      setSimulateError(`${pkg.tracking_number}: ${err.message === "Failed to fetch" ? "could not reach the API" : err.message}`);
    } finally {
      setSimulatingId(null);
    }
  }

  return (
    <main className="page">
      <header className="topbar">
        <div className="brand-mark">PT</div>
        <div><p className="eyebrow">LOGISTICS DEMO</p><h1>Package Tracker</h1></div>
        <span className={`status-pill ${apiStatus === "ok" ? "online" : ""}`}>API: {apiStatus}</span>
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
          <span className="count">{selectedId ? "Showing route · click again to clear" : "Select a package to see its route"}</span>
        </div>
        <PackageMap packages={packages} tracks={tracks} selectedId={selectedId} onSelect={setSelectedId} />
      </section>
    </main>
  );
}
