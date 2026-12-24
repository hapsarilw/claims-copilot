import { type DependencyList, useCallback, useEffect, useState } from "react";

/** Loads something when the page opens, and again when `deps` change or `reload` is called. */
export function useLoad<T>(load: () => Promise<T>, deps: DependencyList) {
  const [data, setData] = useState<T>();
  const [error, setError] = useState<string>();
  // eslint-disable-next-line react-hooks/exhaustive-deps -- the caller lists what matters
  const run = useCallback(load, deps);

  const reload = useCallback(async () => {
    try {
      setData(await run());
      setError(undefined);
    } catch (problem) {
      setError(problem instanceof Error ? problem.message : "Something went wrong.");
    }
  }, [run]);

  useEffect(() => {
    void reload();
  }, [reload]);

  return { data, setData, error, setError, reload };
}
