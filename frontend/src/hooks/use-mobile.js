import { useEffect, useState } from "react";

const QUERY = "(max-width: 639px)";

// true unterhalb des Tailwind-Breakpoints sm (Handy-Hochformat)
export function useIsMobile() {
  const [mobile, setMobile] = useState(() => window.matchMedia(QUERY).matches);
  useEffect(() => {
    const mq = window.matchMedia(QUERY);
    const on = () => setMobile(mq.matches);
    mq.addEventListener("change", on);
    return () => mq.removeEventListener("change", on);
  }, []);
  return mobile;
}
