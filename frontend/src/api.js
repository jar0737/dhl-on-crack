export const API_BASE = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000";

// Every API call sends the session cookie. A 401 means the session is gone: tell the app.
export async function apiFetch(path, options = {}) {
  const response = await fetch(`${API_BASE}${path}`, { credentials: "include", ...options });
  if (response.status === 401 && !path.startsWith("/api/auth/")) {
    window.dispatchEvent(new Event("auth:expired"));
  }
  return response;
}

export function jsonBody(method, body) {
  return { method, headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) };
}

// Turns a FastAPI error response into a readable message.
export async function errorMessage(response) {
  try {
    const body = await response.json();
    if (typeof body.detail === "string") return body.detail;
    if (Array.isArray(body.detail)) return body.detail.map((d) => d.msg).join(", ");
  } catch { /* not JSON */ }
  return `Request failed (${response.status})`;
}

export const STATUS_LABELS = {
  CREATED: "Created",
  PICKED_UP: "Picked up",
  IN_TRANSIT: "In transit",
  AT_HUB: "At sorting centre",
  OUT_FOR_DELIVERY: "Out for delivery",
  DELIVERED: "Delivered",
};

export const VEHICLE_LABELS = {
  PICKUP_VAN: "Pickup van",
  LINEHAUL_TRUCK: "Linehaul truck",
  DELIVERY_VAN: "Delivery van",
};

// "Hub Frankfurt" -> "sorting centre Frankfurt"
export const placeName = (name) => (name.startsWith("Hub ") ? `sorting centre ${name.slice(4)}` : name);

// One line describing where a package is in its journey, for the dashboard list.
export function journeyLine(pkg) {
  const leg = pkg.legs?.[pkg.current_leg];
  if (!leg || pkg.status === "CREATED") return "Waiting for pickup";
  if (pkg.stage === "DONE") return `Delivered in ${pkg.destination}`;
  const vehicle = `${VEHICLE_LABELS[leg.vehicle_type]} ${leg.vehicle_id}`;
  const vehicleInSentence = vehicle.charAt(0).toLowerCase() + vehicle.slice(1);
  const hub = placeName(leg.to_name);
  switch (pkg.stage) {
    case "ARRIVED": return `Arrived at ${hub}, waiting to be sorted`;
    case "SORTED": return `Sorted at ${hub}`;
    case "LOADED": return `Loaded onto ${vehicleInSentence} at ${placeName(leg.from_name)}`;
    default: return `${vehicle} → ${hub} · ${Math.max(0, leg.length_km - pkg.leg_progress_km).toFixed(0)} km to go`;
  }
}
