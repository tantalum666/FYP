import type { ReactNode } from "react";
import { useState } from "react";
import { downloadFile } from "../api";

export function ExportLink({
  path,
  filename,
  children,
  onError,
  disabled = false,
}: {
  path: string;
  filename: string;
  children: ReactNode;
  onError: (error: unknown) => void;
  disabled?: boolean;
}) {
  const [saving, setSaving] = useState(false);
  return (
    <button
      type="button"
      className="secondary export-link"
      disabled={disabled || saving}
      aria-busy={saving}
      onClick={async () => {
        setSaving(true);
        try {
          await downloadFile(path, filename);
        } catch (error) {
          onError(error);
        } finally {
          setSaving(false);
        }
      }}
    >
      {children}
    </button>
  );
}
