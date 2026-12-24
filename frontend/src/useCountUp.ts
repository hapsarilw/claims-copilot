import { useEffect, useRef, useState } from "react";

const calm = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;

/** Counts from the last value shown to `target`. Shows the number at once when the person asks for less motion. */
export function useCountUp(target: number, duration = 900): number {
  const [shown, setShown] = useState(() => (calm() ? target : 0));
  const from = useRef(shown);

  useEffect(() => {
    if (calm()) {
      setShown(target);
      return;
    }
    const start = performance.now();
    const begin = from.current;
    let frame = 0;
    const step = (now: number) => {
      const progress = Math.min(1, (now - start) / duration);
      const eased = 1 - (1 - progress) ** 3;
      const value = Math.round(begin + (target - begin) * eased);
      from.current = value;
      setShown(value);
      if (progress < 1) frame = requestAnimationFrame(step);
    };
    frame = requestAnimationFrame(step);
    return () => cancelAnimationFrame(frame);
  }, [target, duration]);

  return shown;
}
