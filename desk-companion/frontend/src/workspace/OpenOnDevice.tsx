import { ExternalLink } from "lucide-react";
import type { Translate } from "../types";
import { devicePage } from "./devicePage";

export function OpenOnDevice({
  request,
  t,
}: {
  request: { start_url?: string; allowed_origins?: string[] };
  t: Translate;
}) {
  const href = devicePage(request.start_url, request.allowed_origins);
  if (!href) return null;
  return (
    <a
      className="open-on-device"
      href={href}
      target="_blank"
      rel="noreferrer noopener"
      referrerPolicy="no-referrer"
      title={href}
    >
      <ExternalLink size={15} aria-hidden />
      {t("Open on this device", "在本机打开")} · {new URL(href).hostname}
    </a>
  );
}
