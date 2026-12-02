
import { useEffect, useState } from "react";
import PackageMap from "./PackageMap.jsx";

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000";

export default function App() {
  const [apiStatus, setApiStatus] = useState("Checking...");
  const [packages, setPackages] = useState([]);
  const [tracks, setTracks] = useState({});
  const [selectedId, setSelectedId] = useState(null);

  useEffect(() => {
    fetch(`${API_BASE}/health`)
      .then((response) => {
        if (!response.ok) throw new Error("API request failed");
        return response.json();
      })
      .then((data) => setApiStatus(data.status))
      .catch(() => setApiStatus("Unavailable"));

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
        <p>This starter dashboard will grow into a geospatial tracking interface powered by simulated GPS updates.</p>
      </section>
      <section className="panel">
        <div className="section-heading">
          <div><p className="eyebrow">YOUR SHIPMENTS</p><h2>Packages</h2></div>
          <span className="count">{packages.length} total</span>
        </div>
        {packages.length === 0 ? (
          <div className="empty-state">
            <div className="empty-icon">⌖</div><h3>No packages yet</h3>
            <p>Create a package through the API docs at localhost:8000/docs.</p>
          </div>
        ) : (
          <ul className="package-list">
            {packages.map((item) => <li key={item.id}>
              <button type="button" className={`package-row ${item.id === selectedId ? "selected" : ""}`}
                aria-pressed={item.id === selectedId}
                onClick={() => setSelectedId(item.id === selectedId ? null : item.id)}>
                <div>
                  <strong>{item.tracking_number}</strong>
                  <p>{item.description || "No description"} · {tracks[item.id]?.length ?? 0} GPS points</p>
                </div>
                <span className="package-status">{item.status}</span>
              </button>
            </li>)}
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
