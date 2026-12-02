import { useEffect } from "react";
import { CircleMarker, MapContainer, Polyline, Popup, TileLayer, Tooltip, useMap } from "react-leaflet";
import "leaflet/dist/leaflet.css";
import { drivenPath } from "./mapUtils.js";

const GERMANY = [[47.27, 5.87], [55.06, 15.04]];
const toLatLng = (p) => [p.latitude, p.longitude];
const GREEN = "#246b50";
const ORANGE = "#e2731d";

// Rough distance in km between two [lat, lng] points (plenty for choosing a zoom level).
function distanceKm(a, b) {
  const k = Math.cos((a[0] * Math.PI) / 180);
  return Math.hypot((b[0] - a[0]) * 111, (b[1] - a[1]) * 111 * k);
}

// Zoom so one simulation step stays on screen: street level for vans, motorway level for trucks.
function followZoom(stepKm) {
  if (stepKm > 12) return 10;
  if (stepKm > 4) return 12;
  return 14;
}

// Zooms to the selected package's route, or to the whole country.
function FitView({ points }) {
  const map = useMap();
  const key = points.length ? `${points.length}:${points[0]}:${points.at(-1)}` : "";
  useEffect(() => {
    if (points.length > 1) map.fitBounds(points, { padding: [40, 40], maxZoom: 11 });
    else map.fitBounds(GERMANY);
  }, [key]); // eslint-disable-line react-hooks/exhaustive-deps
  return null;
}

// Keeps the vehicle in view while "follow" is on, zoomed to how fast it moves.
function FollowVehicle({ position, previous }) {
  const map = useMap();
  const key = position ? position.join(",") : "";
  useEffect(() => {
    if (!position) return;
    const zoom = followZoom(previous ? distanceKm(previous, position) : 0);
    // Glide for small moves; jump when the view changes a lot, so tiles have time to load.
    const smooth = zoom === map.getZoom() && map.getBounds().pad(-0.1).contains(position);
    map.setView(position, zoom, { animate: smooth, duration: 0.8 });
  }, [key]); // eslint-disable-line react-hooks/exhaustive-deps
  return null;
}

export default function PackageMap({ packages, tracks, selectedId, onSelect, routeLegs, follow = false }) {
  const selected = packages.find((p) => p.id === selectedId);
  const selectedTrack = selected ? tracks[selected.id] ?? [] : [];
  const latest = selectedTrack.length ? toLatLng(selectedTrack.at(-1)) : null;
  const previous = selectedTrack.length > 1 ? toLatLng(selectedTrack.at(-2)) : null;
  const plannedRoute = selected?.planned_route ?? [];
  const hasRoads = Boolean(selected && routeLegs?.length);
  const withLocations = packages.filter((p) => tracks[p.id]?.length);
  const driven = hasRoads ? drivenPath(routeLegs, selected, latest) : selectedTrack.map(toLatLng);
  const fitPoints = hasRoads ? routeLegs.flatMap((leg) => leg.coordinates) : plannedRoute.map(toLatLng);

  return (
    <div className="map-shell">
      <MapContainer bounds={GERMANY} zoomSnap={0.25} scrollWheelZoom className="map">
        <TileLayer
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
        />
        {follow && latest ? <FollowVehicle position={latest} previous={previous} /> : <FitView points={fitPoints} />}

        {/* Planned journey: real roads per vehicle leg, or straight lines for old packages */}
        {hasRoads
          ? routeLegs.map((leg) => (
            <Polyline key={leg.seq} positions={leg.coordinates}
              pathOptions={{ color: "#6b7972", weight: 3, opacity: 0.55, dashArray: leg.vehicle_type === "LINEHAUL_TRUCK" ? "10 8" : "4 7" }}>
              <Tooltip sticky>{leg.vehicle_type.replace("_", " ").toLowerCase()} {leg.vehicle_id}{leg.source === "straight" ? " (no road data)" : ""}</Tooltip>
            </Polyline>
          ))
          : plannedRoute.length > 1 && (
            <Polyline positions={plannedRoute.map(toLatLng)}
              pathOptions={{ color: "#6b7972", weight: 2, opacity: 0.7, dashArray: "4 8" }} />
          )}
        {plannedRoute.map((w) => (
          <CircleMarker key={w.name} center={toLatLng(w)} radius={w.is_hub ? 6 : 5}
            pathOptions={{ color: "#4e5c55", weight: 2, fillColor: w.is_hub ? "#4e5c55" : "#fff", fillOpacity: 1 }}>
            <Tooltip direction="top" offset={[0, -6]}>{w.is_hub ? `${w.name} (sorting centre)` : w.name}</Tooltip>
          </CircleMarker>
        ))}

        {/* Driven so far */}
        {driven.length > 1 && <Polyline positions={driven} pathOptions={{ color: GREEN, weight: 5, opacity: 0.9 }} />}
        {selectedTrack.slice(0, -1).map((loc) => (
          <CircleMarker key={loc.id} center={toLatLng(loc)} radius={2.5}
            pathOptions={{ color: GREEN, fillColor: "#fff", fillOpacity: 1, weight: 1.5 }}>
            <Tooltip>{loc.label ? `${loc.label} · ` : ""}{new Date(loc.recorded_at).toLocaleString()}</Tooltip>
          </CircleMarker>
        ))}

        {/* Latest position of every package */}
        {withLocations.map((p) => {
          const last = tracks[p.id].at(-1);
          const isSelected = p.id === selectedId;
          return (
            <CircleMarker key={p.id} center={toLatLng(last)} radius={isSelected ? 10 : 7}
              eventHandlers={{ click: () => onSelect(p.id) }}
              pathOptions={{ color: "#fff", weight: 2, fillColor: isSelected ? ORANGE : GREEN, fillOpacity: 1 }}>
              <Popup>
                <strong>{p.tracking_number}</strong><br />
                {p.origin} → {p.destination}<br />
                {p.status.replaceAll("_", " ")}{last.label ? ` · ${last.label}` : ""}<br />
                {last.vehicle_id && <>Vehicle {last.vehicle_id}<br /></>}
                <small>Last seen {new Date(last.recorded_at).toLocaleString()}</small>
              </Popup>
            </CircleMarker>
          );
        })}
      </MapContainer>
      {withLocations.length === 0 && !selected && (
        <div className="map-overlay">No GPS positions yet. Start auto-simulation or click <strong>Simulate GPS</strong> on a package.</div>
      )}
    </div>
  );
}
