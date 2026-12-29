import { Sparkles } from "lucide-react";
import { useEffect, useState } from "react";
import type { ReactNode } from "react";
import { CalendarDays } from "lucide-react";
import { configureNative, isNative, loadNativeConfig, native } from "../native";

export function NativeSetup({ children }: { children: ReactNode }) {
  const [ready, setReady] = useState(!isNative),
    [loading, setLoading] = useState(isNative),
    [address, setAddress] = useState(""),
    [busy, setBusy] = useState(false),
    [error, setError] = useState(""),
    [language, setLanguage] = useState(
      () =>
        localStorage.getItem("desk.language") ??
        (navigator.language.startsWith("zh") ? "zh" : "en"),
    );
  const t = (en: string, zh: string) => (language === "en" ? en : zh);
  useEffect(() => {
    if (!isNative) return;
    const applyRoute = (route: string) => {
      if (!["today", "new", "assistant"].includes(route)) return;
      const query = new URLSearchParams(location.search);
      query.set("page", route === "assistant" ? "assistant" : "today");
      if (route === "assistant") query.set("conversation", "open");
      else query.delete("conversation");
      if (route === "new") query.set("action", "new");
      else query.delete("action");
      history.replaceState(null, "", "?" + query.toString());
      window.dispatchEvent(new CustomEvent("desk:route", { detail: route }));
    };
    const listener = native.addListener("route", (event) =>
      applyRoute(event.route),
    );
    void loadNativeConfig()
      .then((c) => {
        if ("route" in c && typeof c.route === "string") applyRoute(c.route);
        setReady(!!c.origin);
        setAddress(c.origin);
        setLoading(false);
      })
      .catch(() => {
        setError("Could not read the device configuration.");
        setLoading(false);
      });
    const reset = () => setReady(false);
    window.addEventListener("desk:change-server", reset);
    return () => {
      window.removeEventListener("desk:change-server", reset);
      void listener.then((handle) => handle.remove());
    };
  }, []);
  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      const link = new URL(address.trim());
      if (
        link.pathname !== "/" ||
        link.username ||
        link.password ||
        link.hash ||
        [...link.searchParams.keys()].some(
          (key) =>
            ![
              "page",
              "surface",
              "conversation",
              "lang",
              "date",
              "view",
            ].includes(key),
        )
      ) {
        throw new Error("Invalid server link");
      }
      await configureNative(link.origin);
      localStorage.setItem("desk.language", language);
      sessionStorage.removeItem("desk.pending-write");
      location.reload();
    } catch {
      setError(
        t(
          "Enter a trusted Alice HTTPS address or the link from your phone.",
          "请输入可信的 Alice HTTPS 服务地址，也可以粘贴手机版链接。",
        ),
      );
    } finally {
      setBusy(false);
    }
  }
  if (ready) return children;
  if (loading)
    return <div className="app-loading">Opening Desk Companion…</div>;
  return (
    <main className="connection-page public-workspace native-start">
      <div className="connection-top">
        <strong className="public-wordmark">
          <Sparkles size={21} />
          Alice
        </strong>
        <select
          aria-label="Language"
          value={language}
          onChange={(e) => setLanguage(e.target.value)}
        >
          <option value="en">English</option>
          <option value="zh">简体中文</option>
        </select>
      </div>
      <form className="connection-card" onSubmit={submit}>
        <CalendarDays size={34} />
        <h1>{t("Connect to Alice", "连接 Alice")}</h1>
        <p>
          {t(
            "Use the same service address on your phone and display.",
            "手机和桌面屏使用同一个服务地址，就能接着处理订单。",
          )}
        </p>
        <label className="field">
          {t("Alice address", "Alice 服务地址")}
          <input
            inputMode="url"
            autoCapitalize="none"
            autoCorrect="off"
            placeholder="https://desk.example.com"
            required
            value={address}
            onChange={(e) => setAddress(e.target.value)}
          />
        </label>
        {error && (
          <p className="error-message" role="alert">
            {error}
          </p>
        )}
        <button className="primary" disabled={busy}>
          {t("Continue", "继续")}
        </button>
      </form>
    </main>
  );
}
