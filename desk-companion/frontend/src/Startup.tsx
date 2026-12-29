import { interfaceLanguage } from "./interfaceLanguage";

// Chrome may still expose a sheet after a failed fetch. Check the actual
// cascade before mounting a private UI, and retry only the entry stylesheet.
function applied() {
  return getComputedStyle(document.documentElement).getPropertyValue("--alice-shell-ready").trim() === "1";
}

export async function startupStylesReady() {
  if (applied()) return true;
  const link = document.querySelector<HTMLLinkElement>(
    'link[rel="stylesheet"][href^="/assets/index-"]',
  );
  if (!link) return false;
  return new Promise<boolean>(resolve => {
    const replacement = link.cloneNode(false) as HTMLLinkElement;
    replacement.onload = () => resolve(applied());
    replacement.onerror = () => resolve(false);
    link.replaceWith(replacement);
  });
}

export function StartupRetry() {
  const zh = interfaceLanguage(navigator.language.startsWith("zh") ? "zh" : "en") === "zh";
  return (
    <div className="alice-startup" role="alert">
      <strong>Alice</strong>
      <span>{zh ? "页面没能完整打开，请检查网络后重试。" : "The page couldn't finish loading. Check your connection and try again."}</span>
      <button type="button" onClick={() => location.reload()}>{zh ? "重新加载" : "Reload"}</button>
    </div>
  );
}
