// Color for a "why it matched" chip (backend/app/matching.py writes the reasons).
export function reasonClass(reason) {
  if (reason.startsWith("Same") || reason.startsWith("Serial") || reason.startsWith("Description")) return "chip good";
  if (reason.startsWith("Different") || reason.startsWith("Seen before")) return "chip bad";
  return "chip";
}
