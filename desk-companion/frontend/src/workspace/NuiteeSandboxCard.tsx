import { useEffect, useRef, useState } from "react";
import { request } from "../api";
import { apiOrigin } from "../native";
import { useSharedDesk } from "./SharedAccess";
import type { Translate } from "../types";
import { formatCurrencyMinor } from "./commercePresentation";

type CardSession = { publishable_key: string; client_secret: string };

function useTestCard() {
  const frame = useRef<HTMLIFrameElement>(null);
  const appOrigin = new URL(apiOrigin() || location.origin);
  const remote = useSharedDesk()?.test_card_origin;
  const supported =
    ["localhost", "127.0.0.1", "[::1]"].includes(appOrigin.hostname) &&
    ["http:", "https:"].includes(appOrigin.protocol);
  const origin = supported
    ? appOrigin.protocol +
      "//nuitee-card.localhost" +
      (appOrigin.port ? ":" + appOrigin.port : "")
    : remote && remote.startsWith("https://") && remote !== appOrigin.origin
      ? remote
      : "";
  const pending = useRef<(() => void) | null>(null);
  useEffect(() => () => pending.current?.(), []);

  const confirm = (session: CardSession) =>
    new Promise<string>((resolve) => {
      const target = frame.current?.contentWindow;
      if (!target) return resolve("unknown");
      const channel = new MessageChannel();
      const finish = (state: string) => {
        clearTimeout(timer);
        pending.current = null;
        channel.port1.close();
        resolve(state);
      };
      const timer = window.setTimeout(() => finish("unknown"), 45000);
      pending.current = () => finish("unknown");
      channel.port1.onmessage = ({ data }) => {
        if (typeof data?.state === "string") finish(data.state);
      };
      target.postMessage({ type: "alice-nuitee-sandbox", ...session }, origin, [
        channel.port2,
      ]);
    });
  return { frame, origin, confirm };
}

export function NuiteeSandboxCard<
  View extends { id?: string; version?: number; state: string; can_retry_test_card?: boolean },
>({
  view,
  chat,
  amount,
  currency,
  t,
  onUpdate,
  onRecover,
  disabled = false,
  kind = "flight",
}: {
  view: View;
  chat: string;
  amount: number;
  currency: string;
  t: Translate;
  kind?: "flight" | "hotel";
  onUpdate: (chat: string, next: View) => void;
  onRecover: () => Promise<void>;
  disabled?: boolean;
}) {
  const { frame, origin, confirm } = useTestCard();
  const [loaded, setLoaded] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const [unavailable, setUnavailable] = useState(false);
  useEffect(() => {
    if (loaded || !origin) return;
    const wait = window.setTimeout(() => setUnavailable(true), 12000);
    return () => clearTimeout(wait);
  }, [loaded, origin, attempt]);
  function checkFrame() {
    const element = frame.current;
    if (!origin || !element?.contentWindow) return;
    const pair = new MessageChannel();
    const timer = window.setTimeout(() => pair.port1.close(), 10000);
    pair.port1.onmessage = ({ data }) => {
      if (data === "ready" && frame.current === element) {
        setLoaded(true);
        setUnavailable(false);
      }
      clearTimeout(timer);
      pair.port1.close();
    };
    element.contentWindow.postMessage({ type: "alice-card-ready" }, origin, [
      pair.port2,
    ]);
  }
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [uncertain, setUncertain] = useState(false);
  const pendingCheck = view.state === "card_pending" && !view.can_retry_test_card;
  useEffect(() => {
    if (pendingCheck || uncertain) setLoaded(false);
  }, [pendingCheck, uncertain]);
  const sending = useRef(false);
  const alive = useRef(true);
  const price = formatCurrencyMinor(amount, currency);
  const confirmation =
    kind === "hotel"
      ? t(
          "Confirm test payment and book " + price,
          "确认测试付款并订房 " + price,
        )
      : view.state === "reconfirm_original"
        ? t("Reconfirm original fare " + price, "再次确认原票价 " + price)
        : t(
            "Confirm test Visa payment " + price,
            "确认测试 Visa 付款 " + price,
          );
  useEffect(() => {
    alive.current = true;
    return () => {
      alive.current = false;
    };
  }, []);
  async function pay() {
    if (sending.current || !view.id || !loaded || disabled || uncertain) return;
    sending.current = true;
    setBusy(true);
    setMessage("");
    const path = "/assistant/" + kind + "-checkouts/" + view.id;
    let needsReview = true;
    try {
      const result = await request<{ view: View; card?: CardSession }>(
        path + "/test-card",
        {
          method: "POST",
          body: JSON.stringify({
            conversation_id: chat,
            version: view.version,
            amount_minor: amount,
            currency,
            confirm_purchase: true,
          }),
        },
      );
      if (!alive.current) return;
      if (!result.card) {
        onUpdate(chat, result.view);
        return;
      }
      const cardResult = await confirm(result.card);
      if (!alive.current) return;
      // The original intent now owns this decision, even if status is lost.
      onUpdate(chat, result.view);
      needsReview = false;
      const next = await request<View>(path + "/actions", {
        method: "POST",
        body: JSON.stringify({
          action: "status",
          conversation_id: chat,
          version: result.view.version,
        }),
      });
      if (!alive.current) return;
      onUpdate(chat, next);
      if (
        cardResult === "error" ||
        cardResult === "unknown" ||
        cardResult === "invalid"
      ) {
        setMessage(
          t(
            "Check the original test payment status.",
            "请查回这笔原测试付款的状态。",
          ),
        );
      }
    } catch {
      if (alive.current && needsReview) {
        setUncertain(true);
      }
    } finally {
      sending.current = false;
      if (alive.current) setBusy(false);
    }
  }
  if (pendingCheck) {
    // The surrounding booking already has a status action. Do not present
    // another approval while the provider could be processing the first.
    return <p role="status">{busy ? t("Checking payment…", "正在核对付款…") : t(
      "Payment is unverified. Check the original order. No need to pay again.",
      "付款结果还没核实。请查回原订单，不用再付款。",
    )}</p>;
  }
  if (uncertain) return <>
    <p role="status">{t(
      "I lost the payment response. Check the original order before continuing.",
      "没收到付款结果。请先核对原订单，不用再付款。",
    )}</p>
    <button type="button" className="secondary" disabled={busy || disabled} onClick={async () => {
      setBusy(true);
      try {
        await onRecover();
        if (alive.current) setUncertain(false);
      } catch {
        if (alive.current) setMessage(t(
          "Still unavailable. Check Purchases when connected.",
          "暂时查不到。恢复连接后可在购买记录里核验。",
        ));
      } finally {
        if (alive.current) setBusy(false);
      }
    }}>{t("Check original order", "查回原订单")}</button>
    {message && <p role="status">{message}</p>}
  </>;
  return (
    <>
      {origin && (
        <iframe
          key={attempt}
          ref={frame}
          sandbox="allow-scripts allow-same-origin allow-forms"
          allow="payment"
          title={t("Test Visa processor", "测试 Visa 支付组件")}
          src={origin + "/nuitee-sandbox-card.html"}
          hidden
          onLoad={checkFrame}
        />
      )}
      <button
        type="button"
        className="primary"
        disabled={disabled || !loaded || busy || !window.isSecureContext}
        onClick={() => void pay()}
      >
        {busy ? t("Checking payment…", "正在核对付款…") : confirmation}
      </button>
      {unavailable && !loaded && (
        <button
          type="button"
          onClick={() => {
            setUnavailable(false);
            setAttempt((n) => n + 1);
          }}
        >
          {t("Reload test payment form", "重新加载测试付款组件")}
        </button>
      )}
      {!origin && (
        <p role="status">
          {t(
            "Open the connected local desk to use the test Visa.",
            "请在已连接的本机桌面使用测试 Visa。",
          )}
        </p>
      )}
      {message && <p role="status">{message}</p>}
    </>
  );
}
