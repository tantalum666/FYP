import { useState, type FormEvent } from "react";
import type { Translate } from "../types";
import { hkd, type SandboxShop } from "./commercePresentation";

interface ChangeLine {
  action: "add" | "set";
  product: string;
  quantity: number;
}

export interface BasketChange {
  changes: ChangeLine[];
  currency?: "HKD";
  budget_minor?: number;
}

function linesOf(order: SandboxShop) {
  if (order.edit_lines) return order.edit_lines;
  const quote = order.quote;
  if (!quote) return [];
  if ("item_names" in quote)
    return quote.terms.items.map((line) => ({
      product: line.sku,
      name: quote.item_names[line.product_id],
      quantity: line.quantity,
    }));
  return [
    {
      product: quote.terms.sku,
      name: quote.name,
      quantity: quote.terms.quantity,
    },
  ];
}

export function BasketQuantityEditor({
  order,
  t,
  disabled,
  onPrice,
  onClose,
}: {
  order: SandboxShop;
  t: Translate;
  disabled: boolean;
  onPrice: (message: string, change: BasketChange) => void;
  onClose: () => void;
}) {
  const lines = linesOf(order);
  const [counts, setCounts] = useState(() =>
    lines.map((line) => String(line.quantity)),
  );
  const [product, setProduct] = useState("");
  const [quantity, setQuantity] = useState("1");
  const [budget, setBudget] = useState(() =>
    order.budget_minor == null ? "" : (order.budget_minor / 100).toFixed(2),
  );
  const [error, setError] = useState("");

  function price(event: FormEvent) {
    event.preventDefault();
    const changes: ChangeLine[] = [];
    const summary: string[] = [];
    lines.forEach((line, index) => {
      const count = Number(counts[index]);
      if (count !== line.quantity) {
        changes.push({ action: "set", product: line.product, quantity: count });
        summary.push(
          t(`${line.name} × ${count}`, `${line.name} 改为 ${count} 件`),
        );
      }
    });
    if (product.trim()) {
      const productName =
        order.catalogue_items?.find((item) => item.sku === product.trim())
          ?.name ?? product.trim();
      changes.push({
        action: "add",
        product: product.trim(),
        quantity: Number(quantity),
      });
      summary.push(
        t(
          `add ${productName} × ${quantity}`,
          `加购 ${productName} × ${quantity}`,
        ),
      );
    }
    const minor = budget.trim() ? Math.round(Number(budget) * 100) : null;
    const amountChanged = minor != null && minor !== order.budget_minor;
    if (!changes.length && !amountChanged) {
      setError(
        t(
          "Change a quantity, add a product or enter a new budget.",
          "请调整数量、加购商品，或填写新的预算。",
        ),
      );
      return;
    }
    if (amountChanged)
      summary.push(t(`budget ${hkd(minor)}`, `预算调整到 ${hkd(minor)}`));
    onPrice(summary.join(t(", ", "，")), {
      changes,
      ...(amountChanged ? { currency: "HKD", budget_minor: minor } : {}),
    });
  }

  return (
    <form
      className="commerce-draft-form basket-quantity-editor"
      onSubmit={price}
    >
      <fieldset disabled={disabled}>
        <legend>{t("Edit this basket", "调整这份清单")}</legend>
        {lines.map((line, index) => (
          <label key={line.product} className="basket-quantity-line">
            {line.name}
            <input
              aria-label={t(`Quantity for ${line.name}`, `${line.name}数量`)}
              type="number"
              min="0"
              max="99"
              step="1"
              required
              value={counts[index] ?? ""}
              onChange={(e) =>
                setCounts(
                  counts.map((value, i) =>
                    i === index ? e.target.value : value,
                  ),
                )
              }
            />
          </label>
        ))}
        {order.catalogue_items?.some(
          (item) => !lines.some((line) => line.product === item.sku),
        ) && (
          <div
            className="classroom-search-actions"
            role="group"
            aria-label={t("Products just compared", "刚比较过的商品")}
          >
            {order.catalogue_items
              .filter(
                (item) => !lines.some((line) => line.product === item.sku),
              )
              .map((item) => (
                <button
                  key={item.sku}
                  type="button"
                  className="secondary"
                  aria-pressed={product === item.sku}
                  onClick={() => setProduct(item.sku)}
                >
                  {t(`Add ${item.name}`, `加购 ${item.name}`)}
                </button>
              ))}
          </div>
        )}
        <div className="commerce-draft-fields">
          <label>
            {t("Add a product", "加购商品")}
            <input
              maxLength={140}
              value={product}
              onChange={(e) => setProduct(e.target.value)}
            />
          </label>
          <label>
            {t("Quantity to add", "加购数量")}
            <input
              type="number"
              min="1"
              max="99"
              step="1"
              required={!!product.trim()}
              value={quantity}
              onChange={(e) => setQuantity(e.target.value)}
            />
          </label>
          <label>
            {t("Budget incl. delivery (HK$)", "含运费预算（港元）")}
            <input
              type="number"
              min="0"
              max="10000000"
              step="0.01"
              required={order.budget_minor != null}
              value={budget}
              onChange={(e) => setBudget(e.target.value)}
            />
          </label>
        </div>
        {error && <p role="alert">{error}</p>}
        <div className="classroom-search-actions">
          <button type="submit" className="primary">
            {t("Reprice basket", "核对新总价")}
          </button>
          <button type="button" className="secondary" onClick={onClose}>
            {t("Close editor", "收起编辑")}
          </button>
        </div>
      </fieldset>
    </form>
  );
}
