import { useEffect, useRef, useState } from "react";
import { ArrowLeft, RotateCcw } from "lucide-react";
import {
  MODELS,
  DEFAULT_APPEARANCE,
  appearanceRanges,
  readAppearance,
  saveAppearance,
  type Appearance,
  type NumericAppearance,
} from "../companion/appearance";
import type { Delivery } from "../companion/delivery";
import type { VrmViewer, VrmExpression } from "../companion/vrm-viewer";
import { useLocalVrmPreview } from "./useLocalVrmPreview";
import "./appearance-editor.css";

const ranges: [NumericAppearance, string, string][] = [
  ["headRatio", "Head proportion", "头部比例"],
  ["expressionStrength", "Expression intensity", "表情幅度"],
  ["mouthStrength", "Lip-sync opening", "说话口型"],
  ["gazeStrength", "Gaze tracking", "视线跟随"],
];
const gestures: [Delivery, string, string][] = [
  ["appreciate", "Thank you", "感谢"],
  ["amused", "Laugh", "笑声"],
  ["curious", "Curiosity", "好奇"],
  ["encourage", "Encourage", "鼓励"],
];
function languageOnEntry(): "zh" | "en" {
  const query = new URLSearchParams(location.search).get("lang");
  if (query === "zh" || query === "en") return query;
  try {
    return localStorage.getItem("desk.language") === "zh" ? "zh" : "en";
  } catch {
    return "en";
  }
}

export function ExistingAvatar() {
  const [lang, setLang] = useState(languageOnEntry);
  const t = (en: string, zh: string) => (lang === "zh" ? zh : en);
  const [saved, setSaved] = useState(readAppearance);
  const [draft, setDraft] = useState<Appearance>(saved);
  const [notice, setNotice] = useState<"saved" | "error" | null>(null);
  const [status, setStatus] = useState<"loading" | "ready" | "error">(
    "loading",
  );
  const [attempt, setAttempt] = useState(0);
  const [frame, setFrame] = useState<"portrait" | "full">("full");
  const [angle, setAngle] = useState(0);
  const [paused, setPaused] = useState(
    () => matchMedia("(prefers-reduced-motion: reduce)").matches,
  );
  const [expression, setExpression] = useState<VrmExpression>("neutral");
  const local = useLocalVrmPreview();
  const host = useRef<HTMLDivElement>(null);
  const viewer = useRef<VrmViewer | null>(null);
  const source =
    local.active && local.file ? local.file.bytes : MODELS[draft.model].file;
  const appearance = local.active ? DEFAULT_APPEARANCE : draft;
  const controls = useRef({ appearance, frame, angle, paused, expression });
  controls.current = { appearance, frame, angle, paused, expression };
  useEffect(() => {
    const old = document.title;
    document.title = t("Character & appearance · Alice", "角色与外观 · Alice");
    document.documentElement.lang = lang === "zh" ? "zh-Hans" : "en";
    return () => {
      document.title = old;
    };
  }, [lang]);
  useEffect(() => {
    if (local.loading) return;
    let alive = true,
      engine: VrmViewer | undefined;
    setStatus("loading");
    import("../companion/vrm-viewer")
      .then(({ VrmViewer: Viewer }) => {
        if (!alive || !host.current) return;
        engine = new Viewer(
          host.current,
          source,
          () => {
            if (!alive || !engine) return;
            const c = controls.current;
            engine.setAppearance(c.appearance);
            engine.framing(c.frame);
            engine.view(c.angle);
            engine.setPaused(c.paused);
            engine.setExpression(c.expression);
            setStatus("ready");
          },
          () => {
            if (alive) setStatus("error");
          },
          "editor",
        );
        viewer.current = engine;
      })
      .catch(() => {
        if (alive) setStatus("error");
      });
    return () => {
      alive = false;
      engine?.dispose();
      viewer.current = null;
    };
  }, [source, local.loading, attempt]);
  useEffect(() => {
    viewer.current?.setAppearance(appearance);
  }, [appearance]);
  useEffect(() => {
    viewer.current?.framing(frame);
    viewer.current?.view(angle);
  }, [frame, angle]);
  useEffect(() => {
    viewer.current?.setPaused(paused);
  }, [paused]);
  useEffect(() => {
    viewer.current?.setExpression(expression);
  }, [expression]);
  const ready = status === "ready" && !local.loading;
  const dirty = JSON.stringify(saved) !== JSON.stringify(draft);
  function edit<K extends keyof Appearance>(key: K, value: Appearance[K]) {
    setDraft((v) => ({ ...v, [key]: value }));
    setNotice(null);
  }
  function motion(value: Delivery) {
    setPaused(false);
    setExpression("neutral");
    viewer.current?.setPaused(false);
    viewer.current?.previewDelivery(value);
  }
  return (
    <main className="appearance-editor">
      <header className="editor-bar">
        <a
          href="/?page=assistant"
          aria-label={t("Back to Alice", "返回 Alice")}
        >
          <ArrowLeft size={18} />
          Alice
        </a>
        <h1>{t("Character & appearance", "角色与外观")}</h1>
        <button
          type="button"
          className="editor-save"
          disabled={!ready || local.active || !dirty}
          onClick={() => {
            if (saveAppearance(draft)) {
              setSaved(draft);
              setNotice("saved");
            } else setNotice("error");
          }}
        >
          {t("Save appearance", "保存外观")}
        </button>
      </header>
      <div className="editor-layout">
        <section
          className="editor-preview"
          aria-label={t("Character preview", "角色预览")}
        >
          <div
            className="editor-render"
            ref={host}
            aria-label={t("Drag to rotate the model", "拖动旋转模型")}
          />
          {status === "loading" && (
            <p className="editor-feedback" role="status">
              {t("Loading model…", "正在加载模型…")}
            </p>
          )}
          {status === "error" && (
            <button
              className="editor-feedback"
              onClick={() => setAttempt((n) => n + 1)}
            >
              {t("Reload model", "重新加载模型")}
            </button>
          )}
          <div
            className="editor-camera"
            role="group"
            aria-label={t("Camera", "预览视角")}
          >
            {(
              [
                [0, "Front", "正面"],
                [Math.PI / 6, "30°", "30°"],
                [Math.PI / 2, "Side", "侧面"],
                [Math.PI, "Back", "背面"],
              ] as const
            ).map(([a, en, zh]) => (
              <button
                key={a}
                aria-pressed={angle === a}
                disabled={!ready}
                onClick={() => {
                  setAngle(a);
                  viewer.current?.view(a);
                }}
              >
                {t(en, zh)}
              </button>
            ))}
            <button
              disabled={!ready}
              onClick={() =>
                setFrame((v) => (v === "full" ? "portrait" : "full"))
              }
            >
              {frame === "full" ? t("Face", "脸部") : t("Full body", "全身")}
            </button>
          </div>
        </section>
        <div className="editor-inspector">
          <section>
            <h2>{t("Model & colour", "模型与配色")}</h2>
            <label>
              {t("Model", "模型")}
              <select
                aria-label={t("Model", "模型")}
                value={local.active ? "local" : draft.model}
                disabled={local.loading}
                onChange={(e) => {
                  if (e.target.value === "local") {
                    local.select(true);
                    return;
                  }
                  local.select(false);
                  edit("model", e.target.value as Appearance["model"]);
                }}
              >
                {Object.entries(MODELS).map(([k, m]) => (
                  <option key={k} value={k}>
                    {t(m.nameEn, m.name)}
                  </option>
                ))}
                {local.file && <option value="local">{local.file.name}</option>}
              </select>
            </label>
            <label>
              {t("Hair colour", "发色")}
              <select
                aria-label={t("Hair colour", "发色")}
                disabled={!ready || local.active}
                value={draft.palette}
                onChange={(e) =>
                  edit("palette", e.target.value as Appearance["palette"])
                }
              >
                <option value="original">{t("Original", "原色")}</option>
                <option value="silver">{t("Silver ash", "银灰")}</option>
                <option value="chestnut">{t("Chestnut", "栗棕")}</option>
                <option value="charcoal">{t("Charcoal", "炭黑")}</option>
              </select>
            </label>
            <label>
              {t("Eye colour", "瞳色")}
              <select
                aria-label={t("Eye colour", "瞳色")}
                disabled={!ready || local.active}
                value={draft.iris}
                onChange={(e) =>
                  edit("iris", e.target.value as Appearance["iris"])
                }
              >
                <option value="original">{t("Original", "原色")}</option>
                <option value="hazel">{t("Hazel", "琥珀")}</option>
                <option value="green">{t("Sage", "灰绿")}</option>
                <option value="blue">{t("Blue", "雾蓝")}</option>
              </select>
            </label>
          </section>
          <section>
            <h2>{t("Proportions & expression", "比例与动态")}</h2>
            {ranges.map(([key, en, zh]) => (
              <label className="editor-range" key={key}>
                <span>{t(en, zh)}</span>
                <output>{Math.round(draft[key] * 100)}%</output>
                <input
                  type="range"
                  aria-label={t(en, zh)}
                  min={appearanceRanges[key][0]}
                  max={appearanceRanges[key][1]}
                  step=".01"
                  disabled={!ready || local.active}
                  value={draft[key]}
                  onChange={(e) => edit(key, Number(e.target.value))}
                />
              </label>
            ))}
            <button
              type="button"
              className="editor-reset"
              disabled={!ready || local.active}
              onClick={() => {
                setDraft({ ...DEFAULT_APPEARANCE, model: draft.model });
                setNotice(null);
              }}
            >
              <RotateCcw size={14} />
              {t("Reset parameters", "恢复默认参数")}
            </button>
          </section>
          <section>
            <h2>{t("Preview motion", "动作预览")}</h2>
            <div className="editor-chips">
              {gestures.map(([value, en, zh]) => (
                <button
                  type="button"
                  key={value}
                  disabled={!ready}
                  onClick={() => motion(value)}
                >
                  {t(en, zh)}
                </button>
              ))}
              {(
                [
                  ["smile", "Smile", "轻笑"],
                  ["blink", "Blink", "眨眼"],
                  ["speak", "Speaking", "说话"],
                ] as const
              ).map(([value, en, zh]) => (
                <button
                  type="button"
                  key={value}
                  disabled={!ready}
                  aria-pressed={expression === value}
                  onClick={() => {
                    const next = expression === value ? "neutral" : value;
                    setExpression(next);
                    viewer.current?.setExpression(next);
                  }}
                >
                  {t(en, zh)}
                </button>
              ))}
              <button
                type="button"
                disabled={!ready}
                aria-pressed={paused}
                onClick={() => setPaused((v) => !v)}
              >
                {paused ? t("Resume", "继续播放") : t("Pause", "暂停")}
              </button>
            </div>
          </section>
          <details className="editor-local">
            <summary>{t("Local VRM preview", "本地 VRM 预览")}</summary>
            <input
              aria-label={t("Select local VRM", "选择本地 VRM")}
              type="file"
              accept=".vrm"
              disabled={local.loading}
              onChange={(e) => {
                const f = e.currentTarget.files?.[0];
                e.currentTarget.value = "";
                if (f) {
                  setNotice(null);
                  void local.open(f);
                }
              }}
            />
            <p>
              {t(
                "Self-contained VRM files up to 64 MiB stay on this device.",
                "可预览纹理内嵌的 VRM，最大 64 MiB。文件保存在本机。",
              )}
            </p>
            {local.file && (
              <button
                type="button"
                disabled={local.loading}
                onClick={() => void local.forget()}
              >
                {t("Remove local preview", "移除本地预览")}
              </button>
            )}
          </details>
          {local.error && (
            <p role="alert">
              {local.error === "file"
                ? t(
                    "Choose a valid self-contained VRM.",
                    "请选择有效且纹理内嵌的 VRM。",
                  )
                : t(
                    "Could not update local model storage.",
                    "未能更新本机模型存储。",
                  )}
            </p>
          )}
          {notice && (
            <p role="status">
              {notice === "saved"
                ? t(
                    "Appearance saved for Alice on this device.",
                    "外观已应用到这台设备的 Alice。",
                  )
                : t("Could not save the appearance.", "未能保存外观。")}
            </p>
          )}
          <footer>
            {!local.active && draft.model === "alice" && (
              <>
                Alice Chan (Uniform ver.) ·{" "}
                <a href="https://github.com/yuna0x0/AliceChan">
                  edisonlee55 / yuna0x0
                </a>{" "}
                · <a href="/avatars/alice/LICENSE.md">CC BY-SA 4.0</a> ·{" "}
                {t("Adapted by Group 2", "Group 2 改编")}
              </>
            )}
            {!local.active && draft.model !== "alice" && (
              <a href="/avatars/open-models/source.json">
                {t("Model credits & licence", "模型来源与许可")}
              </a>
            )}
            <button
              onClick={() => {
                const v = lang === "zh" ? "en" : "zh";
                setLang(v);
                try {
                  localStorage.setItem("desk.language", v);
                } catch {
                  /* current tab */
                }
              }}
            >
              {lang === "zh" ? "English" : "简体中文"}
            </button>
          </footer>
        </div>
      </div>
    </main>
  );
}
