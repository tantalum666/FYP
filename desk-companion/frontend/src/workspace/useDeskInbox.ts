import { useCallback, useEffect, useRef, useState } from "react";
import { request, write } from "../api";
import type { Language } from "../types";
import {
  newlyArrived,
  openNotices,
  showBrowserNotice,
  type DeskNotice,
  type NotificationPreview,
} from "./notices";
import { useWorkspace } from "./WorkspaceContext";
import { browserPushStatus, recoverBrowserPush } from "./browserPush";

type BulkInbox = {
  through: number;
  total: number;
  unread: number;
  badge: number;
};
type NoticePage = {
  bulk?: BulkInbox;
  notices: DeskNotice[];
  total?: number;
  next?: string | null;
};
const empty = {
  loaded: false,
  notices: [] as DeskNotice[],
  total: 0,
  bulk: null as BulkInbox | null,
  next: null as string | null,
};
export function useDeskInbox(
  enabled: boolean,
  revision: number | undefined,
  expanded: boolean,
  language: Language,
) {
  const { data } = useWorkspace();
  const owner = enabled && data?.principal.kind === "owner";
  const scope = owner
    ? JSON.stringify([
        data.principal.id,
        data.personal_context_visible,
        data.calendar_extras.preferences.notification_preview,
      ])
    : "";
  const [page, setPage] = useState({ ...empty, scope: "" });
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<{
    scope: string;
    action: "read" | "clear";
    count: number;
  } | null>(null);
  const epoch = useRef(0);
  const previous = useRef<DeskNotice[] | null>(null);
  const depth = useRef(20);
  const activeScope = useRef(scope);
  activeScope.current = scope;
  const pending = useRef(false);
  const locale = useRef(language);
  locale.current = language;
  const refresh = useCallback(
    async (before?: string) => {
      if (!scope) return;
      const sequence = ++epoch.current;
      try {
        const readPage = (cursor?: string) =>
          request<NoticePage>(
            "/notices?open_only=true" +
              (cursor ? "&before=" + encodeURIComponent(cursor) : ""),
          );
        const result = await readPage(before);
        let next = result.next ?? null;
        let items = openNotices(result.notices);
        // Refresh as many rows as the reader already opened, including changes from
        // a second device. Keep the current list mounted while loading the new view.
        while (
          !before &&
          next &&
          items.length < depth.current &&
          sequence === epoch.current
        ) {
          const older = await readPage(next);
          items = openNotices([...items, ...older.notices]);
          next = older.next ?? null;
        }
        if (sequence !== epoch.current) return;
        if (before) depth.current += items.length;
        const fresh = before ? [] : newlyArrived(previous.current, items);
        if (!before) previous.current = items;
        setPage((old) => ({
          scope,
          loaded: true,
          bulk: before ? old.bulk : (result.bulk ?? null),
          total: result.total ?? items.length,
          next,
          notices: before ? openNotices([...old.notices, ...items]) : items,
        }));
        setError(null);
        if (
          fresh.length &&
          typeof Notification !== "undefined" &&
          Notification.permission === "granted"
        ) {
          try {
            const worker = await navigator.serviceWorker?.getRegistration().catch(() => undefined);
            const subscription = await worker?.pushManager?.getSubscription().catch(() => null);
            const registered = subscription && await browserPushStatus(subscription).catch(() => null);
            if (registered?.id || activeScope.current !== scope) return;
            for (const item of fresh) {
              const { preview } = await request<{
                preview: NotificationPreview | null;
              }>("/notices/" + encodeURIComponent(item.id) + "/preview");
              if (activeScope.current !== scope) return;
              showBrowserNotice(preview, locale.current, {
                permission: Notification.permission,
                show: (title, options) => {
                  new Notification(title, options);
                },
              });
            }
          } catch {
            /* The OS can reject a foreground alert. Its inbox entry is already available. */
          }
        }
      } catch (cause) {
        if (sequence === epoch.current) setError(cause);
      }
    },
    [scope],
  );
  useEffect(() => {
    previous.current = null;
    depth.current = 20;
    setPage({ ...empty, scope });
    setError(null);
    return () => {
      epoch.current++;
    };
  }, [scope]);
  useEffect(() => {
    if (!scope) return;
    let active = true;
    function renew() {
      if (!document.hidden) {
        void recoverBrowserPush(() => active && activeScope.current === scope).catch(() => {
          // The tab can still show notices. The notification setting can also
          // finish renewal if Chrome requires another user gesture.
        });
      }
    }
    renew();
    document.addEventListener("visibilitychange", renew);
    navigator.serviceWorker?.addEventListener("controllerchange", renew);
    return () => {
      active = false;
      document.removeEventListener("visibilitychange", renew);
      navigator.serviceWorker?.removeEventListener("controllerchange", renew);
    };
  }, [scope]);
  // The existing revision refreshes both the badge and the open inbox across devices.
  useEffect(() => {
    void refresh();
  }, [refresh, revision, expanded]);
  const run = async (action: () => Promise<void>) => {
    if (pending.current || !scope) return;
    pending.current = true;
    setBusy(true);
    try {
      await action();
    } catch (cause) {
      if (activeScope.current === scope) setError(cause);
    } finally {
      pending.current = false;
      setBusy(false);
    }
  };
  const visible = scope && page.scope === scope ? page : empty;
  return {
    ...visible,
    enabled: !!scope,
    bulkResult: result?.scope === scope ? result : null,
    error: scope ? error : null,
    busy,
    refresh: () => refresh(),
    more: () => visible.next && run(() => refresh(visible.next!)),
    markAll: (action: "read" | "clear", onSaved: () => void) =>
      run(async () => {
        if (!visible.bulk) return;
        const receipt = await write<{ changed: number }>("/notices/bulk", {
          action,
          through: visible.bulk.through,
        });
        if (activeScope.current !== scope) return;
        setResult({ scope, action, count: receipt.changed });
        if (action === "clear") depth.current = 20;
        await refresh();
        onSaved();
      }),
    dismiss: (id: string) =>
      run(async () => {
        await write("/notices/" + encodeURIComponent(id) + "/dismissals", {});
        if (activeScope.current !== scope) return;
        epoch.current++;
        setError(null);
        // Re-read authoritative totals once the local row has been removed.
        // Keep any older pages and their cursor when one item is handled.
        setPage((old) =>
          old.scope === scope && old.notices.some((item) => item.id === id)
            ? {
                ...old,
                total: Math.max(0, old.total - 1),
                notices: old.notices.filter((item) => item.id !== id),
              }
            : old,
        );
        await refresh();
      }),
  };
}
export type DeskInbox = ReturnType<typeof useDeskInbox>;
