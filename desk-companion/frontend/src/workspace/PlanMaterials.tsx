import { useState } from "react";
import { ChevronDown, Copy, FileText } from "lucide-react";
import type { Translate } from "../types";
import type { PersonalPlan } from "./personalPlan";

function moment(stamp: string) {
  return stamp.slice(0, 16).replace("T", " ");
}

/** Prepare private copy on the device. No contacts, checkout links or confirmation numbers. */
export function prepareMaterials(card: PersonalPlan, t: Translate) {
  const first = card.events?.[0];
  const goal = card.title;
  if (card.kind === "meal" && first) {
    const when = moment(first.start_local);
    const place = first.location
      ? t(" at " + first.location, "在" + first.location)
      : "";
    return [
      t("Invitation draft", "邀请草稿"),
      t(
        "Are you free to meet for a meal on " +
          when +
          place +
          "? Please let me know if you have any dietary restrictions. I’ll confirm the table once we know the headcount.",
        "大家 " +
          when +
          " 方便" +
          place +
          "一起吃个饭吗？有忌口的话跟我说一声。等人数定了，我再确认订位。",
      ),
    ];
  }
  if (card.kind === "trip" && card.itinerary) {
    const trip = card.itinerary;
    const legs = trip.legs.map(
      (leg) =>
        leg.flight +
        "  " +
        leg.from +
        " " +
        moment(leg.depart) +
        " → " +
        leg.to +
        " " +
        moment(leg.arrive),
    );
    return [
      t("Travel brief", "行程备忘"),
      [
        goal +
          " · " +
          (card.mode === "sandbox"
            ? t("Test itinerary only", "沙盒行程，仅供演练")
            : t("Plan only", "计划草稿")),
        t(
          "This is not a booking confirmation. Times are local to each airport.",
          "以下均为机场当地时间，不能作为预订凭证。",
        ),
        "",
        ...legs,
        "",
        trip.stay,
        trip.checkin + " → " + trip.checkout,
        card.bag
          ? t("Checked bag target per person ", "每人托运需求 ") +
            card.bag +
            " kg"
          : "",
      ]
        .join("\n")
        .trim(),
    ];
  }
  if (card.kind === "project" && card.steps?.length) {
    const lines = [
      goal,
      card.due ? t("Due ", "截止 ") + moment(card.due) : "",
      card.timezone,
    ];
    if (card.events?.length)
      lines.push(
        "",
        ...card.events.map(
          (evt) =>
            moment(evt.start_local) +
            " – " +
            evt.end_local.slice(11, 16) +
            "  " +
            (evt.notes || evt.title),
        ),
      );
    lines.push(
      "",
      t("Checklist", "交付核对"),
      ...card.steps.map((s) => (s.done ? "[x] " : "[ ] ") + s.title),
    );
    return [t("Preparation brief", "准备提纲"), lines.join("\n")];
  }
  if (card.kind === "shopping" && card.steps?.length) {
    return [
      t("Shopping checklist", "采购备忘"),
      [
        goal,
        ...card.steps.map((s) => (s.done ? "[x] " : "[ ] ") + s.title),
      ].join("\n"),
    ];
  }
  return null;
}

export function PlanMaterials({
  card,
  t,
}: {
  card: PersonalPlan;
  t: Translate;
}) {
  const [state, setState] = useState<"copied" | "select">();
  const materials = prepareMaterials(card, t);
  if (!materials) return null;
  const [title, text] = materials;
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(text);
      setState("copied");
    } catch {
      setState("select");
    }
  };
  return (
    <details
      className="agenda-steps agenda-materials"
      onToggle={(e) => {
        setState(undefined);
        const box = e.currentTarget;
        if (box.open)
          requestAnimationFrame(() => {
            if (box.isConnected && box.open)
              box.scrollIntoView({ block: "nearest", behavior: "instant" });
          });
      }}
    >
      <summary>
        <FileText size={16} />
        {title}
        <ChevronDown size={15} />
      </summary>
      <div className="agenda-note-copy">{text}</div>
      <div className="agenda-actions">
        <button type="button" onClick={() => void copy()}>
          <Copy size={14} />
          {t("Copy", "复制")}
        </button>
        <small role="status">
          {state === "copied"
            ? t("Copied", "已复制")
            : state === "select"
              ? t("Select the text to copy it manually", "可选中上面的文字复制")
              : card.kind === "meal"
                ? t("Draft only. No messages sent.", "草稿，尚未发送。")
                : null}
        </small>
      </div>
    </details>
  );
}
