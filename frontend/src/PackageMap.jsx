import { useEffect } from "react";
import { CircleMarker, MapContainer, Polyline, Popup, TileLayer, Tooltip, useMap } from "react-leaflet";
import "leaflet/dist/leaflet.css";

const BERLIN = [52.52, 13.405];
const toLatLng = (loc) => [loc.latitude, loc.longitude];

// Pans/zooms the map to the selected package's track, or to all latest positions.
function FitToPoints({ points }) {
  const map = useMap();
  const key = JSON.stringify(points);
  useEffect(() => {
    if (points.length === 1) map.setView(points[0], 14);
    else if (points.length > 1) map.fitBounds(points, { padding: [40, 40], maxZoom: 15 });
  }, [key]); // eslint-disable-line react-hooks/exhaustive-deps
  return null;
}

export default function PackageMap({ packages, tracks, selectedId, onSelect }) {
  const withLocations = packages.filter((p) => tracks[p.id]?.length);
  const selectedTrack = selectedId ? tracks[selectedId] ?? [] : [];
  const focusPoints = selectedTrack.length
    ? selectedTrack.map(toLatLng)
    : withLocations.map((p) => toLatLng(tracks[p.id].at(-1)));

  return (
    <div className="map-shell">
      <MapContainer center={BERLIN} zoom={11} scrollWheelZoom className="map">
        <TileLayer
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
        />
        <FitToPoints points={focusPoints} />

        {selectedTrack.length > 1 && (
          <Polyline positions={selectedTrack.map(toLatLng)} pathOptions={{ color: "#246b50", weight: 3, dashArray: "6 6" }} />
        )}
        {selectedTrack.slice(0, -1).map((loc) => (
          <CircleMarker key={loc.id} center={toLatLng(loc)} radius={4}
            pathOptions={{ color: "#246b50", fillColor: "#fff", fillOpacity: 1, weight: 2 }}>
            <Tooltip>{new Date(loc.recorded_at).toLocaleString()}</Tooltip>
          </CircleMarker>
        ))}

        {withLocations.map((p) => {
          const latest = tracks[p.id].at(-1);
          const isSelected = p.id === selectedId;
          return (
            <CircleMarker key={p.id} center={toLatLng(latest)} radius={isSelected ? 10 : 8}
              eventHandlers={{ click: () => onSelect(p.id) }}
              pathOptions={{ color: "#fff", weight: 2, fillColor: isSelected ? "#e2731d" : "#246b50", fillOpacity: 1 }}>
              <Popup>
                <strong>{p.tracking_number}</strong><br />
                {p.status}<br />
                <small>Last seen {new Date(latest.recorded_at).toLocaleString()}</small>
              </Popup>
            </CircleMarker>
          );
        })}
      </MapContainer>
      {withLocations.length === 0 && (
        <div className="map-overlay">No GPS positions yet. Run <code>POST /api/tracking/&#123;id&#125;/simulate</code> to add some.</div>
      )}
    </div>
  );
}
