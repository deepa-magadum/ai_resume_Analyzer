/**
 * AI Resume Analyzer - Frontend Interactions
 * Handles: Circular SVG gauges, Drag-and-Drop upload, Password meter,
 *          Loading overlay, Alerts auto-dismiss, and Confirmation dialogs.
 */

document.addEventListener("DOMContentLoaded", () => {
  initCircularGauges();
  initUploadDropzone();
  initPasswordToggles();
  initPasswordStrength();
  initAnalysisLoadingOverlay();
  initJdModeToggle();
  autoDismissAlerts();
});

/* ---------- 1. Animated Circular SVG Score Gauges ---------- */
function initCircularGauges() {
  const gauges = document.querySelectorAll(".circular-gauge[data-score]");
  gauges.forEach((gauge) => {
    const score = Math.max(0, Math.min(100, parseInt(gauge.dataset.score || "0", 10)));
    const progressCircle = gauge.querySelector("circle.gauge-progress");
    const valueEl = gauge.querySelector(".gauge-value");
    if (!progressCircle) return;

    const radius = parseFloat(progressCircle.getAttribute("r")) || 58;
    const circumference = 2 * Math.PI * radius;
    progressCircle.style.strokeDasharray = `${circumference}`;
    progressCircle.style.strokeDashoffset = `${circumference}`;

    // Color based on score threshold
    let color = "#dc2626";
    if (score >= 75) color = "#059669";
    else if (score >= 50) color = "#d97706";
    if (gauge.dataset.color) color = gauge.dataset.color;
    progressCircle.style.stroke = color;

    // Trigger transition smoothly on next frame
    requestAnimationFrame(() => {
      setTimeout(() => {
        const offset = circumference - (score / 100) * circumference;
        progressCircle.style.strokeDashoffset = `${offset}`;
      }, 120);
    });

    // Smooth counter animation
    if (valueEl) {
      const duration = 900;
      const startTime = performance.now();
      const suffix = gauge.dataset.suffix || "";
      const step = (now) => {
        const progress = Math.min((now - startTime) / duration, 1);
        const eased = 1 - Math.pow(1 - progress, 3);
        const current = Math.round(eased * score);
        valueEl.textContent = `${current}${suffix}`;
        if (progress < 1) requestAnimationFrame(step);
      };
      requestAnimationFrame(step);
    }
  });
}

/* ---------- 2. Drag & Drop Resume Upload ---------- */
function initUploadDropzone() {
  const dropzone = document.getElementById("resumeDropzone");
  const fileInput = document.getElementById("resumeFileInput");
  const fileInfo = document.getElementById("selectedFileInfo");
  const fileNameEl = document.getElementById("selectedFileName");
  const fileSizeEl = document.getElementById("selectedFileSize");

  if (!dropzone || !fileInput) return;

  dropzone.addEventListener("click", () => fileInput.click());

  ["dragenter", "dragover"].forEach((evtName) => {
    dropzone.addEventListener(evtName, (e) => {
      e.preventDefault();
      e.stopPropagation();
      dropzone.classList.add("dragover");
    });
  });

  ["dragleave", "drop"].forEach((evtName) => {
    dropzone.addEventListener(evtName, (e) => {
      e.preventDefault();
      e.stopPropagation();
      dropzone.classList.remove("dragover");
    });
  });

  dropzone.addEventListener("drop", (e) => {
    const files = e.dataTransfer.files;
    if (files && files.length > 0) {
      fileInput.files = files;
      showFileDetails(files[0]);
    }
  });

  fileInput.addEventListener("change", () => {
    if (fileInput.files && fileInput.files.length > 0) {
      showFileDetails(fileInput.files[0]);
    }
  });

  function showFileDetails(file) {
    const ext = file.name.split(".").pop().toLowerCase();
    const maxBytes = 5 * 1024 * 1024;
    if (!["pdf", "docx"].includes(ext)) {
      alert("Invalid file type! Please select a PDF or DOCX resume.");
      fileInput.value = "";
      if (fileInfo) fileInfo.classList.add("d-none");
      return;
    }
    if (file.size > maxBytes) {
      alert("File is too large! Maximum allowed size is 5 MB.");
      fileInput.value = "";
      if (fileInfo) fileInfo.classList.add("d-none");
      return;
    }
    if (fileNameEl) fileNameEl.textContent = file.name;
    if (fileSizeEl) {
      const kb = (file.size / 1024).toFixed(1);
      fileSizeEl.textContent = `${kb} KB • ${ext.toUpperCase()}`;
    }
    if (fileInfo) fileInfo.classList.remove("d-none");
  }
}

/* ---------- 3. Password Visibility Toggle ---------- */
function initPasswordToggles() {
  document.querySelectorAll(".toggle-password").forEach((btn) => {
    btn.addEventListener("click", () => {
      const targetId = btn.dataset.target;
      const input = document.getElementById(targetId);
      if (!input) return;
      const icon = btn.querySelector("i");
      if (input.type === "password") {
        input.type = "text";
        if (icon) {
          icon.classList.remove("bi-eye");
          icon.classList.add("bi-eye-slash");
        }
      } else {
        input.type = "password";
        if (icon) {
          icon.classList.remove("bi-eye-slash");
          icon.classList.add("bi-eye");
        }
      }
    });
  });
}

/* ---------- 4. Registration Password Strength Indicator ---------- */
function initPasswordStrength() {
  const pwInput = document.getElementById("registerPassword");
  const bar = document.getElementById("passwordStrengthBar");
  const label = document.getElementById("passwordStrengthLabel");
  if (!pwInput || !bar || !label) return;

  pwInput.addEventListener("input", () => {
    const val = pwInput.value;
    let score = 0;
    if (val.length >= 6) score += 25;
    if (val.length >= 10) score += 20;
    if (/[A-Z]/.test(val) && /[a-z]/.test(val)) score += 20;
    if (/\d/.test(val)) score += 15;
    if (/[^A-Za-z0-9]/.test(val)) score += 20;

    bar.style.width = `${score}%`;
    bar.className = "progress-bar";
    if (score >= 75) {
      bar.classList.add("bg-success");
      label.textContent = "Strong password";
      label.className = "small text-success";
    } else if (score >= 45) {
      bar.classList.add("bg-warning");
      label.textContent = "Moderate password — add numbers or symbols";
      label.className = "small text-warning";
    } else if (val.length > 0) {
      bar.classList.add("bg-danger");
      label.textContent = "Weak password — use at least 6+ characters";
      label.className = "small text-danger";
    } else {
      label.textContent = "Use 6+ characters with letters, numbers & symbols";
      label.className = "small text-muted";
    }
  });
}

/* ---------- 5. Show AI Analysis Loading Overlay on Form Submit ---------- */
function initAnalysisLoadingOverlay() {
  const overlay = document.getElementById("analysisOverlay");
  document.querySelectorAll("form[data-loading='true']").forEach((form) => {
    form.addEventListener("submit", (e) => {
      if (!form.checkValidity()) return;
      if (overlay) overlay.classList.add("active");
    });
  });
}

/* ---------- 6. Toggle Preset vs Custom Job Description ---------- */
function initJdModeToggle() {
  const presetTab = document.getElementById("jdPresetSelect");
  const customTextarea = document.getElementById("customJdText");
  if (!presetTab || !customTextarea) return;

  presetTab.addEventListener("change", () => {
    if (presetTab.value && customTextarea.value.trim().length > 0) {
      customTextarea.value = "";
    }
  });
}

/* ---------- 7. Auto-dismiss Flash Alerts ---------- */
function autoDismissAlerts() {
  document.querySelectorAll(".alert.auto-dismiss").forEach((alertEl) => {
    setTimeout(() => {
      if (window.bootstrap && bootstrap.Alert) {
        const bsAlert = bootstrap.Alert.getOrCreateInstance(alertEl);
        bsAlert.close();
      }
    }, 6000);
  });
}
