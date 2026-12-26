import { useEffect, useRef, useState } from "react";
import { useDraftGuard } from "../components/DraftGuard";
import { errorText, write } from "../api";
import type { Translate } from "../types";
import { useWorkspace } from "./WorkspaceContext";
import type { WorkspacePreferences } from "./types";
import { BrowserReminders } from "./BrowserReminders";

export function ExtrasPanel({ t }: { t: Translate }) {
  const { data, refresh } = useWorkspace();
  const saved = data?.calendar_extras.preferences;
  const [form, setForm] = useState<WorkspacePreferences | null>(null),
    [busy, setBusy] = useState(false),
    [error, setError] = useState<unknown>(null),
    [notice, setNotice] = useState("");
  const baseline = useRef<WorkspacePreferences | null>(null);
  useDraftGuard(
    !!form &&
      !!baseline.current &&
      JSON.stringify(form) !== JSON.stringify(baseline.current),
    busy,
  );
  useEffect(() => {
    if (saved && !form) {
      setForm(saved);
      baseline.current = saved;
    }
  }, [saved, form]);
  if (!form || !saved)
    return <p>{t("Loading preferences…", "正在读取偏好…")}</p>;
  const change = <K extends keyof WorkspacePreferences>(
    key: K,
    value: WorkspacePreferences[K],
  ) => {
    setForm({ ...form, [key]: value });
    setNotice("");
  };
  async function save(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const { version, ...preferences } = form!;
      const next = await write<WorkspacePreferences>("/workspace/preferences", {
        expected_version: version,
        preferences,
      });
      setForm({ ...preferences, version: next.version });
      baseline.current = { ...preferences, version: next.version };
      await refresh();
      setNotice(t("Preferences saved.", "偏好已保存。"));
    } catch (e) {
      setError(e);
    } finally {
      setBusy(false);
    }
  }
  return (
    <form className="workspace-panel" onSubmit={save}>
      <h3>{t("Calendar display", "日历显示")}</h3>
      <div className="workspace-form-grid">
        <label className="field">
          {t("Weather location", "天气地区")}
          <select
            value={form.weather_location}
            onChange={(e) =>
              change(
                "weather_location",
                e.target.value as "none" | "hong_kong" | "automatic",
              )
            }
          >
            <option value="none">{t("Not selected", "未选择")}</option>
            <option value="automatic">
              {t("Device location · Hong Kong fallback", "设备定位 · 香港备用")}
            </option>
            <option value="hong_kong">
              {t("Hong Kong Observatory", "香港天文台")}
            </option>
          </select>
        </label>
        <label className="field">
          {t("Public holidays", "公众假期")}
          <select
            value={form.holiday_region}
            onChange={(e) =>
              change("holiday_region", e.target.value as "none" | "hong_kong")
            }
          >
            <option value="none">{t("Not selected", "未选择")}</option>
            <option value="hong_kong">
              {t("Hong Kong · 2025–2027", "香港 · 2025–2027")}
            </option>
          </select>
        </label>
      </div>
      <p className="workspace-hint">
        {t(
          "Weather is fetched only after a location is selected. Holiday dates are public holidays, not a calculation of leave entitlement.",
          "选择地区后才读取天气。此处为公众假期，不计算个人休假资格。",
        )}
      </p>
      <label className="check-field">
        <input
          type="checkbox"
          checked={form.show_lunar}
          onChange={(e) => change("show_lunar", e.target.checked)}
        />
        {t("Show the Chinese lunar date", "显示农历日期")}
      </label>
      <section className="workspace-section">
        <h3>{t("Reminders & quiet hours", "提醒与安静时段")}</h3>
        {data?.principal.kind === "owner" && <label className="field">
          {t("Notification preview", "通知预览")}
          <select value={form.notification_preview ?? "generic"}
            onChange={e => change("notification_preview", e.target.value as "generic" | "details")}>
            <option value="generic">{t("Only show “You have a new message”", "仅显示「收到一条新消息」")}</option>
            <option value="details">{t("Show reminder details on the lock screen", "在锁屏和横幅上显示提醒详情")}</option>
          </select>
        </label>}
        <label className="field">
          {t("Reminder strength", "提醒方式")}
          <select
            value={form.reminder_strength}
            onChange={(e) =>
              change("reminder_strength", e.target.value as "silent" | "chime")
            }
          >
            <option value="silent">{t("On-screen only", "仅屏幕显示")}</option>
            <option value="chime">
              {t("On-screen + desk chime", "屏幕与桌面提示音")}
            </option>
          </select>
        </label>
        <p className="workspace-hint">
          {t(
            "The desk screen must also enable sound once. Quiet hours suppress sound, not calendar reminders.",
            "桌面屏幕还需首次启用声音。安静时段只暂停声音，不隐藏日历提醒。",
          )}
        </p>
        <label className="check-field">
          <input
            type="checkbox"
            checked={form.quiet_enabled}
            onChange={(e) => change("quiet_enabled", e.target.checked)}
          />
          {t("Use quiet hours", "启用安静时段")}
        </label>
        <div className="workspace-form-grid">
          <label className="field">
            {t("From", "开始")}
            <input
              type="time"
              required
              value={form.quiet_start}
              onInput={(e) => change("quiet_start", e.currentTarget.value)}
            />
          </label>
          <label className="field">
            {t("Until", "结束")}
            <input
              type="time"
              required
              value={form.quiet_end}
              onInput={(e) => change("quiet_end", e.currentTarget.value)}
            />
          </label>
        </div>
        <label className="check-field">
          <input
            type="checkbox"
            checked={form.daily_brief_enabled}
            onChange={(e) => change("daily_brief_enabled", e.target.checked)}
          />
          {t("Morning calendar briefing", "早晨行程简报")}
        </label>
        <label className="field">
          {t("Briefing time", "简报时间")}
          <input
            type="time"
            required
            value={form.daily_brief_time}
            onInput={(e) => change("daily_brief_time", e.currentTarget.value)}
          />
        </label>
        <label className="check-field">
          <input
            type="checkbox"
            checked={form.evening_check_enabled}
            onChange={(e) => change("evening_check_enabled", e.target.checked)}
          />
          {t("Evening check-in", "晚间检查")}
        </label>
        <label className="field">
          {t("Check-in time", "检查时间")}
          <input
            type="time"
            required
            value={form.evening_check_time}
            onInput={(e) => change("evening_check_time", e.currentTarget.value)}
          />
        </label>
        <p className="workspace-hint">
          {t(
            "Morning and evening check-ins use these times and the quiet hours above. Each one explains why it fired. They do not create a second reminder schedule.",
            "早晨简报和晚间检查使用这里的时间和上方的安静时段。每一条都会说明触发原因，不会另建一套提醒。",
          )}
        </p>
      </section>
      <section className="workspace-section">
        <h3>{t("How I should talk and interrupt", "我该怎么说、何时打扰")}</h3>
        <label className="field">
          {t("Tone", "语气")}
          <select
            value={form.tone}
            onChange={(e) => change("tone", e.target.value as "plain" | "warm")}
          >
            <option value="plain">{t("Plain", "平实")}</option>
            <option value="warm">{t("Warm", "温暖")}</option>
          </select>
        </label>
        <label className="field">
          {t("Verbosity", "详略")}
          <select
            value={form.verbosity}
            onChange={(e) =>
              change("verbosity", e.target.value as "brief" | "normal")
            }
          >
            <option value="brief">{t("Brief", "简短")}</option>
            <option value="normal">{t("Normal", "平常")}</option>
          </select>
        </label>
        {data?.voice.provider === "openai_live" && data.principal.kind === "owner" &&
          form.speech_eagerness !== undefined && (
            <label className="field">
              <span id="voice-reply-timing-label">{t("Voice reply timing", "语音回复时机")}</span>
              <select
                value={form.speech_eagerness}
                disabled={busy}
                onChange={(e) =>
                  change("speech_eagerness", e.target.value as WorkspacePreferences["speech_eagerness"])
                }
                aria-labelledby="voice-reply-timing-label"
                aria-describedby="voice-reply-timing-hint"
              >
                <option value="low">{t("Give me more time", "多等一下")}</option>
                <option value="medium">{t("Balanced", "自然")}</option>
                <option value="high">{t("Reply sooner", "尽快回答")}</option>
              </select>
              <small id="voice-reply-timing-hint" className="workspace-hint">
                {t(
                  "Applies next call. Choose more time for pauses. Faster replies may interrupt you.",
                  "下次通话生效。说话常停顿可选「多等一下」。「尽快回答」有时会打断你。",
                )}
              </small>
            </label>
          )}
        {data?.voice.supports_webrtc && data.principal.kind === "owner" && (
          <label className="field">
            <span>{t("Voice connection", "语音连接")}</span>
            <select value={form.voice_webrtc ? "fast" : "standard"}
              disabled={busy} onChange={e => change("voice_webrtc", e.target.value === "fast")}>
              <option value="fast">{t("Fast start and video", "快速接话和实时画面")}</option>
              <option value="standard">{t("Standard audio", "普通语音")}</option>
            </select>
            <small className="workspace-hint">
              {t("Preparation uses no microphone. In a call, standby still sends audio and is billed. End the call to stop.",
                "准备连接时不开麦。通话中待机会继续传音并计费，结束通话即可停止。")}
            </small>
          </label>
        )}
        <label className="field">
          {t("Proactivity", "主动程度")}
          <select
            value={form.proactivity}
            onChange={(e) =>
              change("proactivity", e.target.value as "off" | "low" | "normal")
            }
          >
            <option value="off">{t("Off", "关闭")}</option>
            <option value="low">{t("Low", "较少")}</option>
            <option value="normal">{t("Normal", "平常")}</option>
          </select>
        </label>
        <p className="workspace-hint">
          {t(
            "Alice can connect new information to your tasks and suggest what needs attention. Low shows only important findings; Off pauses proactive research and email follow-up. Sending and purchases keep their separate controls.",
            "Alice 会联系新信息与手头的事，主动提醒值得关注的变化。较少只提示重要发现；关闭会暂停主动分析和邮件跟进。发信与购买仍单独控制。",
          )}
        </p>
        {form.proactivity !== "off" && data?.initiative?.mail_check && (
          <small>
            {data.initiative.mail_check.available
              ? t("Last Gmail check", "上次查看 Gmail") +
                " · " +
                new Date(data.initiative.mail_check.at).toLocaleString()
              : data.initiative.mail_check.error === "APP_RECONNECT_REQUIRED"
                ? t("Reconnect Gmail in Apps to resume mail reminders.", "到应用连接重新授权 Gmail 即可恢复邮件提醒。")
                : t("Gmail is temporarily unavailable. Alice will retry automatically.", "Gmail 暂时未响应，Alice 会自动重试。")}
          </small>
        )}
      </section>
      <section className="workspace-section">
        <h3>{t("Companion", "桌面助理")}</h3>
        {data?.principal.kind === "owner" && <BrowserReminders t={t} />}
        <label className="check-field">
          <input
            type="checkbox"
            checked={form.voice_enabled}
            onChange={(e) => change("voice_enabled", e.target.checked)}
          />
          {t("Allow the local wake-word worker", "允许本地唤醒词工作进程")}
        </label>
        <p className="workspace-hint">
          {t(
            "The local worker listens for its configured phrase before opening a voice session. It requires a microphone and an installed wake model.",
            "本地进程检测配置的唤醒词后才打开语音会话，需要麦克风和已安装的唤醒模型。",
          )}
        </p>
        <label className="field">
          {t("Always-on display scene", "常亮画面")}
          <select
            value={form.avatar_display}
            onChange={(e) =>
              change(
                "avatar_display",
                e.target.value as "calendar" | "companion",
              )
            }
          >
            <option value="calendar">{t("Calendar", "日历")}</option>
            <option value="companion">
              {t("Companion & next event", "角色与下一项日程")}
            </option>
          </select>
        </label>
      </section>
      <button className="primary" disabled={busy}>
        {t("Save preferences", "保存偏好")}
      </button>
      {notice && <p role="status">{notice}</p>}
      {!!error && (
        <p className="error-message" role="alert">
          {errorText(error, t)}
        </p>
      )}
    </form>
  );
}
