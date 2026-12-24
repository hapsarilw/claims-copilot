import { useEffect, useRef } from "react";
import { useZoom } from "../useZoom";
import { Icon } from "./Icon";

/** A photo on the whole screen. The browser's own dialog handles the Escape key and keeps the keyboard inside. */
export function PhotoViewer({ title, src, onClose }: { title: string; src: string; onClose: () => void }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const { zoomed, box, toggle, zoomHere } = useZoom(src);

  useEffect(() => {
    if (!dialog.current?.open) dialog.current?.showModal();
  }, []);

  return (
    <dialog ref={dialog} className="photo-viewer" aria-label={title} onClose={onClose}>
      <div className="photo-viewer-bar">
        <h2>{title}</h2>
        <button type="button" onClick={toggle}>
          <Icon name={zoomed ? "zoomOut" : "zoomIn"} size={16} />
          {zoomed ? "Fit" : "Zoom in"}
        </button>
        {/* Closing it the browser's way gives the keyboard back to the photo that was tapped. */}
        <button type="button" onClick={() => dialog.current?.close()}>
          Close
        </button>
      </div>
      {/* The box scrolls, so it takes keyboard focus. Tapping the picture is a shortcut for the zoom button. */}
      <div ref={box} className={zoomed ? "paper zoomed" : "paper"} role="region" aria-label="Photo" tabIndex={0}>
        <img src={src} alt={title} onClick={zoomHere} />
      </div>
    </dialog>
  );
}
