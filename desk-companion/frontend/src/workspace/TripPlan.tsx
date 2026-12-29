import {
  BedDouble,
  CalendarCheck,
  Clock3,
  PlaneLanding,
  PlaneTakeoff,
  RefreshCw,
} from "lucide-react";
import { useEffect, useState } from "react";
import { request } from "../api";
import type { Translate } from "../types";
import { formatCurrencyMinor } from "./commercePresentation";
import "./trip-plan.css";
import { useCalendarLabel } from "./SharedAccess";

export type TripControl = {
  id: string;
  action:
    | "select"
    | "hotel"
    | "flights"
    | "refresh"
    | "retry"
    | "connections"
    | "late"
    | "overnight";
  number?: number;
};
type Segment = {
  from: string;
  to: string;
  depart: string;
  arrive: string;
  flight: string;
};
type Itinerary = {
  number: number;
  tag: "recommended" | "cheaper" | "dates" | "time" | "hotel" | "closer";
  departure: string;
  return_date: string;
  outbound: Segment[];
  inbound: Segment[];
  total_minor: number;
  air_minor: number;
  stay_minor: number;
  travel_minutes: number;
  usable_minutes: number;
  rushed?: boolean;
  weekdays: number;
  transfer_minutes: number;
  bag_kg?: number | null;
  stops: number;
  awkward: boolean;
  hotel: {
    name: string;
    room?: string;
    board?: string;
    refundable_tag?: string;
    distance_km?: number | null;
    area_distance_km?: number | null;
    rating?: number | null;
    reviews?: number | null;
  };
};
export type TravelPlan = {
  id: string;
  city: string;
  origin: string;
  airports: string[];
  google: "checked" | "not_connected" | "unavailable" | "reconnect";
  environment: "sandbox" | "production";
  assumptions: string[];
  checked_at: string;
  expires_at: string;
  adults: number;
  nights: number;
  budget_hkd?: number;
  checked_bag_kg: number;
  preference: string;
  watch_target?: number;
  hotel_brand?: string;
  pace?: "relaxed" | "full";
  refundable?: boolean;
  area?: string;
  nonstop: boolean;
  selected?: number;
  focused?: number;
  avoid_red_eye: boolean;
  max_weekdays?: number | null;
  return_by?: string | null;
  options: Itinerary[];
  faults: string[];
  problem?: string;
  periods: [string, string][];
  stats: {
    flights?: number;
    rooms?: number;
    conflicts?: number;
    eligible?: number;
    skipped: number;
    busy_dates?: string[];
    tradeoff?: { condition: "nonstop" | "return_by" | "avoid_red_eye" };
  };
};

function shortDate(day: string, t: Translate) {
  const date = new Date(day + "T00:00:00Z");
  return date.toLocaleDateString(t("en-GB", "zh-CN"), {
    month: "short",
    day: "numeric",
    weekday: "short",
    timeZone: "UTC",
  });
}
function duration(minutes: number, t: Translate) {
  const hours = Math.floor(minutes / 60),
    rest = minutes % 60;
  return t(
    `${hours}h${rest ? " " + rest + "m" : ""}`,
    `${hours}小时${rest ? rest + "分" : ""}`,
  );
}
function legText(segments: Segment[], t: Translate) {
  const start = segments[0],
    end = segments[segments.length - 1];
  const days =
    (Date.parse(end.arrive.slice(0, 10)) -
      Date.parse(start.depart.slice(0, 10))) /
    86400000;
  return (
    <>
      <span>
        {start.from} {start.depart.slice(11, 16)} → {end.to}{" "}
        {end.arrive.slice(11, 16)}
        {days !== 0 && (
          <sup className="trip-warning">
            {days === 1 ? t(" +1", " 次日") : (days > 0 ? "+" : "") + days}
          </sup>
        )}
      </span>
      <small>
        {segments.length === 1
          ? t("Nonstop", "直飞")
          : t(
              `${segments.length - 1} stop(s)`,
              `中转 ${segments.length - 1} 次`,
            )}
      </small>
    </>
  );
}

export function TripPlan({
  plan,
  t,
  disabled,
  choose,
  follow,
  inspect,
  current,
}: {
  plan: TravelPlan;
  t: Translate;
  current: boolean;
  disabled: boolean;
  choose: (words: string, control: TripControl) => void;
  follow: (number: number) => void;
  inspect: () => void;
}) {
  const [index, setIndex] = useState((plan.focused ?? plan.selected ?? 1) - 1);
  const [sync, setSync] = useState<"idle" | "pending" | "failed">("idle");
  const [expired, setExpired] = useState(
    () => Date.parse(plan.expires_at) <= Date.now(),
  );
  const flight = plan.options[index];
  const sandbox = plan.environment === "sandbox";
  const missingCalendar =
    plan.google === "unavailable" || plan.google === "reconnect";
  const status = useCalendarLabel(t, plan.google);
  const price = (n: number) => formatCurrencyMinor(n, "HKD", t);
  useEffect(() => {
    const check = () => setExpired(Date.parse(plan.expires_at) <= Date.now());
    const timer = setTimeout(
      check,
      Math.max(0, Date.parse(plan.expires_at) - Date.now() + 25),
    );
    document.addEventListener("visibilitychange", check);
    return () => {
      clearTimeout(timer);
      document.removeEventListener("visibilitychange", check);
    };
  }, [plan.expires_at]);
  const number = flight?.number;
  async function focus(i: number) {
    inspect();
    if (!current || expired) {
      setIndex(i);
      return;
    }
    setSync("pending");
    try {
      const tab = await request<{ focused: number }>("/assistant/trip-focus", {
        method: "POST",
        body: JSON.stringify({ id: plan.id, number: plan.options[i].number }),
      });
      setIndex(tab.focused - 1);
      setSync("idle");
    } catch {
      setIndex(i);
      setSync("failed");
    }
  }
  const selected = number !== undefined && plan.selected === number;
  const action = (words: string, verb: TripControl["action"]) =>
    choose(words, {
      id: plan.id,
      action: verb,
      ...(verb === "select" || verb === "hotel" || verb === "flights" ? { number } : {}),
    });
  const labels = {
    recommended: t("Top pick", "推荐"),
    cheaper: t("Lowest price", "更便宜"),
    dates: t("Other dates", "换日期"),
    time: t("More time", "省时间"),
    hotel: t("Another stay", "换酒店"),
    closer: t("Closer", "住更近"),
  };
  const room = flight?.hotel;
  const alternative =
    plan.stats.tradeoff &&
    (
      {
        nonstop: [t("Include connections", "也看看中转"), "connections"],
        return_by: [t("Include later arrivals", "放宽落地时间"), "late"],
        avoid_red_eye: [
          t("Include overnight flights", "也看看红眼航班"),
          "overnight",
        ],
      } as const
    )[plan.stats.tradeoff.condition];
  const meta = [
    plan.origin,
    t(`${plan.adults} adult(s)`, `${plan.adults} 位成人`),
    t(`${plan.nights} nights`, `${plan.nights} 晚`),
    ...(plan.max_weekdays != null
      ? [
          plan.max_weekdays === 0
            ? t("Weekends only", "仅周末")
            : t(
                `≤ ${plan.max_weekdays} weekdays`,
                `最多占用 ${plan.max_weekdays} 个平日`,
              ),
        ]
      : []),
    ...(plan.return_by
      ? [t(`Land by ${plan.return_by}`, `回程 ${plan.return_by} 前落地`)]
      : []),
    ...(plan.avoid_red_eye ? [t("No red-eyes", "避开红眼")] : []),
    ...(plan.nonstop ? [t("Nonstop", "只看直飞")] : []),
    ...(plan.refundable ? [t("Refundable rooms", "只看可退房型")] : []),
    ...(plan.budget_hkd
      ? [t("Budget ", "预算 ") + price(plan.budget_hkd * 100)]
      : []),
  ];
  return (
    <section
      className="trip-plan"
      data-quote-list="true"
      aria-label={t("Trip comparison", "机酒方案")}
    >
      <div className="trip-head">
        <strong>
          {plan.city} <small>· {meta.join(" · ")}</small>
        </strong>
        <span className={sandbox ? "trip-test" : ""}>
          Nuitée ·{" "}
          {sandbox ? t("Sandbox", "沙盒试算") : t("Search prices", "查询报价")}
        </span>
      </div>
      {!expired && current && (plan.faults.length > 0 || plan.google === "unavailable") && (
        <div className="trip-actions trip-warning" role="status">
          <span>{plan.google === "unavailable"
            ? t("Calendar incomplete. Dates are provisional.", "日历尚未核实，日期仅供参考。")
            : plan.faults.length > 1 ? t("Some quotes are missing.", "部分机酒报价未返回。")
            : plan.faults.includes("hotel") ? t("Some room rates are missing.", "部分酒店报价未返回。")
            : t("Some fares are missing.", "部分航班报价未返回。")}</span>
          <button type="button" disabled={disabled || sync === "pending"}
            onClick={() => action(plan.faults.length
              ? t("Retry missing quotes", "补查缺失报价") : t("Recheck my calendar", "再核对日历"), "retry")}>
            {plan.faults.length ? t("Retry missing quotes", "补查缺失报价") : t("Recheck my calendar", "再核对日历")}
          </button>
        </div>
      )}
      {expired && (
        <div role="status" className="trip-warning">
          {t("These quotes expired.", "报价已过期。")}
          {current && (
            <button
              disabled={disabled}
              type="button"
              onClick={() =>
                action(t("Recheck this trip", "按原条件重新查"), "refresh")
              }
            >
              {t("Recheck this trip", "按原条件重新查")}
            </button>
          )}
        </div>
      )}
      {plan.options.length > 1 && (
        <div
          className="trip-choices"
          role="group"
          aria-label={t("Compare options", "切换方案")}
        >
          {plan.options.map((item, i) => (
            <button
              key={item.number}
              type="button"
              aria-pressed={i === index}
              disabled={sync === "pending"}
              onClick={() => void focus(i)}
            >
              <span>
                {item.number} · {labels[item.tag]}
              </span>
              <b>{price(item.total_minor)}</b>
            </button>
          ))}
        </div>
      )}
      {sync === "failed" && (
        <small role="status">
          {t(
            "This preview didn't sync. Use the option number.",
            "当前预览未同步，请按编号选择。",
          )}
        </small>
      )}
      {flight && room ? (
        <div aria-live="polite">
          <div className="trip-date">
            <b>
              {shortDate(flight.departure, t)} —{" "}
              {shortDate(flight.return_date, t)}
            </b>
            {plan.options.length === 1 && (
              <strong>{price(flight.total_minor)}</strong>
            )}
            {current && !expired && (
              <div className="trip-actions">
                {flight &&
                  !missingCalendar &&
                  (selected ? (
                    <>
                      <button
                        type="button"
                        className="trip-primary"
                        disabled={disabled || sync === "pending"}
                        onClick={() => follow(number)}
                      >
                        {t("Prepare & monitor", "行前准备与跟进")}
                      </button>
                      <button
                        type="button"
                        disabled={disabled || sync === "pending"}
                        onClick={() =>
                          action(
                            t("Show these flights", "查看这套的航班"),
                            "flights",
                          )
                        }
                      >
                        {t("View flights", "查看航班")}
                      </button>
                      {sandbox && (
                        <button
                          type="button"
                          disabled={disabled || sync === "pending"}
                          onClick={() =>
                            action(
                              t("Show this room", "查看这套的房型"),
                              "hotel",
                            )
                          }
                        >
                          {t("View stay", "查看房型")}
                        </button>
                      )}
                    </>
                  ) : (
                    <>
                      <button
                        className="trip-primary"
                        type="button"
                        disabled={disabled || sync === "pending"}
                        onClick={() =>
                          action(
                            t(`Choose option ${number}`, `选第 ${number} 套`),
                            "select",
                          )
                        }
                      >
                        {t(`Choose option ${number}`, `选第 ${number} 套`)}
                      </button>
                      <button
                        type="button"
                        disabled={disabled || sync === "pending"}
                        onClick={() => follow(number)}
                      >
                        {plan.watch_target
                          ? t("Track below ", "跟进至 ") +
                            price(plan.watch_target)
                          : t("Prepare this trip", "准备这趟行程")}
                      </button>
                    </>
                  ))}
              </div>
            )}
          </div>
          <div className="trip-detail">
            <PlaneTakeoff size={16} />
            {legText(flight.outbound, t)}
          </div>
          <div className="trip-detail">
            <PlaneLanding size={16} />
            {legText(flight.inbound, t)}
          </div>
          <div className="trip-detail">
            <BedDouble size={16} />
            <span title={room.name}>
              {room.name.split(/\s+[-–]\s+formerly\s+/i)[0]}
              {plan.area && (
                <small className="trip-area">
                  {plan.area} ·{" "}
                  {room.area_distance_km != null
                    ? t(
                        `~${room.area_distance_km} km from area centre`,
                        `距区域参考点约 ${room.area_distance_km} 公里`,
                      )
                    : t("Name or address match", "按名称或地址匹配")}
                </small>
              )}
            </span>
            <small>
              {room.rating
                ? t(`Rated ${room.rating}`, `${room.rating} 分`)
                : t("Stay", "酒店")}
            </small>
          </div>
          <div
            className={`trip-detail trip-time${flight.rushed ? " trip-warning" : ""}`}
          >
            <Clock3 size={15} />
            <span>
              {t("Time in town ≈ ", "可游玩约 ")}
              {duration(flight.usable_minutes, t)}
            </span>
            <small>
              {t("Flying & stops ", "飞行及中转 ")}
              {duration(flight.travel_minutes, t)}
            </small>
          </div>
          <div className="trip-split">
            {t("Flights ", "往返机票 ")}
            {price(flight.air_minor)} + {t("Room ", "全程住宿 ")}
            {price(flight.stay_minor)}
          </div>
          {index > 0 && (
            <Tradeoff best={plan.options[0]} alternative={flight} t={t} />
          )}
        </div>
      ) : (
        plan.periods.length > 0 && (
          <div className="trip-missing">
            {t("Dates checked", "筛选日期")} ·{" "}
            {plan.periods.map(([a, b]) => `${a} – ${b}`).join(" / ")}
          </div>
        )
      )}
      <div className="trip-foot">
        <span>
          <CalendarCheck size={15} />
          {current && plan.google === "reconnect" ? (
            <a
              href="/?page=assistant&settings=connections"
              target="_blank"
              rel="noopener noreferrer"
            >
              {t("Reconnect Google Calendar", "重新连接 Google 日历")}
            </a>
          ) : (
            status
          )}
        </span>
        {current && !expired && (
          <div className="trip-actions">
            {alternative && (
              <button
                type="button"
                disabled={disabled}
                onClick={() =>
                  choose(alternative[0], {
                    id: plan.id,
                    action: alternative[1],
                  })
                }
              >
                {alternative[0]}
              </button>
            )}
            <button
              type="button"
              className="trip-recheck"
              disabled={disabled}
              onClick={() =>
                action(
                  t("Check dates and prices again", "重新查日历和机酒"),
                  "refresh",
                )
              }
            >
              <RefreshCw size={14} />
              {t("Recheck", "重新查")}
            </button>
          </div>
        )}
      </div>
      <TripEvidence
        plan={plan}
        t={t}
        flight={flight}
        inspect={inspect}
        missingCalendar={missingCalendar}
      />
    </section>
  );
}

function TripEvidence({
  plan,
  t,
  flight,
  inspect,
  missingCalendar,
}: {
  plan: TravelPlan;
  t: Translate;
  flight?: Itinerary;
  inspect: () => void;
  missingCalendar: boolean;
}) {
  const room = flight?.hotel;
  return (
    <details
      className="trip-evidence"
      onToggle={(e) => {
        if (e.currentTarget.open) inspect();
      }}
    >
      <summary>
        {t("Timing, rates and assumptions", "日历、报价与筛选依据")}
      </summary>
      <div>
        <span>
          {plan.google === "checked"
            ? t("Read both calendars.", "已读取两份日历。")
            : missingCalendar
              ? t(
                  "Only the local schedule could be checked. Check Google before deciding.",
                  "仅核对了本机安排，决定前需补查 Google 日历。",
                )
              : t(
                  "Includes local entries and imported copies only.",
                  "仅含本机日程和已导入的副本。",
                )}
          {t(
            " Checked the whole trip plus 3h before departure and 2h after return.",
            "按整段离家时间检查，另留出发前 3 小时及返程落地后 2 小时。",
          )}
        </span>
        {plan.stats.flights !== undefined && (
          <span>
            {t(
              `Compared ${plan.periods.length} date sets, ${plan.stats.flights} fares and ${plan.stats.rooms} room quotes. Excluded ${plan.stats.conflicts} trips for conflicts.`,
              `比较了 ${plan.periods.length} 组日期、${plan.stats.flights} 个航班报价与 ${plan.stats.rooms} 个房价，排除 ${plan.stats.conflicts} 个冲突航班组合。`,
            )}
          </span>
        )}
        {plan.stats.skipped > 0 && (
          <span>
            {t(
              "Discarded date windows with prior commitments",
              "已提前排除有日程冲突的日期组合",
            )}{" "}
            · {plan.stats.skipped}
            {plan.stats.busy_dates?.length
              ? " · " +
                plan.stats.busy_dates
                  .map((d) => shortDate(d, t))
                  .join(t(", ", "、"))
              : null}
          </span>
        )}
        {(plan.assumptions.includes("origin") ||
          plan.assumptions.includes("nights") ||
          plan.assumptions.includes("adults")) && (
          <span>
            {t("Assumptions", "暂按以下条件估算")} ·{" "}
            {[
              plan.assumptions.includes("origin") &&
                t(
                  "Hong Kong departure based on desk timezone",
                  "按桌面时区从香港出发",
                ),
              plan.assumptions.includes("nights") &&
                t(`${plan.nights} nights`, `${plan.nights} 晚`),
              plan.assumptions.includes("adults") && t("one adult", "1 位成人"),
            ]
              .filter(Boolean)
              .join(t(", ", "、"))}
          </span>
        )}
        {plan.assumptions.some((key) => key.startsWith("memory_")) && (
          <span>
            {t("Saved preferences", "已参考你保存的偏好")} ·{" "}
            {[
              plan.assumptions.includes("memory_origin") && plan.origin,
              plan.assumptions.includes("memory_nights") &&
                t(plan.nights + " nights", plan.nights + " 晚"),
              plan.assumptions.includes("memory_hotel_brand") &&
                plan.hotel_brand,
              plan.assumptions.includes("memory_pace") &&
                (plan.pace === "relaxed"
                  ? t("relaxed pace", "宽松行程")
                  : t("full days", "充实行程")),
              plan.assumptions.includes("memory_refundable") &&
                (plan.refundable
                  ? t("refundable", "可退房型")
                  : t("flexible terms", "退订不限")),
              plan.assumptions.includes("memory_nonstop") &&
                plan.nonstop &&
                t("nonstop only", "只坐直飞"),
              plan.assumptions.includes("memory_avoid_red_eye") &&
                plan.avoid_red_eye &&
                t("avoid red-eyes", "避开红眼"),
              plan.assumptions.includes("memory_preference") &&
                t("trip priorities", "机酒选择侧重"),
              plan.assumptions.includes("memory_checked_bag_kg") &&
                t(
                  `${plan.checked_bag_kg} kg checked`,
                  `托运 ${plan.checked_bag_kg} 公斤`,
                ),
            ]
              .filter(Boolean)
              .join(t(", ", "、"))}
          </span>
        )}
        {plan.assumptions.includes("nationality") && (
          <span>
            {t(
              "Sandbox hotel quotes use a sample guest from HK.",
              "沙盒房价使用香港测试旅客资料，不代表你的国籍。",
            )}
          </span>
        )}
        {flight && room && (
          <>
            <span>
              {t("Travel dates", "出行日期")} · {flight.departure} →{" "}
              {flight.return_date} ·{" "}
              {t("Airport local times", "均为机场当地时间")}
              {t(
                `. Touches ${flight.weekdays} weekdays including landing day.`,
                `。从出发到返程落地涉及 ${flight.weekdays} 个平日，按周一至周五计，含跨午夜抵达，未扣除公众假期。`,
              )}
            </span>
            <span>
              {flight.outbound
                .concat(flight.inbound)
                .map((s) => s.flight)
                .join(" · ")}
              {flight.bag_kg
                ? t(
                    ` · ${flight.bag_kg} kg checked per person`,
                    ` · 每人托运 ${flight.bag_kg} 公斤`,
                  )
                : t(" · No verified checked baggage", " · 未核实含托运")}
            </span>
            <span>
              {[
                /\s+[-–]\s+formerly\s+/i.test(room.name)
                  ? room.name
                  : undefined,
                room.room,
                room.board,
                room.refundable_tag === "RFN"
                  ? t("Refundable under conditions", "按条款退款")
                  : room.refundable_tag === "NRFN"
                    ? t("Non-refundable", "不可退款")
                    : undefined,
              ]
                .filter(Boolean)
                .join(" · ")}
            </span>
            <span>
              {room.area_distance_km != null
                ? t(
                    "Within 2.5 km straight line of the area reference point. ",
                    "按距区域参考点直线约 2.5 公里内筛选。",
                  )
                : room.distance_km != null &&
                  t(
                    `${room.distance_km} km straight line from the city reference point. `,
                    `距城市参考点直线约 ${room.distance_km} 公里。`,
                  )}
              {room.reviews
                ? t(
                    `${room.reviews.toLocaleString()} reviews`,
                    `${room.reviews.toLocaleString()} 条评价`,
                  )
                : null}
            </span>
            <span>
              {t(
                `Time in town counts 09:00–21:00, allowing about ${flight.transfer_minutes} minutes each way for airport transfers plus airport processing.`,
                `可游玩时间按当地 09:00–21:00 估算，已扣除进出机场时间和单程约 ${flight.transfer_minutes} 分钟接驳。`,
              )}
            </span>
            <span>
              {t(
                "Compared fares, time in town, connections, location, reviews and refunds. Excludes ground transfers and extras. Recheck prices and taxes before booking.",
                "综合机酒小计、可用时间、中转、酒店位置、评价和退改。未计地面交通与额外消费，税费及最终价格需在预订前复核。",
              )}
            </span>
          </>
        )}
      </div>
    </details>
  );
}

export function EarlierTrip({
  label,
  inspect,
  children,
}: {
  label: string;
  inspect: () => void;
  children: React.ReactNode;
}) {
  const [open, setOpen] = useState(false);
  return (
    <details
      className="commerce-history"
      onToggle={(event) => {
        inspect();
        setOpen(event.currentTarget.open);
      }}
    >
      <summary>{label}</summary>
      {open && children}
    </details>
  );
}

function Tradeoff({
  best,
  alternative,
  t,
}: {
  best: Itinerary;
  alternative: Itinerary;
  t: Translate;
}) {
  const cost = alternative.total_minor - best.total_minor;
  const extra = alternative.usable_minutes - best.usable_minutes;
  const price = formatCurrencyMinor(Math.abs(cost), "HKD", t);
  const changes = [
    cost === 0
      ? t("same total", "价格相同")
      : cost < 0
        ? t(`save ${price}`, `省 ${price}`)
        : t(`${price} more`, `多花 ${price}`),
    extra !== 0 &&
      (extra < 0
        ? t(
            `${duration(-extra, t)} less in town`,
            `少玩约 ${duration(-extra, t)}`,
          )
        : t(
            `${duration(extra, t)} more in town`,
            `多玩约 ${duration(extra, t)}`,
          )),
    best.stops !== alternative.stops &&
      t(
        `${alternative.stops} vs ${best.stops} connections`,
        `中转 ${best.stops} → ${alternative.stops} 次`,
      ),
  ].filter(Boolean);
  return (
    <div className="trip-comparison">
      {t("Compared to option 1", "与推荐方案相比")} · {changes.join(" · ")}
    </div>
  );
}
