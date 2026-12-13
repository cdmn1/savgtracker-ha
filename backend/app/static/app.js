document.addEventListener("DOMContentLoaded", () => {
  document.querySelectorAll("[data-status-select]").forEach((select) => {
    const row = select.closest(".content-edit-row");
    const description = row?.querySelector("[data-description-for]");
    const update = () => {
      if (description) description.hidden = select.value !== "yes";
    };
    select.addEventListener("change", update);
    update();
  });

  document.querySelectorAll("[data-tracking-status]").forEach((select) => {
    const form = select.closest("form");
    const urlField = form?.querySelector("[data-tracking-url]");
    const update = () => {
      if (urlField) urlField.hidden = select.value !== "yes";
    };
    select.addEventListener("change", update);
    update();
  });
});


// Preload the native scanner bridge while the collection page is idle.
// If it is ready at tap time, launch the Companion scanner synchronously from
// the user gesture. Otherwise, preserve normal navigation to the scanner page.
document.addEventListener("DOMContentLoaded", () => {
  const launchLink = document.querySelector("[data-barcode-launch]");
  if (!launchLink) return;
  const status = document.querySelector("[data-barcode-launch-status]");
  const setStatus = (message) => { if (status) status.textContent = message; };
  // Keep the real link usable at all times. Bridge preloading is best-effort:
  // if it is not ready when the user taps, the ordinary scanner page must open
  // rather than leaving a disabled control with no response.
  let bridgeReady = false;
  setStatus("Preparing the Home Assistant scanner…");

  const enableFallback = (message) => {
    setStatus(message);
  };

  try {
    if (window.parent.location.origin !== window.location.origin) {
      enableFallback("Native scanner bridge unavailable here. Tap to open the scanner page.");
      return;
    }
    if (window.parent.__savgTrackerBarcodeBridgeReady) {
      bridgeReady = true;
      setStatus("Scanner ready. Tap Scan barcode to open the camera.");
    } else {
      const loading = window.parent.__savgTrackerBarcodeBridgeLoading ||
        (window.parent.__savgTrackerBarcodeBridgeLoading = new Promise((resolve, reject) => {
          const script = window.parent.document.createElement("script");
          script.src = new URL("static/ha_barcode_bridge.js", document.baseURI).href;
          script.onload = resolve;
          script.onerror = () => reject(new Error("Could not load the Home Assistant barcode bridge."));
          window.parent.document.head.appendChild(script);
        }));
      loading.then(() => {
        bridgeReady = !!window.parent.__savgTrackerBarcodeBridgeReady &&
          typeof window.parent.__savgTrackerStartBarcodeScan === "function";
        if (bridgeReady) {
          setStatus("Scanner ready. Tap Scan barcode to open the camera.");
        } else {
          enableFallback("Native scanner bridge did not initialise. Tap to open the scanner page.");
        }
      }).catch(() => {
        enableFallback("Could not prepare the native scanner. Tap to open the scanner page.");
      });
    }
  } catch (_error) {
    enableFallback("Native scanner bridge unavailable here. Tap to open the scanner page.");
  }

  launchLink.addEventListener("click", (event) => {
    if (!bridgeReady) {
      // Preserve the real anchor navigation while the bridge is still loading.
      setStatus("Native scanner is still preparing. Opening the scanner page instead.");
      return;
    }
    try {
      if (window.parent.location.origin !== window.location.origin ||
          typeof window.parent.__savgTrackerStartBarcodeScan !== "function") {
        setStatus("The native scanner is unavailable. Opening the scanner page instead.");
        return;
      }
      // Ask the top-level Home Assistant frame to start scanning. Its
      // message handler runs in the main WebView frame, which is required by
      // Android's origin-aware externalAppV2 bridge. Calling a parent function
      // directly from this Ingress iframe can be rejected by that bridge.
      event.preventDefault();
      setStatus("Opening the Home Assistant barcode scanner…");
      window.parent.postMessage(
        { type: "savgtracker-native-barcode-request" },
        window.location.origin
      );
    } catch (_error) {
      setStatus("The native scanner could not be started. Opening the scanner page instead.");
    }
  });

  window.addEventListener("message", (event) => {
    if (event.source !== window.parent || event.origin !== window.location.origin ||
        event.data?.type !== "savgtracker-native-barcode-result") return;
    if (event.data.command === "bar_code/scan_result") {
      const barcode = String(event.data.payload?.rawValue || "").replace(/[^0-9]/g, "");
      if (barcode.length >= 6 && barcode.length <= 14) {
        const target = new URL("collection/barcode-scan", document.baseURI);
        target.searchParams.set("barcode", barcode);
        window.location.assign(target.href);
      } else setStatus("Unsupported barcode. Please try again.");
    } else if (event.data.command === "bar_code/aborted") {
      setStatus("Barcode scan cancelled. Tap Scan barcode to try again.");
    } else if (event.data.message) {
      // If the Companion bridge is absent, continue to the browser/manual
      // scanner page rather than trapping the user on the collection page.
      setStatus(event.data.message + " Opening the scanner page instead.");
      window.location.assign(launchLink.href);
    }
  });
});

// Phone camera barcode search using the browser's native Barcode Detection API.
document.addEventListener("DOMContentLoaded", () => {
  const root = document.querySelector("[data-barcode-scanner]");
  if (!root) return;
  const video = root.querySelector("[data-barcode-video]");
  const startButton = root.querySelector("[data-barcode-start]");
  const stopButton = root.querySelector("[data-barcode-stop]");
  const torchButton = root.querySelector("[data-barcode-torch]");
  const switchButton = root.querySelector("[data-barcode-switch]");
  const status = root.querySelector("[data-barcode-status]");
  const results = root.querySelector("#barcode-results");
  let stream = null;
  let detector = null;
  let active = false;
  let detecting = false;
  let torchOn = false;
  let facingMode = "environment";

  const setStatus = (message) => { status.textContent = message; };
  const stopCamera = () => {
    active = false;
    torchOn = false;
    if (stream) stream.getTracks().forEach((track) => track.stop());
    stream = null;
    video.srcObject = null;
    root.querySelector(".barcode-camera").hidden = true;
    startButton.hidden = false;
    stopButton.hidden = true;
    torchButton.hidden = true;
    switchButton.hidden = true;
  };

  const showResults = (payload) => {
    results.replaceChildren();
    const heading = document.createElement("h2");
    heading.textContent = "Barcode results";
    results.append(heading);
    const summary = document.createElement("p");
    summary.className = "muted";
    summary.textContent = "Barcode: " + payload.barcode;
    results.append(summary);
    if (payload.matches.length) {
      const intro = document.createElement("p");
      intro.textContent = payload.matches.length + " matching physical item(s). Choose the exact copy or variant:";
      results.append(intro);
      const list = document.createElement("div");
      list.className = "barcode-match-list";
      payload.matches.forEach((entry) => {
        const link = document.createElement("a");
        link.className = "barcode-match";
        link.href = new URL("collection/" + encodeURIComponent(entry.id), document.baseURI).href;
        const title = document.createElement("strong");
        title.textContent = "#" + entry.entry_number + " · " + entry.display_name;
        link.append(title);
        if (entry.friendly_name) {
          const alias = document.createElement("small");
          alias.textContent = entry.friendly_name;
          link.append(alias);
        }
        const meta = document.createElement("small");
        meta.textContent = [entry.system, entry.region].filter(Boolean).join(" · ") || "System not specified";
        link.append(meta);
        list.append(link);
      });
      results.append(list);
    } else {
      const empty = document.createElement("p");
      empty.className = "barcode-no-match";
      empty.textContent = "No item in your collection has this barcode.";
      results.append(empty);
      const add = document.createElement("a");
      add.className = "button";
      const addUrl = new URL("collection/new", document.baseURI);
      addUrl.searchParams.set("barcode", payload.barcode);
      add.href = addUrl.href;
      add.textContent = "Add a new item with this barcode";
      results.append(add);
    }
  };

  const searchBarcode = async (rawValue) => {
    const barcode = String(rawValue || "").replace(/[^0-9]/g, "");
    if (barcode.length < 6 || barcode.length > 14) {
      setStatus("The scanned value does not look like a supported barcode. Try again or enter it manually.");
      return;
    }
    stopCamera();
    setStatus("Searching your collection…");
    try {
      const url = new URL("collection/barcode-search", document.baseURI);
      url.searchParams.set("barcode", barcode);
      const response = await fetch(url, { headers: { "Accept": "application/json" } });
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.detail || "Barcode search failed");
      showResults(payload);
      setStatus(payload.matches.length ? "Barcode found in your collection." : "No match found. You can add a new item with this barcode.");
    } catch (error) {
      setStatus(error.message || "Unable to search the collection.");
    }
  };

  const scanFrame = async () => {
    if (!active) return;
    if (!detecting && video.readyState >= HTMLMediaElement.HAVE_CURRENT_DATA) {
      detecting = true;
      try {
        const detections = await detector.detect(video);
        if (detections.length && active) {
          await searchBarcode(detections[0].rawValue);
          return;
        }
      } catch (_error) {
        // A transient frame decode failure is expected while the camera is moving.
      } finally {
        detecting = false;
      }
    }
    if (active) requestAnimationFrame(scanFrame);
  };

  const startCamera = async () => {
    if (!window.isSecureContext || !navigator.mediaDevices?.getUserMedia) {
      setStatus("Camera access requires a secure Home Assistant connection and a supported browser. You can still enter the barcode manually.");
      return;
    }
    if (!("BarcodeDetector" in window)) {
      setStatus("This browser does not support camera barcode detection. You can still enter the barcode manually, or try a supported Chromium browser.");
      return;
    }
    try {
      const supported = await window.BarcodeDetector.getSupportedFormats();
      const wanted = ["ean_13", "ean_8", "upc_a", "upc_e"];
      const formats = wanted.filter((format) => supported.includes(format));
      if (!formats.length) {
        setStatus("This browser cannot detect EAN/UPC formats. You can still enter the barcode manually.");
        return;
      }
      stopCamera();
      detector = new window.BarcodeDetector({ formats });
      stream = await navigator.mediaDevices.getUserMedia({
        audio: false,
        video: { facingMode: { ideal: facingMode }, width: { ideal: 1280 }, height: { ideal: 720 } }
      });
      video.srcObject = stream;
      root.querySelector(".barcode-camera").hidden = false;
      await video.play();
      active = true;
      startButton.hidden = true;
      stopButton.hidden = false;
      switchButton.hidden = false;
      const track = stream.getVideoTracks()[0];
      const capabilities = track.getCapabilities ? track.getCapabilities() : {};
      torchButton.hidden = !capabilities.torch;
      setStatus("Camera ready. Centre the barcode inside the frame.");
      requestAnimationFrame(scanFrame);
    } catch (error) {
      stopCamera();
      const message = error.name === "NotAllowedError"
        ? "Camera permission was denied. Allow camera access in your browser settings, or enter the barcode manually."
        : error.name === "NotFoundError"
          ? "No camera was found on this device."
          : "Could not start the camera: " + (error.message || "unknown error");
      setStatus(message);
    }
  };

  // Load a tiny bridge script into the top-level Home Assistant page. The
  // Companion app requires native scanner requests to originate in the main
  // WebView frame, while SAVG Tracker itself runs inside an Ingress iframe.
  const nativeButton = root.querySelector("[data-barcode-native]");
  let nativeScanPending = false;
  let nativeScanTimeout = null;

  const startNativeScan = async () => {
    try {
      if (window.parent.location.origin !== window.location.origin) {
        throw new Error("The Home Assistant page is not same-origin.");
      }
      if (!window.parent.__savgTrackerBarcodeBridgeReady) {
        if (!window.parent.__savgTrackerBarcodeBridgeLoading) {
          window.parent.__savgTrackerBarcodeBridgeLoading = new Promise((resolve, reject) => {
            const script = window.parent.document.createElement("script");
            script.src = new URL("static/ha_barcode_bridge.js", document.baseURI).href;
            script.onload = resolve;
            script.onerror = () => reject(new Error("Could not load the Home Assistant barcode bridge."));
            window.parent.document.head.appendChild(script);
          });
        }
        await window.parent.__savgTrackerBarcodeBridgeLoading;
      }
      nativeScanPending = true;
      nativeButton.disabled = true;
      setStatus("Opening the Home Assistant barcode scanner…");
      window.parent.postMessage({ type: "savgtracker-native-barcode-request" }, window.location.origin);
      nativeScanTimeout = window.setTimeout(() => {
        if (!nativeScanPending) return;
        nativeScanPending = false;
        nativeButton.disabled = false;
        setStatus("The Home Assistant scanner did not return a result. You can enter the barcode manually.");
      }, 20000);
    } catch (error) {
      nativeButton.disabled = false;
      setStatus(error.message || "The Home Assistant native scanner is unavailable here. Enter the barcode manually.");
    }
  };

  window.addEventListener("message", (event) => {
    if (event.source !== window.parent || event.origin !== window.location.origin ||
        event.data?.type !== "savgtracker-native-barcode-result" || !nativeScanPending) return;
    nativeScanPending = false;
    nativeButton.disabled = false;
    if (nativeScanTimeout) window.clearTimeout(nativeScanTimeout);
    if (event.data.command === "bar_code/scan_result") {
      searchBarcode(event.data.payload?.rawValue);
    } else if (event.data.command === "bar_code/aborted") {
      setStatus("Barcode scan cancelled. You can scan again or enter the barcode manually.");
    } else {
      setStatus(event.data.message || "The Home Assistant native scanner is unavailable. Enter the barcode manually.");
    }
  });

  nativeButton?.addEventListener("click", startNativeScan);

  // The barcode page is opened by the collection's "Scan barcode" action.
  // Try the Home Assistant native scanner immediately, without requiring a
  // second tap. If this is not the Companion app, the bridge reports that the
  // native scanner is unavailable and the browser/manual alternatives remain.
  if (nativeButton && !new URLSearchParams(window.location.search).has("barcode")) startNativeScan();

  startButton.addEventListener("click", startCamera);
  stopButton.addEventListener("click", () => {
    stopCamera();
    setStatus("Camera stopped. You can start another scan or enter a barcode manually.");
  });
  switchButton.addEventListener("click", async () => {
    facingMode = facingMode === "environment" ? "user" : "environment";
    await startCamera();
  });
  torchButton.addEventListener("click", async () => {
    const track = stream?.getVideoTracks()[0];
    if (!track) return;
    try {
      torchOn = !torchOn;
      await track.applyConstraints({ advanced: [{ torch: torchOn }] });
      torchButton.textContent = torchOn ? "Turn torch off" : "Turn torch on";
    } catch (_error) {
      setStatus("The torch could not be changed on this camera.");
    }
  });
  window.addEventListener("pagehide", stopCamera);
});
