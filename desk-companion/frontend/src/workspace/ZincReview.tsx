import { useEffect, useRef, useState } from "react";
import type { Translate } from "../types";
import type { Estimate, OwnerRecord } from "./buyerRecord";
import { formatCurrencyMinor } from "./commercePresentation";

export interface Review {
  review: string;
  estimate: Estimate;
  app: {
    arguments: Record<string, unknown>;
    result: { _meta: { confirmation: string; order: Record<string, unknown> } };
  };
}

// A dedicated MCP Apps host. No generic RPC forwarding, popups, saved identity,
// arbitrary navigation, or access to the desk's tools from the provider frame.
export function ZincReview({
  review,
  record,
  t,
  onClose,
  onConfirm,
  disabled,
}: {
  review: Review;
  record: OwnerRecord;
  t: Translate;
  onClose: () => void;
  onConfirm: (v: Record<string, unknown>) => void;
  disabled: boolean;
}) {
  const frame = useRef<HTMLIFrameElement>(null);
  const [ready, setReady] = useState(false);
  const [error, setError] = useState(false);
  const [height, setHeight] = useState(440);
  const [confirm, setConfirm] = useState(false);
  const [us, setUs] = useState(false);
  const q = review.estimate;
  const usd = (v: number) => formatCurrencyMinor(v, "USD", t);
  const approval = useRef<HTMLDivElement>(null);
  useEffect(() => {
    let initialized = false,
      sent = false,
      prompted = false;
    const expire = window.setTimeout(() => setError(true), 8 * 60_000);
    const wait = window.setTimeout(() => {
      if (!sent) setError(true);
    }, 18000);
    function receive(ev: MessageEvent) {
      const target = frame.current?.contentWindow;
      if (
        !target ||
        ev.source !== target ||
        ev.origin !== "null" ||
        document.hidden
      )
        return;
      const m = ev.data;
      if (
        !m ||
        m.jsonrpc !== "2.0" ||
        typeof m.method !== "string" ||
        (!m.params && m.method !== "ui/notifications/initialized")
      )
        return;
      const respond = (answer: Record<string, unknown>) =>
        target.postMessage({ jsonrpc: "2.0", ...answer }, "*");
      if (
        m.method === "ui/initialize" &&
        !initialized &&
        m.params.protocolVersion === "2026-01-26"
      ) {
        initialized = true;
        respond({
          id: m.id,
          result: {
            protocolVersion: "2026-01-26",
            hostInfo: { name: "Alice", version: "1.0.0" },
            hostCapabilities: { serverTools: {} },
            hostContext: {
              theme: "light",
              displayMode: "inline",
              platform: "web",
              locale: "en-US",
            },
          },
        });
      } else if (
        m.method === "ui/notifications/initialized" &&
        initialized &&
        !sent
      ) {
        sent = true;
        respond({
          method: "ui/notifications/tool-input",
          params: { arguments: review.app.arguments },
        });
        respond({
          method: "ui/notifications/tool-result",
          params: review.app.result,
        });
        setReady(true);
      } else if (
        m.method === "ui/notifications/size-changed" &&
        sent &&
        Number.isFinite(m.params.height)
      ) {
        setHeight(Math.max(320, Math.min(820, Math.ceil(m.params.height) + 4)));
      } else if (
        m.method === "tools/call" &&
        m.params.name === "place-order" &&
        sent &&
        !prompted &&
        m.params.arguments?.confirmation ===
          review.app.result._meta.confirmation
      ) {
        // This message can only prompt an independent host form. The server
        // supplies the immutable prepared order, never the frame's arguments.
        prompted = true;
        setConfirm(true);
        requestAnimationFrame(() =>
          approval.current?.scrollIntoView({ block: "nearest" }),
        );
      } else if (m.id != null) {
        respond({
          id: m.id,
          error: { code: -32601, message: "Unavailable in this review" },
        });
      }
    }
    window.addEventListener("message", receive);
    return () => {
      window.clearTimeout(expire);
      window.clearTimeout(wait);
      window.removeEventListener("message", receive);
    };
  }, [review]);
  return (
    <div className="buyer-provider">
      <h4>{t("US delivery · real checkout", "美国配送 · 正式结账")}</h4>
      <p>
        {t(
          "Zinc buys on your behalf. The estimate includes tax, delivery and a service fee. This is a real payment path.",
          "Zinc 将代你购买。预估金额含税费、运费和服务费。此处会进入真实付款流程。",
        )}
      </p>
      <div className="buyer-total">
        <span>{t("Estimated total", "预估含费总额")}</span>
        <b>{usd(q.total)}</b>
      </div>
      <div className="buyer-total">
        <span>{t("Possible card hold", "预计信用卡预授权")}</span>
        <b>{usd(q.hold)}</b>
      </div>
      {error ? (
        <p role="alert">
          {t(
            "The payment card didn't load or expired. Close this preview before trying again.",
            "确认卡未能加载或已过期。请先关闭预览再试。",
          )}
        </p>
      ) : confirm ? (
        <div ref={approval} className="buyer-help">
          <p>
            {t(
              "Only continue if the listed item and variant are correct. Enter your card, US address and phone on Stripe. The final total may differ.",
              "请先核对商品与规格。继续后只在 Stripe 页面填写卡号、美国收货地址和电话。最后总价可能变化。",
            )}
          </p>
          <label className="buyer-consent">
            <input
              type="checkbox"
              checked={us}
              disabled={disabled}
              onChange={(e) => setUs(e.target.checked)}
            />
            <span>
              {t(
                "I have a US delivery address and agree to this hold.",
                "我使用美国收货地址，并确认上述预授权金额。",
              )}
            </span>
          </label>
          <button
            type="button"
            className="primary"
            disabled={!us || disabled}
            onClick={(e) => {
              if (!e.isTrusted || !us || document.hidden) return;
              onConfirm({
                review: review.review,
                confirmation: review.app.result._meta.confirmation,
                accepts_us_only: true,
                total: q.total,
                hold: q.hold,
              });
            }}
          >
            {t("Request secure payment page", "获取本人付款页")}
          </button>
        </div>
      ) : (
        <>
          <small>
            {t(
              "Use Pay & place on the Zinc card to review the hold. You'll confirm again here before requesting payment.",
              "请核对下方 Zinc 官方卡片。点击 Pay & place 后，还需在 Alice 内确认才能获取付款页。",
            )}
          </small>
          {!ready && (
            <p role="status">
              {t("Opening Zinc's review…", "正在加载 Zinc 确认卡…")}
            </p>
          )}
          <iframe
            title={t("Zinc order review", "Zinc 官方订单确认")}
            ref={frame}
            sandbox="allow-scripts"
            src="/api/assistant/site-offers/zinc/confirm-card"
            referrerPolicy="no-referrer"
            style={{ height }}
          />
        </>
      )}
      <div className="site-actions">
        <button
          type="button"
          disabled={disabled}
          className="secondary"
          onClick={onClose}
        >
          {t("Close estimate", "关闭预览")}
        </button>
        <small>
          {record.label} · {record.selected.item_code}
        </small>
      </div>
    </div>
  );
}
