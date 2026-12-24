import { type AnchorHTMLAttributes, type MouseEvent, useSyncExternalStore } from "react";

// A small router, so refresh, bookmarks and the back button work without a package.
const listeners = new Set<() => void>();
const tell = () => listeners.forEach((listener) => listener());
addEventListener("popstate", tell);

export function usePath(): string {
  return useSyncExternalStore(
    (listener) => {
      listeners.add(listener);
      return () => listeners.delete(listener);
    },
    () => location.pathname,
  );
}

export function go(path: string) {
  history.pushState(null, "", path);
  scrollTo(0, 0);
  tell();
}

/** A real link: it can be copied or opened in a new tab, and a plain click does not reload the page. */
export function Link({ href, ...rest }: AnchorHTMLAttributes<HTMLAnchorElement> & { href: string }) {
  function follow(event: MouseEvent) {
    if (event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    go(href);
  }
  return <a href={href} onClick={follow} {...rest} />;
}
