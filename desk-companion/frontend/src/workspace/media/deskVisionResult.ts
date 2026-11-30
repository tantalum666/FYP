import type { Translate } from "../../types";

export interface DeskObservation {
  status: string;
  coordinate_units: "mm" | "px";
  coordinate_quality?: "approximate";
  pose: [number, number, number] | null;
  ids: number[];
  reference_ids_used?: number[];
  semantic_status: string;
  obstacles: Array<{ name: string; label: string; source?: string }>;
}

export function describeObservation(
  result: DeskObservation,
  source: string,
  t: Translate,
) {
  const origin =
    source === "sample"
      ? t("Generated sample", "生成样本")
      : source === "camera"
        ? t("Camera frame", "相机画面")
        : t("Imported frame", "导入画面");
  const facts: string[] = [];
  if (result.ids.length)
    facts.push(t("Markers", "定位牌") + " " + result.ids.join(", "));
  if (result.pose && ["TRACKING", "OUTSIDE_TABLE"].includes(result.status)) {
    const pixels = result.coordinate_units === "px";
    const label = pixels ? "px" : "cm";
    const scale = pixels ? 1 : 10;
    const coords = result.pose
      .slice(0, 2)
      .map((v) => Number((v / scale).toFixed(pixels ? 0 : 1)));
    const approx =
      result.coordinate_quality === "approximate"
        ? t("approximately ", "约 ")
        : "";
    facts.push(
      t("ID 4 at ", "ID 4 位于 ") +
        approx +
        "(" +
        coords.join(", ") +
        ") " +
        label,
    );
    if (result.status === "OUTSIDE_TABLE")
      facts.push(t("Outside the measured area", "超出标定区域"));
  } else {
    const states: Record<string, string> = {
      WAITING_REFERENCES: t(
        "Too few reference markers to locate ID 4",
        "参照牌不足，无法定位 ID 4",
      ),
      DUPLICATE_ID: t(
        "Duplicate marker ID; position unavailable",
        "定位牌编号重复，位置未知",
      ),
      INVALID_GEOMETRY: t(
        "Calibration did not match this frame",
        "画面与标定不符，位置未知",
      ),
    };
    facts.push(states[result.status] ?? t("ID 4 not visible", "未看到 ID 4"));
  }
  const objects = result.obstacles.filter(
    (item) => item.source !== "background_difference",
  );
  if (objects.length)
    facts.push(
      t("Objects", "物品") +
        " " +
        objects
          .slice(0, 8)
          .map((o) => t(o.name, o.label))
          .join(", "),
    );
  if (result.semantic_status === "unavailable")
    facts.push(t("Object recognition unavailable", "物品模型未就绪"));
  if (result.semantic_status === "ready" && !objects.length)
    facts.push(t("No supported objects detected", "未识别到支持类别的物品"));
  const changes = result.obstacles.length - objects.length;
  if (changes)
    facts.push(t("Unclassified changes", "未分类变化区域") + " × " + changes);
  return [origin, ...facts].join(" · ");
}
