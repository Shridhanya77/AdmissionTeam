"use client";

import { useEffect, useRef, useState } from "react";

declare global {
  interface Window {
    turnstile?: {
      render: (
        element: HTMLElement,
        options: {
          sitekey: string;
          callback: (token: string) => void;
          "expired-callback"?: () => void;
          "error-callback"?: (errorCode?: string) => void;
          theme?: "light" | "dark" | "auto";
          retry?: "auto" | "never";
          "refresh-expired"?: "auto" | "manual" | "never";
        },
      ) => string;
      remove?: (widgetId: string) => void;
      reset?: (widgetId: string) => void;
    };
  }
}

export default function TurnstileWidget({
  onToken,
}: {
  onToken: (token: string) => void;
}) {
  const containerRef = useRef<HTMLDivElement>(null);
  const widgetIdRef = useRef<string | undefined>(undefined);
  const onTokenRef = useRef(onToken);
  onTokenRef.current = onToken;
  const siteKey = process.env.NEXT_PUBLIC_TURNSTILE_SITE_KEY?.trim();
  const [ready, setReady] = useState(false);
  const [loadError, setLoadError] = useState(false);

  useEffect(() => {
    let active = true;
    let widgetId: string | undefined;

    setReady(false);
    setLoadError(false);
    onTokenRef.current("");

    if (!siteKey) return;

    loadTurnstile()
      .then(() => {
        if (!active || !containerRef.current || !window.turnstile) return;
        widgetId = window.turnstile.render(containerRef.current, {
          sitekey: siteKey,
          theme: "light",
          retry: "auto",
          "refresh-expired": "auto",
          callback: (token) => onTokenRef.current(token),
          "expired-callback": () => onTokenRef.current(""),
          "error-callback": (errorCode) => {
            // 110200 = domain not authorized, 110100/110110 = invalid sitekey.
            if (errorCode) {
              console.warn(
                `[Turnstile] verification failed with error ${errorCode}. ` +
                  "If this is 110200, add the current hostname to the widget's Hostname Management in the Cloudflare dashboard.",
              );
            }
            onTokenRef.current("");
          },
        });
        widgetIdRef.current = widgetId;
        setReady(true);
      })
      .catch((reason: unknown) => {
        if (!active) return;
        console.error("Could not load Cloudflare Turnstile.", reason);
        setLoadError(true);
        onTokenRef.current("");
      });

    return () => {
      active = false;
      if (widgetId && window.turnstile?.remove) {
        try {
          window.turnstile.remove(widgetId);
        } catch (reason) {
          console.warn("Could not remove the Cloudflare Turnstile widget.", reason);
        }
      }
      if (widgetIdRef.current === widgetId) {
        widgetIdRef.current = undefined;
      }
      onTokenRef.current("");
    };
  }, [siteKey]);

  if (!siteKey) return null;
  return (
    <div className="turnstile-widget" aria-label="Cloudflare security verification">
      <div ref={containerRef} />
      {!ready && !loadError && <span>Loading verification…</span>}
      {loadError && <span role="alert">Security verification could not load. Please refresh and try again.</span>}
    </div>
  );
}

let turnstileLoadPromise: Promise<void> | null = null;

function loadTurnstile(): Promise<void> {
  if (window.turnstile) return Promise.resolve();
  if (turnstileLoadPromise) return turnstileLoadPromise;

  let script = document.querySelector<HTMLScriptElement>(
    'script[data-boardingu-turnstile="true"]',
  );
  const isNewScript = !script;
  if (!script) {
    script = document.createElement("script");
    script.src = "https://challenges.cloudflare.com/turnstile/v0/api.js";
    script.async = true;
    script.defer = true;
    script.dataset.boardinguTurnstile = "true";
  }

  const scriptElement = script;
  const loading = new Promise<void>((resolve, reject) => {
    const cleanup = () => {
      scriptElement.removeEventListener("load", onLoad);
      scriptElement.removeEventListener("error", onError);
    };
    const onLoad = () => {
      cleanup();
      if (window.turnstile) resolve();
      else reject(new Error("Turnstile script loaded without initializing its API."));
    };
    const onError = () => {
      cleanup();
      reject(new Error("Turnstile script failed to load."));
    };
    scriptElement.addEventListener("load", onLoad, { once: true });
    scriptElement.addEventListener("error", onError, { once: true });
    if (isNewScript) document.head.appendChild(scriptElement);
  });

  turnstileLoadPromise = loading.catch((reason: unknown) => {
    turnstileLoadPromise = null;
    if (!window.turnstile) scriptElement.remove();
    throw reason;
  });
  return turnstileLoadPromise;
}
