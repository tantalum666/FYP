/* Shows one Web Push message. The server sends nothing unless DESK_WEB_PUSH=1. */
self.addEventListener("push", (event) => {
  let data = {};
  try {
    data = event.data ? event.data.json() : {};
  } catch (_error) {
    data = {};
  }
  event.waitUntil((async () => {
    const saved = await caches.open(SHELL_CACHE).then(cache => cache.match("/.alice-notification-language")).catch(() => null);
    const language = saved ? await saved.text() : self.navigator?.language;
    let body = language?.toLowerCase().startsWith("zh") ? "你收到一条新消息。" : "You have a new message.";
    if (typeof data.preview_id === "string" && data.preview_id.length <= 80) {
      try {
        const response = await fetch("/api/notices/" + encodeURIComponent(data.preview_id) + "/preview", {
          credentials: "same-origin", cache: "no-store", headers: {"X-Desk-Request":"1"}, signal: AbortSignal.timeout(4000),
        });
        if (response.status === 401 || response.status === 403) return;
        if (response.ok) {
          const {preview} = await response.json();
          if (!preview || preview.tag !== data.tag) return;
          body = (language?.toLowerCase().startsWith("zh") ? preview.body_zh : preview.body) || body;
        }
      } catch { /* An offline browser keeps the private preview on the desk. */ }
    }
    return self.registration.showNotification("Alice", {
      body,
      tag: data.tag || "desk",
    });
  })());
});
self.addEventListener("notificationclick", event => {
  event.notification.close();
  event.waitUntil((async () => {
    const windows = await self.clients.matchAll({ type: "window", includeUncontrolled: true });
    const desk = windows.find(client => new URL(client.url).origin === self.location.origin &&
      ["/", "/index.html"].includes(new URL(client.url).pathname));
    if (desk) {
      await desk.focus();
      desk.postMessage({ type: "alice-open-conversation" });
    } else {
      await self.clients.openWindow("/?page=assistant&conversation=open");
    }
  })());
});
const SHELL_CACHE = "desk-shell-v1";
self.addEventListener("message", event => {
  if (event.data?.type === "notification-language" && ["zh","en"].includes(event.data.language)) {
    event.waitUntil(caches.open(SHELL_CACHE).then(cache => cache.put("/.alice-notification-language", new Response(event.data.language))));
  }
});
const SHELL_FILES = [
  "/index.html",
  "/manifest.webmanifest",
  "/manifest-device.webmanifest",
  "/manifest-phone.webmanifest",
  "/pwa.js",
  "/icon-192.png",
  "/icon-512.png",
];

function deskFetchPlan(href, method) {
  let url;
  try {
    url = new URL(href, self.location.origin);
  } catch (error) {
    return "network";
  }
  if (method !== "GET" || url.origin !== self.location.origin) return "network";
  if (url.pathname === "/api" || url.pathname.startsWith("/api/")) return "network";
  if (url.pathname === "/" || url.pathname === "/index.html") return "navigation";
  if (url.pathname.startsWith("/assets/") || SHELL_FILES.includes(url.pathname)) return "shell";
  return "network";
}

self.addEventListener("install", (event) => {
  event.waitUntil(caches.open(SHELL_CACHE).then((cache) => cache.addAll(SHELL_FILES)));
  self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((keys) =>
        Promise.all(keys.filter((key) => key !== SHELL_CACHE).map((key) => caches.delete(key))),
      )
      .then(() => self.clients.claim()),
  );
});

async function shellResponse(request) {
  const cache = await caches.open(SHELL_CACHE);
  const cached = await cache.match(request);
  try {
    const response = await fetch(request);
    if (response && response.ok && response.type === "basic") await cache.put(request, response.clone());
    return response;
  } catch (error) {
    return cached || Response.error();
  }
}

self.addEventListener("fetch", (event) => {
  const plan = deskFetchPlan(event.request.url, event.request.method);
  if (plan === "network") return;
  if (plan === "navigation") {
    event.respondWith(fetch(event.request).catch(() => caches.match("/index.html")));
    return;
  }
  event.respondWith(shellResponse(event.request));
});
