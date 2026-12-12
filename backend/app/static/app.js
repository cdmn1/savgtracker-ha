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

  // Prefer the Home Assistant Companion app's native barcode scanner when its
  // external bus is exposed to this same-origin Ingress frame. The parent
  // frontend receives native results, so relay only barcode scan events back
  // into this page while preserving the original frontend handler.
  const nativeButton = root.querySelector("[data-barcode-native]");
  const nativeWindow = window.parent;
  let nativeScanPending = false;
  let nativeScanTimeout = null;

  const installNativeResultRelay = () => {
    try {
      if (nativeWindow.location.origin !== window.location.origin) return false;
      const original = nativeWindow.externalBus;
      if (typeof original !== "function") return false;
      if (!nativeWindow.__savgTrackerBarcodeRelay) {
        nativeWindow.externalBus = function (rawMessage) {
          let message = rawMessage;
          try {
            if (typeof rawMessage === "string") message = JSON.parse(rawMessage);
            if (message?.type === "command" &&
                (message.command === "bar_code/scan_result" || message.command === "bar_code/aborted")) {
              window.dispatchEvent(new CustomEvent("savgtracker-native-barcode", { detail: message }));
            }
          } catch (_error) {
            // Leave unrelated Home Assistant external-bus messages untouched.
          }
          return original.apply(this, arguments);
        };
        nativeWindow.__savgTrackerBarcodeRelay = true;
      }
      return true;
    } catch (_error) {
      return false;
    }
  };

  const startNativeScan = () => {
    if (!installNativeResultRelay()) {
      setStatus("The Home Assistant native scanner is not exposed to this Ingress page. Try the browser camera (HTTPS) or enter the barcode manually.");
      return;
    }
    const message = {
      type: "bar_code/scan",
      payload: {
        title: "Scan game barcode",
        description: "Point your phone at the EAN or UPC barcode on the game.",
        alternative_option_label: "Cancel"
      }
    };
    try {
      if (nativeWindow.externalAppV2?.postMessage) {
        nativeWindow.externalAppV2.postMessage(JSON.stringify({ type: "externalBus", payload: message }));
      } else if (nativeWindow.externalApp?.externalBus) {
        nativeWindow.externalApp.externalBus(JSON.stringify(message));
      } else {
        setStatus("This Home Assistant app version does not expose a compatible native scanner bridge here. Use manual barcode entry.");
        return;
      }
      nativeScanPending = true;
      nativeButton.disabled = true;
      setStatus("Waiting for the Home Assistant barcode scanner…");
      nativeScanTimeout = window.setTimeout(() => {
        if (!nativeScanPending) return;
        nativeScanPending = false;
        nativeButton.disabled = false;
        setStatus("The Home Assistant scanner did not return a result to this Ingress page. Use manual entry or try the browser camera over HTTPS.");
      }, 20000);
    } catch (_error) {
      nativeScanPending = false;
      nativeButton.disabled = false;
      setStatus("Could not start the Home Assistant native scanner. You can enter the barcode manually.");
    }
  };

  window.addEventListener("savgtracker-native-barcode", (event) => {
    const message = event.detail;
    if (!nativeScanPending) return;
    nativeScanPending = false;
    nativeButton.disabled = false;
    if (nativeScanTimeout) window.clearTimeout(nativeScanTimeout);
    if (message.command === "bar_code/scan_result") {
      searchBarcode(message.payload?.rawValue);
    } else {
      setStatus("Barcode scan cancelled. You can scan again or enter the barcode manually.");
    }
  });

  nativeButton?.addEventListener("click", startNativeScan);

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
