import { useCallback, useEffect, useRef, useState } from "react";
import { request, ApiError } from "../api";
import type { Translate } from "../types";
import { formatCurrencyMinor } from "./commercePresentation";
import { HotelSandboxCheckout } from "./HotelSandboxCheckout";

type Kind = "shop" | "air" | "catalog" | "hotel";
export type PriceAlertDraft = {
  ceiling_minor?: number;
  kind?: Kind;
  source_id?: string;
  source_version?: number;
  requires_amount?: boolean;
  unit_minor?: number;
  quantity?: number;
};
type Source = {
  kind: Kind;
  id: string;
  label: string;
  last_minor: number | null;
  adults?: number;
  bag_kg?: number;
  test_only?: boolean;
  source_version?: number;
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
type Page = {
  watches: Watch[];
  sources: Source[];
  background?: "on" | "quiet" | "off";
};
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
    case "PRICE_WATCH_ABOVE_TARGET":
      return t(
        "The rate is now above your target. No booking was made.",
        "刚核对的价格已高于目标，尚未订房。",
      );
    case "HOTEL_RATE_UNAVAILABLE":
      return t(
        "The same room and terms are unavailable.",
        "暂时没有符合原房型和条款的报价。",
      );
    case "PRICE_WATCH_INACTIVE":
      return t("This alert has ended.", "这项提醒已经结束。");
    case "SHOPIFY_RATE_LIMIT":
      return t(
        "Shopify is busy. Alice will check again.",
        "Shopify 暂时限流，Alice 会按间隔再查。",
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
  draft?: PriceAlertDraft;
}) {
  const [data, setData] = useState<Page>(empty),
    [source, setSource] = useState(preferred ?? draft?.source_id ?? ""),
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
  const [hotel, setHotel] = useState<{
    watch: string;
    id: string;
    chat: string;
  }>();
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
      setHotel(undefined);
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
  const candidates =
    draft?.kind && !draft.source_id
      ? options.filter(
          (s) =>
            s.kind === draft.kind ||
            (draft.kind === "shop" && s.kind === "catalog"),
        )
      : options;
  const chosen = source
    ? candidates.find((s) => s.id === source)
    : candidates.length === 1 && !draft
      ? candidates[0]
      : undefined;
  const needsSource = !source && candidates.length > 0 && !chosen;
  const selectSource = (value: string) => {
    setSource(value);
    if (source || chosen) setLimit("");
  };
  const changedRoom =
    chosen?.kind === "hotel" &&
    draft?.source_version !== undefined &&
    chosen.id === preferred &&
    chosen.source_version !== draft.source_version;
  async function reopenHotel(watch: Watch) {
    if (busy) return;
    const scope = gate.current;
    setBusy(true);
    setError("");
    setHotel(undefined);
    try {
      const current = await request<{ id: string; chat: string }>(
        root + "/" + watch.id + "/hotel-review",
        {
          method: "POST",
          body: JSON.stringify({ task_id: task ?? null }),
        },
      );
      if (gate.current === scope && current.id === watch.source_id)
        setHotel({ watch: watch.id, ...current });
    } catch (e) {
      if (gate.current === scope)
        setError((e as ApiError).code ?? "unavailable");
    } finally {
      if (gate.current === scope) setBusy(false);
    }
  }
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
      {data.background === "off" && (
        <p role="status">
          {t(
            "Background follow-up is off. Only manual checks will run.",
            "后台跟进已关闭，目前只能手动核价。",
          )}
        </p>
      )}
      {data.background === "quiet" && (
        <p>
          {t(
            "Quiet hours. Alice checks again before notifying you.",
            "免打扰时段内暂不推送，结束后会先复查。",
          )}
        </p>
      )}
      {data.watches.map((w) => {
        const pending = checking?.id === w.id || w.checking;
        const hit = w.state === "matched" || w.state === "ready";
        return (
          <article
            className="price-watch-row"
            id={"price-watch-" + w.id}
            key={w.id}
          >
            <strong>
              {w.kind === "hotel" && t("Test room · ", "测试房型 · ")}
              {w.label}
            </strong>
            <p>
              {w.kind === "catalog"
                ? t("Target subtotal", "目标商品小计")
                : t("Target total", "目标整单价")}{" "}
              {money(w.ceiling_minor)} ·{" "}
              {w.kind === "catalog" ? (
                t("Delivery and tax excluded", "不含运费和税费")
              ) : (
                <>
                  {t("Last quote", "上次报价")}{" "}
                  {w.last_minor == null
                    ? t("Awaiting a quote", "待核价")
                    : money(w.last_minor)}
                </>
              )}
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
                      ? w.kind === "catalog"
                        ? t("Checking Shopify…", "正在重新查货…")
                        : t(
                            "Checking the original seller…",
                            "正在向原商户核价…",
                          )
                      : hit
                        ? w.kind === "catalog"
                          ? t(
                              "A match was found. Recheck current stock and price.",
                              "已发现符合条件的商品，请重新核对库存和价格。",
                            )
                          : t("Target reached", "价格已达标")
                        : data.background === "off"
                          ? t("Paused", "已暂停")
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
                (w.kind === "catalog" || w.kind === "hotel"
                  ? hit
                  : w.last_minor != null &&
                    w.last_minor <= w.ceiling_minor) && (
                  <button
                    type="button"
                    className="secondary"
                    disabled={busy || pending}
                    onClick={() =>
                      w.kind === "hotel" ? void reopenHotel(w) : onReview(w.id)
                    }
                  >
                    {w.kind === "catalog"
                      ? t("See fresh matches", "按条件重新查货")
                      : w.kind === "hotel"
                        ? t(
                            "Recheck the original test room",
                            "重新核对原房型测试总价",
                          )
                        : t("Prepare a fresh quote", "按目标重新核价")}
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
            {hotel?.watch === w.id && hit && (
              <HotelSandboxCheckout review={hotel} t={t} />
            )}
          </article>
        );
      })}
      {needsSource ? (
        <label className="price-source-picker">
          {t("Which search should I watch?", "你想跟进哪一次查询？")}
          <select value="" onChange={(e) => selectSource(e.target.value)}>
            <option value="" disabled>
              {t("Choose a search", "选择要跟进的条件")}
            </option>
            {candidates.map((s) => (
              <option key={s.kind + s.id} value={s.id}>
                {s.label}
              </option>
            ))}
          </select>
        </label>
      ) : chosen ? (
        <form
          className="commerce-draft-form"
          onSubmit={(e) => {
            e.preventDefault();
            const cents = Math.round(Number(limit) * 100);
            if (chosen && !changedRoom && Number.isFinite(cents) && cents > 0)
              void post("", {
                kind: chosen.kind,
                source_id: chosen.id,
                source_version: chosen.source_version,
                ceiling_minor: cents,
                interval_minutes: cadence,
                hours,
              });
          }}
        >
          <fieldset disabled={busy || changedRoom}>
            <legend>{t("Set a price target", "设置到价提醒")}</legend>
            {candidates.length === 1 ? (
              <strong className="alert-source">{chosen.label}</strong>
            ) : (
              <label>
                {t("Search, basket or trip", "搜索条件、购物清单或行程")}
                <select
                  value={chosen.id}
                  onChange={(e) => selectSource(e.target.value)}
                >
                  {candidates.map((s) => (
                    <option key={s.kind + s.id} value={s.id}>
                      {s.label}
                    </option>
                  ))}
                </select>
              </label>
            )}
            {chosen.kind === "air" && (
              <small>
                {t(
                  `${chosen.adults} adult(s), ${chosen.bag_kg} kg checked per adult`,
                  `${chosen.adults} 位成人，每人托运 ${chosen.bag_kg} 公斤`,
                )}
              </small>
            )}
            {chosen.kind === "hotel" && (
              <small>
                {t(
                  `Test hotel · 1 room, ${chosen.adults} adult(s), full stay`,
                  `测试酒店 · 1 间房 · ${chosen.adults} 位成人 · 全程总价`,
                )}
              </small>
            )}
            {changedRoom && (
              <p role="alert">
                {t(
                  "The room changed. Return to the hotel card.",
                  "房型或日期已变，请返回酒店卡片重新选择。",
                )}
              </p>
            )}
            <div className="commerce-draft-fields">
              <label className="alert-amount">
                {chosen.kind === "catalog"
                  ? t("Maximum subtotal (HK$)", "目标商品小计（港元）")
                  : t("Maximum whole-order total (HK$)", "目标整单价（港元）")}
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
              {chosen.kind === "catalog"
                ? t(
                    "Alice saves these filters for this login, checks Shopify across sellers and alerts once. Items may differ. Delivery and taxes are extra. No automatic order.",
                    "本次登录内保存搜索条件，按原规格和预算跨店查货，达标提醒一次。款式可能不同，不含运费和税费，不会自动下单。",
                  )
                : chosen.kind === "hotel"
                  ? t(
                      "Alice checks the same hotel, dates, room, board and refund category in the Nuitée sandbox. One alert. No automatic booking or payment.",
                      "Alice 在 Nuitée 沙盒查同一酒店、日期、房型、餐食和退款类别，全程总价达标提醒一次，不会自动订房或付款。",
                    )
                  : t(
                      "Alice checks the original test merchant while this desk login is valid. When the total reaches your target, you get one reminder to review the price.",
                      "在本次桌面登录有效期内，Alice 会向原测试商户核价。整单价达到目标时提醒一次，由你决定是否购买。",
                    )}
            </small>
            {chosen.test_only && (
              <small>{t("Test checkout only", "仅测试付款")}</small>
            )}
            {draft?.unit_minor &&
              chosen.id === draft.source_id &&
              Math.round(Number(limit) * 100) === draft.ceiling_minor && (
                <small>
                  {t(
                    `Up to ${money(draft.unit_minor)} each × ${draft.quantity}`,
                    `每件最多 ${money(draft.unit_minor)} × ${draft.quantity} 件`,
                  )}
                </small>
              )}
            {draft?.requires_amount && (
              <small>
                {t(
                  "Enter one target in HKD.",
                  "请核对并填写一个港币目标金额。",
                )}
              </small>
            )}
            <button className="primary" type="submit">
              {t("Start price alert", "开始到价提醒")}
            </button>
          </fieldset>
        </form>
      ) : (
        (!data.watches.length ||
          (source &&
            !data.watches.some(
              (w) => w.id === source || w.source_id === source,
            ))) && (
          <p>
            {t(
              "Refresh a Shopify search in HKD, select a test room or open a supported test fare or basket.",
              "请先查一批港币商品、选定测试房型，或打开支持提醒的测试机票或购物清单。",
            )}
          </p>
        )
      )}
      {error && <p role="alert">{showError(error, t)}</p>}
    </section>
  );
}
