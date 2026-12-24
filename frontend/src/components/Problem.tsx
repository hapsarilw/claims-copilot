import { Icon } from "./Icon";

/** An error with a way out: try again, or close it. */
export function Problem({ text, onRetry, onClose }: { text: string; onRetry?: () => void; onClose?: () => void }) {
  return (
    <div className="banner refused" role="alert">
      <Icon name="alert" />
      <span>{text}</span>
      {onRetry && (
        <button type="button" onClick={onRetry}>
          Try again
        </button>
      )}
      {onClose && (
        <button type="button" className="icon-button" aria-label="Close message" onClick={onClose}>
          <Icon name="x" size={16} />
        </button>
      )}
    </div>
  );
}
