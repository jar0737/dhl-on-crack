// Geometry helpers for drawing road routes. Points are [lat, lng].

// Splits a road at the point closest to `point`: [driven part, remaining part].
export function splitPath(coords, point) {
  if (coords.length < 2) return [coords, coords];
  const k = Math.cos((point[0] * Math.PI) / 180); // squash longitude so distances are roughly metric
  let best = { d: Infinity, i: 0, p: coords[0] };
  for (let i = 0; i < coords.length - 1; i++) {
    const [ay, ax] = coords[i];
    const [by, bx] = coords[i + 1];
    const dx = (bx - ax) * k;
    const dy = by - ay;
    const len2 = dx * dx + dy * dy;
    let t = len2 ? (((point[1] - ax) * k) * dx + (point[0] - ay) * dy) / len2 : 0;
    t = Math.max(0, Math.min(1, t));
    const p = [ay + (by - ay) * t, ax + (bx - ax) * t];
    const d = ((point[1] - p[1]) * k) ** 2 + (point[0] - p[0]) ** 2;
    if (d < best.d) best = { d, i, p };
  }
  return [[...coords.slice(0, best.i + 1), best.p], [best.p, ...coords.slice(best.i + 1)]];
}

// The road already driven: finished legs in full, plus the current leg up to the vehicle.
export function drivenPath(legs, pkg, latest) {
  if (!legs?.length || pkg.status === "CREATED") return [];
  if (pkg.stage === "DONE") return legs.flatMap((leg) => leg.coordinates);
  const done = legs.slice(0, pkg.current_leg).flatMap((leg) => leg.coordinates);
  const current = legs[pkg.current_leg];
  if (!current) return done;
  if (pkg.stage === "ARRIVED" || pkg.stage === "SORTED") return [...done, ...current.coordinates];
  if (pkg.stage === "LOADED" || !latest) return done;
  return [...done, ...splitPath(current.coordinates, latest)[0]];
}
