import { useEffect } from "react";
import { CircleMarker, MapContainer, Polyline, Popup, TileLayer, Tooltip, useMap } from "react-leaflet";
import "leaflet/dist/leaflet.css";

const GERMANY = [[47.27, 5.87], [55.06, 15.04]];
const toLatLng = (p) => [p.latitude, p.longitude];
const GREEN = "#246b50";
const ORANGE = "#e2731d";

// Zooms to the selected package's planned route, or to the whole country.
function FitView({ points }) {
  const map = useMap();
  const key = JSON.stringify(points);
  useEffect(() => {
    if (points.length > 1) map.fitBounds(points, { padding: [40, 40], maxZoom: 11 });
    else map.fitBounds(GERMANY);
  }, [key]); // eslint-disable-line react-hooks/exhaustive-deps
  return null;
}

export default function PackageMap({ packages, tracks, selectedId, onSelect }) {
  const selected = packages.find((p) => p.id === selectedId);
  const selectedTrack = selected ? tracks[selected.id] ?? [] : [];
  const plannedRoute = selected?.planned_route ?? [];
  const withLocations = packages.filter((p) => tracks[p.id]?.length);

  return (
    <div className="map-shell">
      <MapContainer bounds={GERMANY} zoomSnap={0.25} scrollWheelZoom className="map">
        <TileLayer
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
        />
        <FitView points={plannedRoute.map(toLatLng)} />

        {/* Planned route: where the package will go */}
        {plannedRoute.length > 1 && (
          <Polyline positions={plannedRoute.map(toLatLng)}
            pathOptions={{ color: "#6b7972", weight: 2, opacity: 0.7, dashArray: "4 8" }} />
        )}
        {plannedRoute.map((w) => (
          <CircleMarker key={w.name} center={toLatLng(w)} radius={w.is_hub ? 6 : 5}
            pathOptions={{ color: "#4e5c55", weight: 2, fillColor: w.is_hub ? "#4e5c55" : "#fff", fillOpacity: 1 }}>
            <Tooltip direction="top" offset={[0, -6]}>{w.is_hub ? `${w.name} (sorting hub)` : w.name}</Tooltip>
          </CircleMarker>
        ))}

        {/* Travelled path: where the package has actually been */}
        {selectedTrack.length > 1 && (
          <Polyline positions={selectedTrack.map(toLatLng)} pathOptions={{ color: GREEN, weight: 4 }} />
        )}
        {selectedTrack.slice(0, -1).map((loc) => (
          <CircleMarker key={loc.id} center={toLatLng(loc)} radius={3}
            pathOptions={{ color: GREEN, fillColor: "#fff", fillOpacity: 1, weight: 2 }}>
            <Tooltip>{loc.label ? `${loc.label} · ` : ""}{new Date(loc.recorded_at).toLocaleString()}</Tooltip>
          </CircleMarker>
        ))}

        {/* Latest position of every package */}
        {withLocations.map((p) => {
          const latest = tracks[p.id].at(-1);
          const isSelected = p.id === selectedId;
          return (
            <CircleMarker key={p.id} center={toLatLng(latest)} radius={isSelected ? 10 : 7}
              eventHandlers={{ click: () => onSelect(p.id) }}
              pathOptions={{ color: "#fff", weight: 2, fillColor: isSelected ? ORANGE : GREEN, fillOpacity: 1 }}>
              <Popup>
                <strong>{p.tracking_number}</strong><br />
                {p.origin} → {p.destination}<br />
                {p.status.replace("_", " ")}{latest.label ? ` · ${latest.label}` : ""}<br />
                <small>Last seen {new Date(latest.recorded_at).toLocaleString()}</small>
              </Popup>
            </CircleMarker>
          );
        })}
      </MapContainer>
      {withLocations.length === 0 && !selected && (
        <div className="map-overlay">No GPS positions yet. Click <strong>Simulate GPS</strong> on a package to add one.</div>
      )}
    </div>
  );
}
