import { useEffect, useRef, useState } from "react";
import { Modal } from "../../components/Dialogs";
import { ApiError, request } from "../../api";
import type { Translate } from "../../types";
import { describeObservation, type DeskObservation } from "./deskVisionResult";
import { mountStation } from "./station/app.js";
import template from "./station/index.html?raw";
import stationStyle from "./station/style.css?inline";
import guide from "./station/l_shape_guide.svg?url";
import sample from "./station/sample.mp4?url";
import "./desk-vision.css";

async function analyze(payload: Record<string, unknown>, t: Translate) {
  try {
    return await request<DeskObservation>("/desk-vision/frame", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  } catch (error) {
    const messages: Record<string, string> = {
      DESK_VISION_UNAVAILABLE: t(
        "Vision is not installed on the connected desk.",
        "已连接的桌面尚未安装视觉组件。",
      ),
      DESK_VISION_BUSY: t(
        "The desk is processing another frame. Try again.",
        "桌面正在处理另一帧，请重试。",
      ),
      DESK_VISION_FRAME_TOO_LARGE: t(
        "Choose a smaller image.",
        "请选择一张较小的图片。",
      ),
      DESK_VISION_INVALID_FRAME: t(
        "Check the image and calibration, then try again.",
        "请检查图片与标定设置，再试一次。",
      ),
      AUTH_REQUIRED: t("Reconnect to the desk.", "请重新连接桌面。"),
    };
    throw new Error(
      messages[error instanceof ApiError ? error.code : ""] ??
        t(
          "The desk could not process this frame.",
          "桌面暂时无法处理这帧画面。",
        ),
    );
  }
}

export default function DeskVisionPanel({
  t,
  onClose,
  onUse,
}: {
  t: Translate;
  onClose: () => void;
  onUse: (summary: string) => void;
}) {
  const host = useRef<HTMLDivElement>(null);
  const station = useRef<HTMLElement | null>(null);
  const output = useRef<HTMLOutputElement>(null);
  const latest = useRef("");
  const [available, setAvailable] = useState(false);
  const [details, setDetails] = useState(false);
  const idle = t(
    "Choose a camera, an image or the sample.",
    "请选择相机、图片或生成样本。",
  );

  useEffect(() => {
    if (!host.current) return;
    let active = true;
    const surface = document.createElement("section");
    host.current.replaceChildren(surface);
    station.current = surface;
    const root = surface.attachShadow({ mode: "open" });
    const doc = new DOMParser().parseFromString(
      template.replace('src="/l_shape_guide.svg"', 'src="' + guide + '"'),
      "text/html",
    );
    const style = document.createElement("style");
    style.textContent = stationStyle;
    root.replaceChildren(
      style,
      ...doc.body.querySelectorAll(":scope > :not(script)"),
    );
    // The quick view and advanced view operate the same station controls.
    const sampleButton = root.getElementById("sample")!;
    const toolbar = root.querySelector(".toolbar")!;
    toolbar.insertBefore(sampleButton, root.getElementById("pause"));
    sampleButton.textContent = t("Try sample", "试用生成样本");
    const fileLabel = root.querySelector('label[for="file"]')!;
    fileLabel.textContent = t("Import image or video", "导入图片或录像");
    const dispose = mountStation(root, {
      loadLayout: () => request("/desk-vision/layout"),
      analyzeFrame: (payload) => analyze(payload, t),
      sampleUrl: sample,
      checkLayout: async (layout) => {
        try {
          return await request("/desk-vision/layout/validate", {
            method: "POST",
            body: JSON.stringify(layout),
          });
        } catch {
          throw new Error(
            t(
              "Check the measured reference layout.",
              "请核对参照牌的实测尺寸与摆放。",
            ),
          );
        }
      },
      labels: {
        cameraOn: t("Start camera", "开启摄像头"),
        cameraOff: t("Stop camera", "关闭摄像头"),
      },
      onError(message) {
        if (active && output.current) output.current.textContent = message;
      },
      onObservation(frame, source) {
        if (!active) return;
        const summary = frame
          ? describeObservation(frame, source ?? "", t)
          : "";
        if (output.current) output.current.textContent = summary || idle;
        if (Boolean(summary) !== Boolean(latest.current))
          setAvailable(Boolean(summary));
        latest.current = summary;
      },
    });
    return () => {
      active = false;
      dispose();
      latest.current = "";
      station.current = null;
      surface.remove();
    };
  }, [idle, t]);

  useEffect(() => {
    station.current?.toggleAttribute("data-details", details);
  }, [details, t]);

  return (
    <Modal
      title={t("Desk vision", "桌面识别")}
      closeLabel={t("Close", "关闭")}
      onClose={onClose}
      wide
      className="desk-vision-dialog"
      footer={
        <button
          className="primary"
          disabled={!available}
          onClick={() => {
            if (latest.current) onUse(latest.current);
          }}
        >
          {t("Use result in chat", "把结果带入对话")}
        </button>
      }
    >
      <p className="desk-vision-note">
        {t(
          "Your connected desk processes the image. You can add the text result to your draft.",
          "画面由已连接的桌面处理。你可以把识别结果加入对话草稿。",
        )}
      </p>
      <div className="desk-vision-summary">
        <output ref={output} aria-live="off">
          {idle}
        </output>
        <button
          type="button"
          aria-expanded={details}
          onClick={() => setDetails((v) => !v)}
          className="text-button"
        >
          {details
            ? t("Hide details", "收起详情")
            : t("Calibration & tracking", "标定与轨迹")}
        </button>
      </div>
      <div ref={host} />
    </Modal>
  );
}
