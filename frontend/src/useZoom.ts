import { type MouseEvent, useLayoutEffect, useRef, useState } from "react";

// Where zoom lands when nobody pointed at a spot: the values are on the right, near the top.
const START = { x: 1, y: 0.3 };

/** Zoom for a picture inside a box that scrolls. `picture` is any value that changes with the picture. */
export function useZoom(picture: string) {
  const [zoomed, setZoomed] = useState(false);
  const target = useRef(START);
  const box = useRef<HTMLDivElement>(null);

  useLayoutEffect(() => {
    const at = box.current;
    if (!at) return;
    const { x, y } = target.current;
    at.scrollTo(zoomed ? { left: at.scrollWidth * x - at.clientWidth / 2, top: at.scrollHeight * y - at.clientHeight / 2 } : { left: 0, top: 0 });
  }, [zoomed, picture]);

  function toggle(spot = START) {
    target.current = spot;
    setZoomed(!zoomed);
  }

  /** Zooms in on the spot that was tapped. */
  function zoomHere(event: MouseEvent<HTMLImageElement>) {
    const edge = event.currentTarget.getBoundingClientRect();
    toggle({ x: (event.clientX - edge.left) / edge.width, y: (event.clientY - edge.top) / edge.height });
  }

  return { zoomed, box, toggle: () => toggle(), zoomHere };
}
