import { useEffect, useState } from "react";
import { api } from "../api.js";

// Match alerts (backend/app/routers/alerts.py). Call alertsChanged() after anything that
// changes them (reading the list, answering a match, changing the alert level).
const EVENT = "alerts-change";
export const alertsChanged = () => window.dispatchEvent(new Event(EVENT));

// Unread alerts for the nav bell: checked on load, every 30 seconds while the tab is
// visible, when you come back to the tab, and right after a change.
export function useUnreadAlerts(user) {
  const [count, setCount] = useState(0);
  useEffect(() => {
    if (!user) return setCount(0);
    let alive = true;
    const load = () => api("/notifications/unread").then((d) => alive && setCount(d.count)).catch(() => {});
    const loadIfVisible = () => { if (!document.hidden) load(); };
    load();
    const timer = setInterval(loadIfVisible, 30000);
    window.addEventListener(EVENT, load);
    document.addEventListener("visibilitychange", loadIfVisible);
    return () => {
      alive = false;
      clearInterval(timer);
      window.removeEventListener(EVENT, load);
      document.removeEventListener("visibilitychange", loadIfVisible);
    };
  }, [user]);
  return count;
}
