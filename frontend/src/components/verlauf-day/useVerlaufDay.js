/* Lädt Tagesdaten eines Kalendertags (null = kein Tag gewählt); heutiger Tag wird minütlich aktualisiert. */
import { useEffect, useState } from "react";
import { getVerlaufDay, getVerlaufDays } from "../../lib/api";

export function useVerlaufDay(date) {
  const [state, setState] = useState({ data: null, loading: false, error: "" });
  useEffect(() => {
    if (!date) { setState({ data: null, loading: false, error: "" }); return undefined; }
    let alive = true;
    let timer;
    setState((s) => ({ data: s.data?.date === date ? s.data : null, loading: true, error: "" }));
    const load = () => getVerlaufDay(date)
      .then((data) => {
        if (!alive) return;
        setState({ data, loading: false, error: "" });
        if (data.is_today && !timer) timer = setInterval(load, 60000);
      })
      .catch((e) => { if (alive) setState({ data: null, loading: false, error: e?.response?.data?.detail || "Tagesdaten nicht ladbar" }); });
    load();
    return () => { alive = false; clearInterval(timer); };
  }, [date]);
  return state;
}

export function useVerlaufDays() {
  const [days, setDays] = useState(null);
  useEffect(() => {
    let alive = true;
    const load = () => getVerlaufDays().then((d) => { if (alive) setDays(d); }).catch(() => {
      if (alive) setDays((current) => current || { today: null, days: [] });
    });
    load();
    const timer = setInterval(load, 60000);
    return () => { alive = false; clearInterval(timer); };
  }, []);
  return days;
}
