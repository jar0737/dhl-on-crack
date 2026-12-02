export const API_BASE = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000";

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
  AT_HUB: "At hub",
  DELIVERED: "Delivered",
};
