import { useEffect, useRef, useState } from "react";
import {
  readLocalVrm,
  saveLocalVrm,
  clearLocalVrm,
  validateLocalVrm,
  type LocalVrm,
} from "../companion/local-vrm";

const key = "desk.companion.preview.v2";
function prefer(source: "builtin" | "local") {
  try {
    localStorage.setItem(key, source);
  } catch {
    /* The current preview still works. */
  }
}
export function useLocalVrmPreview() {
  const [file, setFile] = useState<LocalVrm | null>(null);
  const [active, setActive] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<"file" | "storage" | null>(null);
  const generation = useRef(0);
  useEffect(() => {
    const n = ++generation.current;
    readLocalVrm()
      .then((found) => {
        if (n !== generation.current || !found) return;
        setFile(found);
        setActive(localStorage.getItem(key) === "local");
      })
      .catch(() => {
        if (n === generation.current) setError("storage");
      })
      .finally(() => {
        if (n === generation.current) setLoading(false);
      });
    return () => {
      generation.current++;
    };
  }, []);
  async function open(input: File) {
    const n = ++generation.current;
    setLoading(true);
    setError(null);
    try {
      if (!/\.vrm$/i.test(input.name) || input.size > 64 * 1024 * 1024)
        throw Error();
      const bytes = await input.arrayBuffer();
      validateLocalVrm(bytes);
      if (n !== generation.current) return;
      const model = { name: input.name, bytes };
      setFile(model);
      setActive(true);
      prefer("local");
      try {
        await saveLocalVrm(model);
      } catch {
        if (n === generation.current) setError("storage");
      }
    } catch {
      if (n === generation.current) setError("file");
    } finally {
      if (n === generation.current) setLoading(false);
    }
  }
  async function forget() {
    const n = ++generation.current;
    setLoading(true);
    setError(null);
    try {
      await clearLocalVrm();
      if (n === generation.current) {
        setActive(false);
        setFile(null);
        prefer("builtin");
      }
    } catch {
      if (n === generation.current) setError("storage");
    } finally {
      if (n === generation.current) setLoading(false);
    }
  }
  function select(local: boolean) {
    setActive(local && !!file);
    prefer(local && file ? "local" : "builtin");
    setError(null);
  }
  return { file, active, loading, error, open, forget, select };
}
