import { useState, type FormEvent } from "react";
import type { Translate } from "../types";
import { hkd } from "./commercePresentation";

export interface CatalogueQuery {
  search: string;
  quantity: number;
  currency?: "HKD";
  budget_minor?: number;
  required_attributes?: Record<string, string>;
}

export function CatalogueFilters({
  t,
  disabled,
  original,
  onSearch,
}: {
  t: Translate;
  disabled: boolean;
  original: Partial<CatalogueQuery>;
  onSearch: (message: string, query: CatalogueQuery) => void;
}) {
  const [search, setSearch] = useState(original.search ?? "");
  const [count, setCount] = useState(String(original.quantity ?? 1));
  const [budget, setBudget] = useState(
    original.budget_minor == null
      ? ""
      : (original.budget_minor / 100).toFixed(2),
  );
  function submit(event: FormEvent) {
    event.preventDefault();
    const limit = budget.trim() ? Math.round(Number(budget) * 100) : null;
    const quantity = Number(count),
      term = search.trim();
    const summary = term || t("all products", "全部商品");
    onSearch(
      t(
        `Compare ${summary}, quantity ${quantity}`,
        `比较${summary}，每款 ${quantity} 件`,
      ) +
        (limit == null
          ? ""
          : t(
              `, up to ${hkd(limit)} including delivery.`,
              `，含运费预算 ${hkd(limit)}。`,
            )),
      {
        search: term,
        quantity,
        ...(original.required_attributes
          ? { required_attributes: original.required_attributes }
          : {}),
        ...(limit == null ? {} : { currency: "HKD", budget_minor: limit }),
      },
    );
  }
  return (
    <details className="catalogue-filters">
      <summary>
        {t("Search products or change budget", "搜索商品或改预算")}
      </summary>
      <form className="commerce-draft-form" onSubmit={submit}>
        <fieldset disabled={disabled}>
          <legend>{t("Compare shop prices", "比较商店报价")}</legend>
          <div className="commerce-draft-fields">
            <label>
              {t("Product or category", "商品或类别")}
              <input
                value={search}
                maxLength={140}
                onChange={(e) => setSearch(e.target.value)}
              />
            </label>
            <label>
              {t("Quantity per option", "每款数量")}
              <input
                type="number"
                min={1}
                max={99}
                step={1}
                required
                value={count}
                onChange={(e) => setCount(e.target.value)}
              />
            </label>
            <label>
              {t("Budget incl. delivery (HK$)", "含运费预算（港元）")}
              <input
                type="number"
                min={0}
                max={10000000}
                step=".01"
                value={budget}
                onChange={(e) => setBudget(e.target.value)}
              />
            </label>
          </div>
          <button type="submit" className="secondary">
            {t("Search this shop", "搜索这家商店")}
          </button>
        </fieldset>
      </form>
    </details>
  );
}
