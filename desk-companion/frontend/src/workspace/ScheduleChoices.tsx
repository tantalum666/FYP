import { CalendarClock } from "lucide-react";
import type { Translate } from "../types";
import type { PlanAction, ScheduleOptions } from "./personalPlan";

export function ScheduleChoices({
  options,
  message,
  t,
  send,
  disabled,
}: {
  options: ScheduleOptions;
  message: string;
  t: Translate;
  send: PlanAction;
  disabled: boolean;
}) {
  const expired = Date.parse(options.expires) <= Date.now();
  return (
    <div data-read-start className="schedule-choices">
      <p>{message}</p>
      {expired ? (
        <small>
          {t(
            "This preview expired. Check availability again.",
            "这次试排已过期，请重新核对时间。",
          )}
        </small>
      ) : (
        options.choices.map(({ sessions, minutes }, i) => (
          <button
            key={i}
            type="button"
            disabled={disabled}
            onClick={() =>
              send(
                t(
                  `Try ${sessions} × ${minutes} min`,
                  `试排 ${sessions} 次，每次 ${minutes} 分钟`,
                ),
                { id: options.id, action: "adjust", number: i + 1 },
              )
            }
          >
            <CalendarClock size={17} aria-hidden="true" />
            {t(
              `Preview ${sessions} × ${minutes} min`,
              `试排 ${sessions} 次，每次 ${minutes} 分钟`,
            )}
          </button>
        ))
      )}
    </div>
  );
}
