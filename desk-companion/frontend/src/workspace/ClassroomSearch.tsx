import { useState, type FormEvent } from "react";
import { DateTime } from "luxon";
import type { Translate } from "../types";

export type ClassroomQuery =
  | "browse_shop"
  | {
      origin: string[];
      destination: string[];
      departure: string;
      return_date?: string;
      adults: number;
      checked_bag_kg: number;
    };

function airportList(value: string) {
  return [
    ...new Set(
      value
        .trim()
        .toUpperCase()
        .split(/[\s,，/]+/),
    ),
  ];
}

export function ClassroomSearch({
  t,
  disabled,
  available,
  labelTestActions,
  onSearch,
}: {
  t: Translate;
  disabled: boolean;
  available: { shop: boolean; flights: boolean };
  labelTestActions: boolean;
  onSearch: (message: string, query: ClassroomQuery) => void;
}) {
  const today = DateTime.now().setZone("Asia/Hong_Kong").startOf("day");
  const [flight, setFlight] = useState(false);
  const [origin, setOrigin] = useState("HKG");
  const [destination, setDestination] = useState("NRT");
  const [departure, setDeparture] = useState(() =>
    today.plus({ days: 14 }).toISODate()!,
  );
  const [returnDate, setReturnDate] = useState(() =>
    today.plus({ days: 19 }).toISODate()!,
  );
  const [bag, setBag] = useState("20");
  const [adults, setAdults] = useState(1);
  const [error, setError] = useState("");

  function search(event: FormEvent) {
    event.preventDefault();
    const from = airportList(origin),
      to = airportList(destination);
    if (
      ![...from, ...to].every((code) => /^[A-Z]{3}$/.test(code)) ||
      from.some((code) => to.includes(code)) ||
      from.length * to.length > 4
    ) {
      setError(
        t(
          "Use distinct three-letter airport codes, for up to four routes.",
          "请输入不同的三字机场代码，一次最多比较四条航线。",
        ),
      );
      return;
    }
    const trip = `${from.join("/")} → ${to.join("/")}`;
    const dates = returnDate ? `${departure} / ${returnDate}` : departure;
    setError("");
    setFlight(false);
    onSearch(
      t(
        `Compare test flights ${trip}, ${dates}, ${adults} adult(s), ${bag} kg of checked baggage per person.`,
        `比较测试航班 ${trip}，${dates}，${adults} 位成人，每人托运行李至少 ${bag} 公斤。`,
      ),
      {
        origin: from,
        destination: to,
        departure,
        ...(returnDate ? { return_date: returnDate } : {}),
        adults,
        checked_bag_kg: Number(bag),
      },
    );
  }

  return (
    <section
      className="classroom-search"
      aria-label={t("Test purchases", "测试购买")}
    >
      <div className="classroom-search-actions">
        {available.shop && <button
          type="button"
          className="secondary"
          disabled={disabled}
          onClick={() => {
            setFlight(false);
            onSearch(
              t(
                "Browse the test shop and compare prices with delivery.",
                "逛逛测试商店，比较含运费总价。",
              ),
              "browse_shop",
            );
          }}
        >
          {labelTestActions ? t("Browse test shop", "逛测试商店") : t("Browse shop", "逛商店")}
        </button>}
        {available.flights && <button
          type="button"
          className="secondary"
          disabled={disabled}
          aria-expanded={flight}
          onClick={() => setFlight(!flight)}
        >
          {labelTestActions ? t("Find test flights", "查测试机票") : t("Find flights", "查机票")}
        </button>}
      </div>
      {available.flights && flight && (
        <form className="commerce-draft-form" onSubmit={search}>
          <fieldset disabled={disabled}>
            <legend>{t("Search test flights", "查询测试航班")}</legend>
            <div className="commerce-draft-fields">
              <label>
                {t("From (airport code)", "出发机场代码")}
                <input
                  required
                  maxLength={15}
                  value={origin}
                  onChange={(e) => setOrigin(e.target.value)}
                />
              </label>
              <label>
                {t("To (airport code)", "到达机场代码")}
                <input
                  required
                  maxLength={15}
                  value={destination}
                  onChange={(e) => setDestination(e.target.value)}
                />
              </label>
              <label>
                {t("Departure", "去程日期")}
                <input
                  type="date"
                  required
                  min={today.toISODate()!}
                  value={departure}
                  onChange={(e) => setDeparture(e.target.value)}
                />
              </label>
              <label>
                {t("Return (optional)", "回程日期（可选）")}
                <input
                  type="date"
                  min={departure}
                  value={returnDate}
                  onChange={(e) => setReturnDate(e.target.value)}
                />
              </label>
              <label>
                {t("Test adults", "测试成人人数")}
                <select
                  value={adults}
                  onChange={(e) => setAdults(Number(e.target.value))}
                >
                  <option value={1}>1</option>
                  <option value={2}>2</option>
                </select>
              </label>
              <label>
                {t("Checked baggage per person (kg)", "每人托运行李（公斤）")}
                <input
                  type="number"
                  required
                  min="0"
                  max="60"
                  step="1"
                  value={bag}
                  onChange={(e) => setBag(e.target.value)}
                />
              </label>
            </div>
            {error && <p role="alert">{error}</p>}
            <button type="submit" className="primary">
              {t("Compare fares", "比较票价")}
            </button>
          </fieldset>
        </form>
      )}
    </section>
  );
}
