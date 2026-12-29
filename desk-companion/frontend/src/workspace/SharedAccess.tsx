import { createContext, useContext, useEffect, useRef, useState } from "react";
import type { FormEvent, ReactNode } from "react";
import { ArrowRight, LockKeyhole } from "lucide-react";
import { ApiError, bindSharedLogin, request } from "../api";
import { interfaceLanguage } from "../interfaceLanguage";
import { apiOrigin, isNative, native } from "../native";
import type { Session, Translate } from "../types";
import "./shared-access.css";

type DeskMode = {
  shared_service?: boolean;
  login_tag?: string;
  test_card_origin?: string | null;
  signed_in?: boolean;
};
const Shared = createContext<DeskMode | null>(null);
export const useSharedDesk = () => useContext(Shared);

export function useCalendarLabel(t: Translate, google?: string) {
  const shared = useSharedDesk();
  if (google === "checked")
    return shared
      ? t("Alice + Google", "Alice 与 Google 日历")
      : t("Desk + Google", "桌面与 Google 日历");
  if (google === "unavailable" || google === "reconnect")
    return t("Google not verified", "Google 未核实");
  return shared
    ? t("Alice service calendar", "Alice 服务日历")
    : t("Desk calendar", "桌面日历");
}

// Local installs keep their existing direct connection. Only a configured
// HTTPS service offers owner sign-in. Pairing never establishes this role.
export function SharedAccess({ children }: { children: ReactNode }) {
  const origin = apiOrigin();
  const [state, setState] = useState<
    "opening" | "local" | "locked" | "ready" | "offline"
  >(origin.startsWith("https://") ? "opening" : "local");
  const [mode, setMode] = useState<DeskMode | null>(null);
  const [attempt, setAttempt] = useState(0);
  const [lang, setLang] = useState(() => interfaceLanguage("zh"));
  const languageKey = new URLSearchParams(location.search).get("surface") === "device"
    ? "desk.device.language.v1" : "desk.language";
  const t: Translate = (en, zh) => (lang === "zh" ? zh : en);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const sending = useRef(false);
  useEffect(() => {
    if (state !== "offline") return;
    const retry = () => setAttempt((n) => n + 1);
    window.addEventListener("online", retry);
    return () => window.removeEventListener("online", retry);
  }, [state]);
  useEffect(() => {
    if (!origin.startsWith("https://")) return;
    let active = true;
    async function open() {
      try {
        const next = await request<DeskMode>("/session-mode");
        if (!active) return;
        if (!next.shared_service) return setState("local");
        document.title = "Alice";
        bindSharedLogin(next.signed_in ? next.login_tag : undefined);
        setMode(next);
        localStorage.setItem(languageKey, lang);
        setState(next.signed_in ? "ready" : "locked");
      } catch {
        if (active) setState("offline");
      }
    }
    void open();
    return () => {
      active = false;
    };
  }, [attempt, origin]);
  useEffect(() => {
    if (!mode) return;
    const lock = () => {
      bindSharedLogin();
      setLang(interfaceLanguage("zh"));
      setState("locked");
      if (isNative) void native.clearPhone().catch(() => {});
    };
    // A browser cookie is shared across tabs, sessionStorage is not. Only
    // announce explicit sign-out. No login token or personal data is broadcast.
    const channel = !isNative && typeof BroadcastChannel !== "undefined"
      ? new BroadcastChannel("alice.shared-session")
      : null;
    if (channel) channel.onmessage = (event) => {
      if (event.data === "signed_out") lock();
    };
    const changed = (event: Event) => {
      if ((event as CustomEvent).detail?.reason === "signed_out") {
        channel?.postMessage("signed_out");
        lock();
      }
    };
    window.addEventListener("desk:auth-required", lock);
    window.addEventListener("desk:session", changed);
    return () => {
      channel?.close();
      window.removeEventListener("desk:auth-required", lock);
      window.removeEventListener("desk:session", changed);
    };
  }, [mode]);
  async function enter(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (sending.current || state !== "locked" || !mode) return;
    sending.current = true;
    setBusy(true);
    setError("");
    const form = event.currentTarget;
    const password = new FormData(form).get("password");
    try {
      await request("/session", {
        method: "POST",
        body: JSON.stringify({ username: "owner", password }),
      });
      const session = await request<Session & {login_tag?:string}>("/session");
      if (session.principal?.kind !== "owner")
        throw new Error("No owner session");
      bindSharedLogin(session.login_tag);
      setState("ready");
    } catch (e) {
      setError(
        e instanceof ApiError && e.status === 429
          ? t(
              "Too many tries. Wait a minute and try again.",
              "尝试次数较多，请一分钟后再试。",
            )
          : e instanceof ApiError && e.status === 401
            ? t("Check your password and try again.", "请核对密码后再试。")
            : t(
                "Unable to verify this session. Reconnect and try again.",
                "无法验证登录状态，请重新连接。",
              ),
      );
    } finally {
      form.reset();
      sending.current = false;
      setBusy(false);
    }
  }
  if (state === "local") return children;
  if (state === "ready")
    return <Shared.Provider value={mode}>{children}</Shared.Provider>;
  const offline = state === "offline";
  return (
    <main className="alice-access">
      <section aria-labelledby="alice-access-title">
        <div className="access-heading">
          <strong>Alice</strong>
          <button
            type="button"
            onClick={() => {
              const next = lang === "zh" ? "en" : "zh";
              localStorage.setItem(languageKey, next);
              setLang(next);
            }}
          >
            {t("简体中文", "English")}
          </button>
        </div>
        <h1 id="alice-access-title">
          {state === "opening"
            ? t("Connecting…", "正在连接…")
            : offline
              ? t("Connection interrupted", "暂时连不上 Alice")
              : t("Continue on this device", "在这台设备上继续")}
        </h1>
        {state === "locked" && (
          <form onSubmit={enter}>
            <p>
              {t(
                "Sign in to see your plans and orders.",
                "登录后可以查看安排，接着处理未完成的订单。",
              )}
            </p>
            {isNative && (
              <p className="access-origin">{new URL(origin).host}</p>
            )}
            <input
              type="hidden"
              name="username"
              value="owner"
              autoComplete="username"
            />
            <label htmlFor="desk-owner-password">
              {t("Alice password", "Alice 登录密码")}
            </label>
            <div className="access-input">
              <LockKeyhole size={17} aria-hidden />
              <input
                id="desk-owner-password"
                type="password"
                name="password"
                autoComplete="current-password"
                maxLength={200}
                required
              />
            </div>
            {error && <p role="alert">{error}</p>}
            <button className="access-submit" disabled={busy}>
              {busy ? t("Signing in…", "登录中…") : t("Sign in", "登录")}
              <ArrowRight size={17} aria-hidden />
            </button>
          </form>
        )}
        {offline && (
          <button
            type="button"
            className="access-submit"
            onClick={() => {
              setState("opening");
              setAttempt((n) => n + 1);
            }}
          >
            {t("Reconnect", "重新连接")}
          </button>
        )}
        {isNative && (
          <button
            type="button"
            onClick={() =>
              window.dispatchEvent(new Event("desk:change-server"))
            }
          >
            {t("Change server", "更换服务地址")}
          </button>
        )}
      </section>
    </main>
  );
}

export function SharedSignOut({ t }: { t: Translate }) {
  const shared = useSharedDesk();
  const [failed, setFailed] = useState(false);
  const [busy, setBusy] = useState(false);
  if (!shared) return null;
  return (
    <button
      type="button"
      disabled={busy}
      onClick={async () => {
        setBusy(true);
        try {
          await request("/session", { method: "DELETE" });
        } catch {
          setFailed(true);
        } finally {
          setBusy(false);
        }
      }}
    >
      {failed
        ? t("Sign out failed. Retry", "退出失败，重新退出")
        : t("Sign out on this device", "退出本机登录")}
    </button>
  );
}
