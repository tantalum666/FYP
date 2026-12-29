import { useState } from "react";
import { useSharedDesk } from "../workspace/SharedAccess";
import { CalendarDays, MoreHorizontal } from "lucide-react";
import { A1Canvas } from "./A1Canvas";
import type { Translate } from "../types";
import { PostureIndicator } from "../workspace/posture/PostureIndicator";

/** One licensed avatar and navigation treatment for all three home surfaces. */
export function AliceScene({
  t,
  active,
  motion,
  voiceState,
  listening = false,
  classroom = false,
  closeup = false,
  obscured,
  connection,
  onPlan,
  onMore,
  onReconnect,
}: {
  t: Translate;
  active: boolean;
  motion: boolean;
  voiceState: string;
  listening?: boolean;
  classroom?: boolean;
  closeup?: boolean;
  obscured: boolean;
  connection: "online" | "offline" | "connecting";
  onPlan: () => void;
  onMore: () => void;
  onReconnect?: () => void;
}) {
  const shared = useSharedDesk();
  const [failed, setFailed] = useState(false);
  const [hello, setHello] = useState(0);
  return (
    <>
      <div className="alice-scene" data-closeup={closeup || undefined} aria-hidden={obscured}>
        {failed || !motion ? (
          <img src="/avatars/alice/phone-fallback.jpg" alt="" />
        ) : (
          <A1Canvas
            active={active}
            framing={closeup ? "face" : "full"}
            action={hello ? "Wave" : "Idle"}
            nonce={hello}
            state={connection === "online" ? voiceState : "idle"}
            onError={() => setFailed(true)}
          />
        )}
        {!failed && motion && (
          <button
            className="alice-hello"
            type="button"
            aria-label={t("Say hello to Alice", "和 Alice 打个招呼")}
            title={t("Say hello to Alice", "和 Alice 打个招呼")}
            disabled={!active || obscured}
            onClick={() => setHello((value) => value + 1)}
          />
        )}
      </div>
      <div className="alice-scene-shade" />
      <header className="alice-home-header" inert={obscured}>
        <div className="alice-home-identity">
          <strong>Alice</strong>
          {classroom && <span>{t("Classroom sandbox · Test payments", "课堂沙盒 · 测试付款")}</span>}
          <span role="status">
            <i className={connection} />
            {connection === "online"
              ? listening
                ? t("Listening for Alice", "等待你叫 Alice")
                : shared ? t("Shared service connected", "已连接常在线服务") : t("Desk connected", "已连接桌面")
              : connection === "offline"
                ? t("Desk offline", "桌面离线")
                : t("Connecting…", "正在连接…")}
            <PostureIndicator t={t} />
          </span>
          {connection === "offline" && onReconnect && (
            <button className="alice-reconnect" onClick={onReconnect}>
              {t("Reconnect", "重新连接")}
            </button>
          )}
        </div>
        <nav aria-label={t("Home navigation", "首页导航")}>
          <button onClick={onPlan}>
            <CalendarDays size={20} />
            <span>{t("Plan", "计划")}</span>
          </button>
          <button className="alice-more-button" onClick={onMore}>
            <MoreHorizontal size={22} />
            <span>{t("More", "更多")}</span>
          </button>
        </nav>
      </header>
    </>
  );
}
