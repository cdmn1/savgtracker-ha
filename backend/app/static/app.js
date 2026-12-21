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


// The Collection page uses a normal link to the scanner page. That page
// automatically opens the Home Assistant native scanner on Android as soon
// as its bridge is ready. Keeping this navigation intact preserves the
// Companion app's established scanner-launch path and never swallows a tap.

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

  const auditMode = new URLSearchParams(window.location.search).get("mode") === "audit";
  const entryPath = auditMode ? "audits/" : "collection/";
  const profileUrl = (entryId) => {
    const url = new URL(entryPath + encodeURIComponent(entryId), document.baseURI);
    if (auditMode) url.searchParams.set("source", "barcode");
    return url.href;
  };
  const showResults = (payload) => {
    // A unique barcode match identifies one physical collection record. In
    // audit mode open the focused audit profile; otherwise open full details.
    if (payload.matches.length === 1) {
      window.location.assign(profileUrl(payload.matches[0].id));
      return;
    }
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
        link.href = profileUrl(entry.id);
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

  const BARCODE_BRIDGE_VERSION = "0.1.40";
  const startNativeScan = async () => {
    try {
      if (window.parent.location.origin !== window.location.origin) {
        throw new Error("The Home Assistant page is not same-origin.");
      }
      if (window.parent.__savgTrackerBarcodeBridgeVersion !== BARCODE_BRIDGE_VERSION) {
        if (window.parent.__savgTrackerBarcodeBridgeLoadingVersion !== BARCODE_BRIDGE_VERSION) {
          window.parent.__savgTrackerBarcodeBridgeLoadingVersion = BARCODE_BRIDGE_VERSION;
          window.parent.__savgTrackerBarcodeBridgeLoading = new Promise((resolve, reject) => {
            const script = window.parent.document.createElement("script");
            const bridgeUrl = new URL("static/ha_barcode_bridge.js", document.baseURI);
            bridgeUrl.searchParams.set("v", BARCODE_BRIDGE_VERSION);
            script.src = bridgeUrl.href;
            script.onload = () => {
              if (window.parent.__savgTrackerBarcodeBridgeVersion !== BARCODE_BRIDGE_VERSION) {
                reject(new Error("The Home Assistant barcode bridge did not activate."));
              } else {
                resolve();
              }
            };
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
