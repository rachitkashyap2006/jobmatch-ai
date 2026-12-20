// All calls to the backend live here.
// The backend address can be changed with VITE_API_URL in frontend/.env
export const API_URL = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";

export const MAX_FILE_MB = 5;

// Returns an error message, or "" if the file is fine.
// (Some browsers send an empty file type for PDFs, so the name is checked too.)
export function checkResumeFile(file) {
  if (!file) return "Please choose a PDF file.";
  const lower = (file.name || "").toLowerCase();
  const isDocx =
    lower.endsWith(".docx") ||
    lower.endsWith(".doc") ||
    file.type ===
      "application/vnd.openxmlformats-officedocument.wordprocessingml.document" ||
    file.type === "application/msword";
  if (isDocx) {
    return "DOCX files aren't supported yet. Please upload your resume as a PDF.";
  }
  const isPdf = file.type === "application/pdf" || /\.pdf$/i.test(file.name);
  if (!isPdf) return "Please upload a PDF file.";
  if (file.size === 0) return "This file is empty.";
  if (file.size > MAX_FILE_MB * 1024 * 1024) {
    return `This file is larger than ${MAX_FILE_MB} MB.`;
  }
  return "";
}

export function formatSize(bytes) {
  if (!Number.isFinite(bytes) || bytes < 0) return "0 KB";
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${Math.max(1, Math.round(bytes / 1024))} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

function extractErrorMessage(status, data, fallbackMessage) {
  const detail = data && data.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) return "Some of the input is not valid.";
  if (status === 413) return `File is too large. Maximum size is ${MAX_FILE_MB} MB.`;
  return fallbackMessage;
}

async function send(path, options, fallbackMessage) {
  let response;
  try {
    response = await fetch(API_URL + path, options);
  } catch {
    throw new Error("Cannot reach the server. Is the backend running?");
  }

  let data = null;
  try {
    data = await response.json();
  } catch {
    // the server did not send JSON
  }

  if (!response.ok) {
    throw new Error(extractErrorMessage(response.status, data, fallbackMessage));
  }
  return data;
}

function sendWithProgress(path, formData, fallbackMessage, onProgress) {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", API_URL + path);

    if (typeof onProgress === "function") {
      xhr.upload.onprogress = (event) => {
        if (event.lengthComputable && event.total > 0) {
          const percent = Math.min(100, Math.round((event.loaded / event.total) * 100));
          onProgress({ stage: percent < 100 ? "uploading" : "processing", percent });
        }
      };
      xhr.upload.onload = () => {
        onProgress({ stage: "processing", percent: 100 });
      };
    }

    xhr.onerror = () => {
      reject(new Error("Cannot reach the server. Is the backend running?"));
    };

    xhr.onload = () => {
      let data = null;
      try {
        data = JSON.parse(xhr.responseText);
      } catch {
        // non-JSON response
      }
      if (xhr.status >= 200 && xhr.status < 300) {
        resolve(data);
      } else {
        reject(new Error(extractErrorMessage(xhr.status, data, fallbackMessage)));
      }
    };

    xhr.send(formData);
  });
}

function resumeForm(resume, extra = {}) {
  const form = new FormData();
  form.append("resume", resume);
  Object.entries(extra).forEach(([key, value]) => form.append(key, value));
  return form;
}

export function checkHealth() {
  return send("/health", { method: "GET" }, "Server health check failed.");
}

export function analyzeResume(resume, jobDescription, onProgress) {
  const form = resumeForm(resume, { job_description: jobDescription });
  if (typeof onProgress === "function") {
    return sendWithProgress(
      "/analyze",
      form,
      "The analysis failed. Please try again.",
      onProgress
    );
  }
  return send(
    "/analyze",
    { method: "POST", body: form },
    "The analysis failed. Please try again."
  );
}

export function findJobs(resume, onProgress) {
  const form = resumeForm(resume);
  if (typeof onProgress === "function") {
    return sendWithProgress(
      "/recommend-jobs",
      form,
      "Could not find jobs. Please try again.",
      onProgress
    );
  }
  return send(
    "/recommend-jobs",
    { method: "POST", body: form },
    "Could not find jobs. Please try again."
  );
}

export function findLiveJobs(resume, { query = "", location = "" } = {}, onProgress) {
  const form = resumeForm(resume, { query, location });
  if (typeof onProgress === "function") {
    return sendWithProgress(
      "/recommend-live-jobs",
      form,
      "Could not fetch live jobs. Please try again.",
      onProgress
    );
  }
  return send(
    "/recommend-live-jobs",
    { method: "POST", body: form },
    "Could not fetch live jobs. Please try again."
  );
}

// language is "english" or "hindi"
export function findVideos(skills, language, candidateLevel) {
  return send(
    "/learning-resources",
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        skills: skills.slice(0, 5),
        language,
        candidate_level: candidateLevel || null,
      }),
    },
    "Could not load YouTube videos."
  );
}
