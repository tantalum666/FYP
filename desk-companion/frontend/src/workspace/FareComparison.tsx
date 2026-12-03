import type { Translate } from "../types";
import { formatCurrencyMinor } from "./commercePresentation";

export type FareMetric = "price" | "duration" | "both";
export interface FarePick {
  number: number;
  criterion: "price" | "duration";
  amount_minor: number;
  currency: string;
  seconds: number;
  stops: number;
  origin: string;
  destination: string;
  adults: number;
  bag_kg: number | null;
}
export interface ComparedFares {
  state: "compared" | "searching" | "no_verified_choice";
  metric: FareMetric;
  choices: FarePick[];
  eligible?: number;
  supplier_matches?: number;
  incomplete_routes?: number;
  nonstop?: boolean;
  selected?: number;
  changed?: boolean;
}
function duration(seconds: number, t: Translate) {
  const min = Math.ceil(seconds / 60),
    h = Math.floor(min / 60),
    m = min % 60;
  return h ? t(`${h}h ${m}m`, `${h} 小时 ${m} 分钟`) : t(`${m}m`, `${m} 分钟`);
}

export function FareComparison({
  value,
  t,
  busy,
  compare,
}: {
  value?: ComparedFares;
  t: Translate;
  busy: boolean;
  compare: (metric: FareMetric, pick: boolean, nonstop: boolean) => void;
}) {
  const winners =
    value?.choices.filter(
      (c, i, all) => all.findIndex((other) => other.number === c.number) === i,
    ) ?? [];
  return (
    <section
      className="fare-comparison"
      aria-label={t("Compare verified flights", "比较已核实的航班")}
    >
      {!value && (
        <div className="classroom-search-actions">
          <button
            className="secondary"
            type="button"
            disabled={busy}
            onClick={() => compare("both", false, false)}
          >
            {t("Compare totals and travel time", "比较总价与旅程用时")}
          </button>
          <button
            className="text-button"
            type="button"
            disabled={busy}
            onClick={() => compare("both", false, true)}
          >
            {t("Nonstop only", "只比较直飞")}
          </button>
        </div>
      )}
      {value?.state === "searching" && (
        <p role="status">
          {t("Waiting for the remaining airports", "正在等其余机场返回报价")}
        </p>
      )}
      {value?.state === "no_verified_choice" && (
        <p role="status">
          {value.nonstop
            ? t(
                "No verified nonstop option matches.",
                "当前没有符合条件且总价已核实的直飞选项。",
              )
            : t(
                "No current verified fare matches these requirements.",
                "暂时没有符合要求、总价已核实的报价。",
              )}
        </p>
      )}
      {value?.state === "compared" && (
        <>
          <strong>
            {t(
              `Compared ${value.eligible} verified party fares`,
              `已比较 ${value.eligible} 个已核实的整单报价`,
            )}
          </strong>
          {value.supplier_matches != null &&
            value.eligible != null &&
            value.supplier_matches > value.eligible && (
              <small>
                {t(
                  `The suppliers returned ${value.supplier_matches} matching fares.`,
                  `供应商共返回 ${value.supplier_matches} 个符合查询条件的票价。`,
                )}
              </small>
            )}
          {!!value.incomplete_routes && (
            <small>
              {t(
                "Some airports did not return verified offers.",
                "部分机场尚未返回可核实的报价。",
              )}
            </small>
          )}
          {value.changed && (
            <p role="status">
              {t(
                "The ranking changed during repricing. Compare the updated choices.",
                "核价时排序发生变化，请查看更新后的选项。",
              )}
            </p>
          )}
          {winners.map((w) => {
            const both =
              value.choices.filter((c) => c.number === w.number).length > 1;
            const criterion = both
              ? t("Lowest total and shortest travel time", "总价最低且用时最短")
              : w.criterion === "price"
                ? t("Lowest total", "整单总价最低")
                : t("Shortest travel time", "旅程用时最短");
            return (
              <div key={w.number} className="fare-comparison-row">
                <div>
                  <b>{criterion}</b>
                  <p>
                    {t("Option", "第")} {w.number}
                    {t("", " 项")} · {w.origin} → {w.destination} ·{" "}
                    {formatCurrencyMinor(w.amount_minor, w.currency)}
                  </p>
                  <small>
                    {t("Total time in transit", "在途共")}{" "}
                    {duration(w.seconds, t)} ·{" "}
                    {w.stops
                      ? t(
                          `${w.stops} total connection(s)`,
                          `共中转 ${w.stops} 次`,
                        )
                      : t("Nonstop", "直飞")}
                  </small>
                </div>
                {value.selected !== w.number && (
                  <button
                    type="button"
                    className="secondary"
                    disabled={busy}
                    onClick={() =>
                      compare(
                        both ? "both" : w.criterion,
                        true,
                        !!value.nonstop,
                      )
                    }
                  >
                    {t("Recheck this fare", "核对这班航班")}
                  </button>
                )}
              </div>
            );
          })}
        </>
      )}
      {value?.nonstop && (
        <button
          className="text-button"
          type="button"
          disabled={busy}
          onClick={() => compare("both", false, false)}
        >
          {t("Include connecting flights", "也比较中转航班")}
        </button>
      )}
    </section>
  );
}
