import React from "react";
import { isNative } from "./native";
import { StartupRetry, startupStylesReady } from "./Startup";
if (isNative) document.documentElement.classList.add("native-app");
import ReactDOM from "react-dom/client";
import "@fontsource-variable/inter";
import "./styles.css";
import { DraftGuardProvider } from "./components/DraftGuard";
import { App } from "./App";
import { WorkspaceProvider } from "./workspace/WorkspaceContext";
import "./workspace/workspace.css";
import "./web-workspace.css";
import "./conversation-workspace.css";
import "./phone/phone.css";
import "./companion/alice-home.css";
import "./companion/conversation-layout.css";
import "./workspace/workspace-frame.css";
import "./workspace/workspace-pages.css";
import "./workspace/workspace-secondary.css";
import { SharedCalendar } from "./workspace/SharedCalendar";
import { NativeSetup } from "./workspace/NativeSetup";
import { SharedAccess } from "./workspace/SharedAccess";
import { PhoneSync } from "./workspace/PhoneFeatures";
import { PostureCaptureProvider } from "./workspace/posture/PostureCaptureContext";

const PhoneApp = React.lazy(() =>
  import("./phone/PhoneApp").then(
    (module) => ({ default: module.PhoneApp }), () => ({ default: StartupRetry }),
  ),
);
const isPhone =
  isNative || new URLSearchParams(location.search).get("surface") === "phone";

const DeviceApp = React.lazy(() =>
  import("./device/DeviceApp").then(
    (module) => ({ default: module.DeviceApp }), () => ({ default: StartupRetry }),
  ),
);
const isDevice =
  new URLSearchParams(location.search).get("surface") === "device";
const isHeadStudy =
  new URLSearchParams(location.search).get("surface") === "head-history";
const HeadStudy = React.lazy(() =>
  import("./workspace/HeadStudy").then((module) => ({
    default: module.HeadStudy,
  })),
);
const DeveloperDiagnostics = import.meta.env.DEV ? React.lazy(() => import("./diagnostics").then(module => ({
  default: module.DeveloperDiagnostics,
}))) : null;
const modelParams = new URLSearchParams(location.search);
const isA1NativeReview = modelParams.get("surface") === "a1-history";
const A1NativeReview = React.lazy(() =>
  import("./workspace/A1NativeReview").then((module) => ({
    default: module.A1NativeReview,
  })),
);
const isExistingAvatar =
  ["head", "models", "a1"].includes(modelParams.get("surface") ?? "") ||
  (modelParams.get("surface") === "avatar" && modelParams.get("clean") !== "1");
const ExistingAvatar = React.lazy(() =>
  import("./workspace/ExistingAvatar").then((module) => ({
    default: module.ExistingAvatar,
  })),
);
const isCleanAvatar =
  modelParams.get("surface") === "avatar" && modelParams.get("clean") === "1";
const CleanAvatar = React.lazy(() =>
  import("./workspace/CleanAvatar").then((module) => ({
    default: module.CleanAvatar,
  })),
);

const application = (
  <React.StrictMode>
    <NativeSetup>
      {isA1NativeReview ? (
        <React.Suspense
          fallback={<div className="app-loading">Opening archived draft…</div>}
        >
          <A1NativeReview />
        </React.Suspense>
      ) : isCleanAvatar ? (
        <React.Suspense
          fallback={
            <div className="app-loading">Opening character output…</div>
          }
        >
          <CleanAvatar />
        </React.Suspense>
      ) : isExistingAvatar ? (
        <React.Suspense
          fallback={<div className="app-loading">Opening complete model…</div>}
        >
          <ExistingAvatar />
        </React.Suspense>
      ) : isHeadStudy ? (
        <React.Suspense
          fallback={<div className="app-loading">Opening A1 head study…</div>}
        >
          <HeadStudy />
        </React.Suspense>
      ) : new URLSearchParams(location.search).get("surface") === "share" ? (
        <SharedCalendar />
      ) : (
        <SharedAccess><DraftGuardProvider>
          <WorkspaceProvider>
            <PostureCaptureProvider>
              <PhoneSync />
              {isDevice ? (
                <React.Suspense
                  fallback={
                    <div
                      className="app-loading"
                      style={{
                        minHeight: "100dvh",
                        background: "#171C1F",
                        color: "#F1EDE5",
                      }}
                    >
                      Opening display…
                    </div>
                  }
                >
                  <DeviceApp />
                </React.Suspense>
              ) : DeveloperDiagnostics && modelParams.get("surface") === "operator" ? (
                <React.Suspense fallback={null}><DeveloperDiagnostics /></React.Suspense>
              ) : isPhone ? (
                <React.Suspense
                  fallback={
                    <div className="app-loading">Opening your companion…</div>
                  }
                >
                  <PhoneApp />
                </React.Suspense>
              ) : (
                <App />
              )}
            </PostureCaptureProvider>
          </WorkspaceProvider>
        </DraftGuardProvider></SharedAccess>
      )}
    </NativeSetup>
  </React.StrictMode>
);
const root = ReactDOM.createRoot(document.getElementById("root")!);
void startupStylesReady().then(ready => root.render(ready ? application : <StartupRetry />));
if (import.meta.hot) import.meta.hot.dispose(() => root.unmount());
