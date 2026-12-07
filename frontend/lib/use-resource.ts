"use client";

import { useEffect, useState } from "react";

type State<T> = { data: T | null; error: unknown; loading: boolean };

export function useResource<T>(load: () => Promise<T>, revision = 0): State<T> {
  const [settled, setSettled] = useState<{
    load: () => Promise<T>;
    revision: number;
    state: State<T>;
  } | null>(null);

  useEffect(() => {
    let current = true;
    load().then(
      (data) => {
        if (current) setSettled({ load, revision, state: { data, error: null, loading: false } });
      },
      (error: unknown) => {
        if (current) setSettled({ load, revision, state: { data: null, error, loading: false } });
      },
    );
    return () => { current = false; };
  }, [load, revision]);

  return settled?.load === load && settled.revision === revision ? settled.state : { data: null, error: null, loading: true };
}
