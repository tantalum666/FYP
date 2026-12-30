import { useEffect, useRef, useState } from "react";
import { request } from "../api";
import { isNative } from "../native";
import type { Translate } from "../types";
import { reference, type OwnerRecord } from "./buyerRecord";

export function KeepReceipt({
  record: r,
  t,
  update,
  reload,
  blocked,
}: {
  record: OwnerRecord;
  t: Translate;
  update: (row: OwnerRecord) => void;
  reload: () => void;
  blocked: boolean;
}) {
  const pending = useRef<AbortController | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(false);
  useEffect(
    () => () => {
      pending.current?.abort();
      pending.current = null;
    },
    [],
  );
  if (
    isNative ||
    location.protocol !== "http:" ||
    !["localhost", "127.0.0.1"].includes(location.hostname) ||
    !r.editable ||
    r.status === "requesting"
  )
    return null;
  const retained = !!r.retain_until && Date.parse(r.retain_until) > Date.now();
  async function toggle() {
    if (pending.current || blocked) return;
    const active = new AbortController();
    pending.current = active;
    setBusy(true);
    try {
      const result = await request<OwnerRecord>(
        "/assistant/site-offers/" + r.id + "/retain",
        {
          method: "POST",
          signal: active.signal,
          body: JSON.stringify({ ...reference(r), retain: !retained }),
        },
      );
      if (active.signal.aborted) return;
      if (result.id !== r.id || result.version <= r.version) throw new Error();
      update(result);
    } catch {
      if (!active.signal.aborted) setError(true);
    } finally {
      if (pending.current === active) {
        pending.current = null;
        setBusy(false);
      }
    }
  }
  return (
    <div className="buyer-retain">
      <label>
        <input
          type="checkbox"
          checked={retained}
          disabled={blocked || busy || error}
          onChange={() => void toggle()}
        />
        {t(
          "Keep this purchase in this browser for 7 days",
          "在这个浏览器保留这笔记录 7 天",
        )}
      </label>
      <small role="status">
        {busy
          ? t("Saving…", "保存中…")
          : retained
            ? t(
                "Available after login expires. Signing out stops recovery. Until ",
                "登录到期后仍可查看。主动退出即停止恢复。有效至 ",
              ) +
              new Date(r.retain_until!).toLocaleString(t("en", "zh-CN"), {
                month: "short",
                day: "numeric",
                hour: "2-digit",
                minute: "2-digit",
              })
            : t(
                "Without this, only the current login can reopen this record.",
                "不勾选时，仅当前登录可查看这笔记录。",
              )}
      </small>
      {error && (
        <p role="alert">
          {t("I couldn't verify the change. ", "更改未核实。")}
          <button type="button" className="secondary" onClick={reload}>
            {t("Reload record", "重新读取记录")}
          </button>
        </p>
      )}
    </div>
  );
}
