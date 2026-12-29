import {
  createContext,
  Fragment,
  useCallback,
  useContext,
  useEffect,
  useRef,
  useState,
} from "react";
import type { ReactNode } from "react";
import { ApiError, request, requestDeadline, clearPending } from "../api";
import { openSession } from "../session";
import type { WorkspaceSnapshot, PermissionState } from "./types";

const WorkspaceContext = createContext<{
  data: WorkspaceSnapshot | null;
  offline: boolean;
  reconnecting: boolean;
  stale: boolean;
  refresh: () => Promise<void>;
  acceptPermissions: (permissions: PermissionState) => void;
}>({
  data: null,
  offline: false,
  reconnecting: true,
  stale: true,
  refresh: async () => {},
  acceptPermissions: () => {},
});

export function WorkspaceProvider({ children }: { children: ReactNode }) {
  const [data, setData] = useState<WorkspaceSnapshot | null>(null);
  const [offline, setOffline] = useState(false);
  const [stale, setStale] = useState(true);
  const [verifying, setVerifying] = useState(true);
  const lastSuccess = useRef(0);
  const snapshotEpoch = useRef(0);
  const checkout = useRef<string | undefined>(undefined);
  useEffect(() => {
    if (checkout.current && data?.checkout_change && checkout.current !== data.checkout_change)
      window.dispatchEvent(new Event("desk:checkout-change"));
    checkout.current = data?.checkout_change;
  }, [data?.checkout_change]);
  const acceptPermissions = useCallback((permissions: PermissionState) => {
    snapshotEpoch.current += 1;
    setData((current) =>
      current?.principal.kind === "owner" &&
      (!current.permissions ||
        permissions.version >= current.permissions.version)
        ? { ...current, permissions }
        : current,
    );
  }, []);
  const principal = useRef<string | null>(null);
  const [principalKey, setPrincipalKey] = useState("initial");
  const live = useRef(false),
    busy = useRef(false);
  const refresh = useCallback(async () => {
    if (busy.current) return;
    busy.current = true;
    const epoch = snapshotEpoch.current;
    try {
      let next: WorkspaceSnapshot;
      try {
        next = await request<WorkspaceSnapshot>("/workspace");
      } catch (error) {
        if (!(error instanceof ApiError) || error.status !== 401) throw error;
        if (live.current) setVerifying(true);
        // Resolve an expired local session before removing the current identity;
        // this preserves mounted drafts without retrying a business write.
        await openSession();
        next = await request<WorkspaceSnapshot>("/workspace");
      }
      if (live.current && epoch === snapshotEpoch.current) {
        const identity = `${next.principal.kind}:${next.principal.id}`;
        if (principal.current !== identity) {
          if (principal.current !== null) {
            clearPending();
            setPrincipalKey(identity);
          }
          principal.current = identity;
        }
        setData(next);
        setOffline(false);
        setVerifying(false);
        lastSuccess.current = Date.now();
        setStale(false);
      }
    } catch (e) {
      if (live.current && epoch === snapshotEpoch.current) {
        setStale(true);
        if (e instanceof ApiError && [401, 403].includes(e.status)) {
          setData(null);
          setOffline(false);
        } else setOffline(true);
      }
    } finally {
      busy.current = false;
    }
  }, []);
  useEffect(() => {
    live.current = true;
    void refresh();
    let visibleSince = 0;
    const tick = () => {
      if (!document.hidden) {
        const age = Date.now() - Math.max(lastSuccess.current, visibleSince);
        if (age > 2500) setStale(true);
        if (age > requestDeadline("/workspace") + 1500) setVerifying(true);
        void refresh();
      }
    };
    const revalidate = () => {
      snapshotEpoch.current++;
      setVerifying(true);
      setStale(true);
      tick();
    };
    const onVisibility = () => {
      if (document.hidden) return;
      // Background tabs skip polling. Check the saved owner immediately on
      // return, without treating the unpolled interval as a failed connection.
      visibleSince = Date.now();
      if (visibleSince - lastSuccess.current > 2500) setStale(true);
      void refresh();
    };
    const onOffline = () => { snapshotEpoch.current++; setOffline(true); setStale(true); };
    const timer = setInterval(tick, 1500);
    window.addEventListener("desk:session", revalidate);
    window.addEventListener("desk:auth-required", revalidate);
    window.addEventListener("offline", onOffline);
    window.addEventListener("online", revalidate);
    document.addEventListener("visibilitychange", onVisibility);
    return () => {
      live.current = false;
      clearInterval(timer);
      window.removeEventListener("desk:session", revalidate);
      window.removeEventListener("desk:auth-required", revalidate);
      window.removeEventListener("offline", onOffline);
      window.removeEventListener("online", revalidate);
      document.removeEventListener("visibilitychange", onVisibility);
    };
  }, [refresh]);
  return (
    <WorkspaceContext.Provider
      value={{ data, offline, stale, reconnecting: !data || offline || verifying, refresh, acceptPermissions }}
    >
      <Fragment key={principalKey}>{children}</Fragment>
    </WorkspaceContext.Provider>
  );
}
export function useWorkspace() {
  return useContext(WorkspaceContext);
}
