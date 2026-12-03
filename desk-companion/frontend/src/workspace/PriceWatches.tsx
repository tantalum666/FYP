import { useCallback, useEffect, useRef, useState } from "react";
import { request, ApiError } from "../api";
import type { Translate } from "../types";
import { formatCurrencyMinor } from "./commercePresentation";

type Kind = "shop" | "air";
type Source = {
  kind: Kind;
  id: string;
  label: string;
  last_minor: number | null;
  adults?: number;
  bag_kg?: number;
};
type Watch = {
  kind: Kind;
  id: string;
  source_id: string;
  label: string;
  ceiling_minor: number;
  interval_minutes: number;
  state: string;
  expires: string;
  checked_at: string | null;
  last_minor: number | null;
  reason: string | null;
  armed: boolean;
  checking: boolean;
};
type Page = { watches: Watch[]; sources: Source[] };
const empty: Page = { watches: [], sources: [] };
function showError(code: string, t: Translate) {
  switch (code) {
    case "PRICE_WATCH_ALREADY_ACTIVE":
      return t(
        "A reminder already covers this quote. Stop it before changing the target.",
        "这份报价已有提醒。可以停掉原提醒后更改目标。",
      );
    case "PRICE_WATCH_LIMIT":
      return t(
        "Eight price alerts are already active.",
        "已有八项价格提醒，先停掉一项即可新增。",
      );
    case "PRICE_WATCH_SOURCE_CHANGED":
      return t(
        "The original basket or itinerary changed. Choose its latest quote.",
        "原清单或行程已变化，请选择最新报价。",
      );
    case "PRICE_WATCH_QUOTE_UNAVAILABLE":
      return t(
        "A matching supplier total is unavailable.",
        "暂未取得符合条件的整单价。",
      );
    case "PRICE_WATCH_PARTIAL_AIRPORTS":
      return t(
        "A supplier could only verify some of the requested airports.",
        "部分机场暂未返回，已核对其他机场的报价。",
      );
    case "SHOP_OVER_BUDGET":
      return t(
        "The current basket exceeds its original budget.",
        "当前整篮总价超过原预算。",
      );
    default:
      return t(
        "The desk could not verify this price yet.",
        "暂未核实本次价格。",
      );
  }
}
export function PriceWatches({
  t,
  task,
  onReview,
  preferred,
  draft,
}: {
  t: Translate;
  task?: string;
  onReview: (id: string) => void;
  preferred?: string;
  draft?: { ceiling_minor?: number; kind?: "shop" | "air" };
}) {
  const [data, setData] = useState<Page>(empty),
    [source, setSource] = useState(preferred ?? ""),
    [limit, setLimit] = useState(
      draft?.ceiling_minor == null
        ? ""
        : (draft.ceiling_minor / 100).toFixed(2),
    );
  const [cadence, setCadence] = useState(15),
    [hours, setHours] = useState(4),
    [busy, setBusy] = useState(false),
    [error, setError] = useState("");
  const [checking, setChecking] = useState<{
    id: string;
    at: string | null;
    until: number;
  } | null>(null);
  const root = "/assistant/price-watches";
  const gate = useRef(0),
    requestNumber = useRef(0);
  const refresh = useCallback(async () => {
    const serial = ++requestNumber.current,
      scope = gate.current;
    try {
      const page = await request<Page>(
        root + (task ? "?task_id=" + encodeURIComponent(task) : ""),
      );
      if (scope !== gate.current || serial !== requestNumber.current) return;
      setData(page);
      setError("");
      setChecking((old) =>
        old &&
        Date.now() < old.until &&
        page.watches.some(
          (w) =>
            w.id === old.id &&
            w.checked_at === old.at &&
            w.state === "watching",
        )
          ? old
          : null,
      );
    } catch (e) {
      if (scope === gate.current && serial === requestNumber.current)
        setError((e as ApiError).code ?? "unavailable");
    }
  }, [task]);
  useEffect(() => {
    void refresh();
    const clear = () => {
      gate.current++;
      setData(empty);
      setChecking(null);
      setBusy(false);
      setError("");
    };
    for (const e of [
      "desk:auth-required",
      "desk:session",
      "desk:personal-context",
    ])
      window.addEventListener(e, clear);
    return () => {
      gate.current++;
      for (const e of [
        "desk:auth-required",
        "desk:session",
        "desk:personal-context",
      ])
        window.removeEventListener(e, clear);
    };
  }, [refresh]);
  const interval = checking ? 1800 : 20000;
  const focused = useRef("");
  useEffect(() => {
    if (
      preferred &&
      focused.current !== preferred &&
      data.watches.some((w) => w.id === preferred)
    ) {
      document
        .getElementById("price-watch-" + preferred)
        ?.scrollIntoView({ block: "nearest" });
      focused.current = preferred;
    }
  }, [data.watches, preferred]);
  useEffect(() => {
    const id = setInterval(() => {
      if (!document.hidden) void refresh();
    }, interval);
    const visible = () => {
      if (!document.hidden) void refresh();
    };
    document.addEventListener("visibilitychange", visible);
    return () => {
      clearInterval(id);
      document.removeEventListener("visibilitychange", visible);
    };
  }, [refresh, interval]);
  const options = data.sources.filter(
    (s) =>
      !data.watches.some(
        (w) =>
          w.kind === s.kind && w.source_id === s.id && w.state !== "changed",
      ),
  );
  const chosen =
    options.find((s) => s.id === source) ??
    (draft?.kind ? options.find((s) => s.kind === draft.kind) : options[0]);
  const money = (v: number) => formatCurrencyMinor(v, "HKD", t);
  const time = (v: string) =>
    new Intl.DateTimeFormat(t("en-HK", "zh-HK"), {
      dateStyle: "short",
      timeStyle: "short",
      timeZone: "Asia/Hong_Kong",
    }).format(new Date(v));
  async function post(path: string, input: object, watch?: Watch) {
    if (busy) return;
    const scope = gate.current;
    setBusy(true);
    setError("");
    try {
      await request(root + path, {
        method: "POST",
        ...(watch ? { headers: { Prefer: "respond-async" } } : {}),
        body: JSON.stringify({ ...input, task_id: task ?? null }),
      });
      if (gate.current !== scope) return;
      if (watch)
        setChecking({
          id: watch.id,
          at: watch.checked_at,
          until: Date.now() + 180000,
        });
      await refresh();
    } catch (e) {
      if (gate.current === scope)
        setError((e as ApiError).code ?? "unavailable");
    } finally {
      if (gate.current === scope) setBusy(false);
    }
  }
  return (
    <section
      className="commerce-order price-watches"
      aria-label={t("Price alerts", "价格提醒")}
    >
      <h3>{t("Price alerts", "价格提醒")}</h3>
      {data.watches.map((w) => {
        const pending = checking?.id === w.id || w.checking;
        const hit = w.state === "matched" || w.state === "ready";
        return (
          <article
            className="price-watch-row"
            id={"price-watch-" + w.id}
            key={w.id}
          >
            <strong>{w.label}</strong>
            <p>
              {t("Target total", "目标整单价")} {money(w.ceiling_minor)} ·{" "}
              {t("Last quote", "上次报价")}{" "}
              {w.last_minor == null
                ? t("Awaiting a quote", "待核价")
                : money(w.last_minor)}
            </p>
            <p role="status">
              {w.state === "purchased"
                ? t(
                    "Purchased · receipt available in Purchase history",
                    "已购买，可在购买记录查看收据",
                  )
                : w.state === "purchase_started"
                  ? t(
                      "Purchase submitted · check the original order",
                      "已提交购买，请查看原单进度",
                    )
                  : w.state === "changed"
                    ? t("Original terms changed", "原清单或行程已变化")
                    : pending
                      ? t("Checking the original seller…", "正在向原商户核价…")
                      : hit
                        ? t("Target reached", "价格已达标")
                        : !w.armed
                          ? t(
                              "Last price was within target. Alerts start after it rises and drops again.",
                              "上次报价已在目标内。价格先回升，再降到目标时会提醒。",
                            )
                          : t(
                              `Checking every ${w.interval_minutes} minutes`,
                              `每 ${w.interval_minutes} 分钟核价`,
                            )}
            </p>
            {w.reason && <small>{showError(w.reason, t)}</small>}
            <small>
              {w.checked_at && (
                <>
                  {t("Checked", "核价时间")} {time(w.checked_at)} ·{" "}
                </>
              )}
              {t("Ends", "截止")} {time(w.expires)} HKT
            </small>
            <div className="classroom-search-actions">
              {["watching", "ready", "matched"].includes(w.state) &&
                w.last_minor != null &&
                w.last_minor <= w.ceiling_minor && (
                  <button
                    type="button"
                    className="secondary"
                    disabled={busy || pending}
                    onClick={() => onReview(w.id)}
                  >
                    {t("Prepare a fresh quote", "按目标重新核价")}
                  </button>
                )}
              {w.state === "watching" && (
                <button
                  type="button"
                  className="text-button"
                  disabled={busy || pending}
                  onClick={() => void post("/" + w.id + "/check", {}, w)}
                >
                  {t("Check now", "立即核价")}
                </button>
              )}
              <button
                type="button"
                className="text-button"
                disabled={busy}
                onClick={() => void post("/" + w.id + "/stop", {})}
              >
                {t("Stop alert", "停止提醒")}
              </button>
            </div>
          </article>
        );
      })}
      {chosen ? (
        <form
          className="commerce-draft-form"
          onSubmit={(e) => {
            e.preventDefault();
            const cents = Math.round(Number(limit) * 100);
            if (chosen && Number.isFinite(cents) && cents > 0)
              void post("", {
                kind: chosen.kind,
                source_id: chosen.id,
                ceiling_minor: cents,
                interval_minutes: cadence,
                hours,
              });
          }}
        >
          <fieldset disabled={busy}>
            <legend>{t("Set a price target", "设置到价提醒")}</legend>
            <label>
              {t("Basket or itinerary", "购物清单或行程")}
              <select
                value={chosen.id}
                onChange={(e) => setSource(e.target.value)}
              >
                {options.map((s) => (
                  <option key={s.kind + s.id} value={s.id}>
                    {s.label}
                  </option>
                ))}
              </select>
            </label>
            {chosen.kind === "air" && (
              <small>
                {t(
                  `${chosen.adults} adult(s), ${chosen.bag_kg} kg checked per adult`,
                  `${chosen.adults} 位成人，每人托运 ${chosen.bag_kg} 公斤`,
                )}
              </small>
            )}
            <div className="commerce-draft-fields">
              <label>
                {t("Maximum whole-order total (HK$)", "目标整单价（港元）")}
                <input
                  type="number"
                  min=".01"
                  step=".01"
                  max="10000000"
                  value={limit}
                  required
                  placeholder={
                    chosen.last_minor != null
                      ? (chosen.last_minor / 100).toFixed(2)
                      : undefined
                  }
                  onChange={(e) => setLimit(e.target.value)}
                />
              </label>
              <label>
                {t("Check every", "核价间隔")}
                <select
                  value={cadence}
                  onChange={(e) => setCadence(Number(e.target.value))}
                >
                  {[5, 15, 30, 60].map((n) => (
                    <option key={n} value={n}>
                      {t(`${n} min`, `${n} 分钟`)}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                {t("Watch for", "持续时间")}
                <select
                  value={hours}
                  onChange={(e) => setHours(Number(e.target.value))}
                >
                  {[1, 4, 8, 24].map((n) => (
                    <option key={n} value={n}>
                      {t(`${n} h`, `${n} 小时`)}
                    </option>
                  ))}
                </select>
              </label>
            </div>
            <small>
              {t(
                "Alice checks the original test merchant while this desk login is valid. When the total reaches your target, you get one reminder to review the price.",
                "在本次桌面登录有效期内，Alice 会向原测试商户核价。整单价达到目标时提醒一次，由你决定是否购买。",
              )}
            </small>
            <button className="secondary" type="submit">
              {t("Start price alert", "开始到价提醒")}
            </button>
          </fieldset>
        </form>
      ) : (
        !data.watches.length && (
          <p>
            {t(
              "Open a test basket or search for a classroom flight first.",
              "先在对话中准备一篮测试商品，或查询一趟课堂航班。",
            )}
          </p>
        )
      )}
      {error && <p role="alert">{showError(error, t)}</p>}
    </section>
  );
}
