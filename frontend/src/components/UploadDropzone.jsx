import { useRef, useState } from "react";
import { checkResumeFile, formatSize, MAX_FILE_MB } from "../api.js";
import {
  IconAlertCircle,
  IconCheckCircle,
  IconFileText,
  IconTrash,
  IconUpload,
} from "./Icons.jsx";

export default function UploadDropzone({
  file,
  onFileSelect,
  onFileRemove,
  uploadProgress = null, // { stage: "uploading" | "processing", percent: number } | null
  compact = false,
  successMessage = "",
  disabled = false,
}) {
  const inputRef = useRef(null);
  const [dragging, setDragging] = useState(false);
  const [localError, setLocalError] = useState("");

  function handleIncomingFile(incoming) {
    if (!incoming) return;
    const problem = checkResumeFile(incoming);
    if (problem) {
      setLocalError(problem);
      if (inputRef.current) inputRef.current.value = "";
      return;
    }
    setLocalError("");
    onFileSelect(incoming);
  }

  function handleInputChange(event) {
    const incoming = event.target.files?.[0];
    handleIncomingFile(incoming);
    event.target.value = "";
  }

  function handleDragOver(event) {
    event.preventDefault();
    if (!disabled) setDragging(true);
  }

  function handleDragLeave(event) {
    event.preventDefault();
    setDragging(false);
  }

  function handleDrop(event) {
    event.preventDefault();
    setDragging(false);
    if (disabled) return;
    const incoming = event.dataTransfer.files?.[0];
    handleIncomingFile(incoming);
  }

  function triggerBrowse() {
    if (!disabled && inputRef.current) {
      inputRef.current.click();
    }
  }

  return (
    <div>
      {!file ? (
        <div
          className={`dropzone ${compact ? "compact" : ""} ${dragging ? "dragging" : ""} ${
            localError ? "has-error" : ""
          }`}
          onDragOver={handleDragOver}
          onDragLeave={handleDragLeave}
          onDrop={handleDrop}
        >
          <input
            ref={inputRef}
            type="file"
            accept=".pdf,application/pdf,.docx,.doc"
            onChange={handleInputChange}
            className="dropzone-input"
            aria-label="Upload resume PDF"
            disabled={disabled}
          />
          <div className="dropzone-icon">
            <IconUpload size={19} />
          </div>
          <div className="dropzone-title">
            Drop your resume here, or <span>browse</span>
          </div>
          <div className="dropzone-sub">PDF up to {MAX_FILE_MB} MB</div>
        </div>
      ) : (
        <div
          className={`file-card ${uploadProgress ? "" : "uploaded"}`}
          onDragOver={handleDragOver}
          onDragLeave={handleDragLeave}
          onDrop={handleDrop}
        >
          <input
            ref={inputRef}
            type="file"
            accept=".pdf,application/pdf,.docx,.doc"
            onChange={handleInputChange}
            style={{ display: "none" }}
            aria-label="Replace resume PDF"
            disabled={disabled}
          />
          <div className="file-info">
            <div className={`file-icon-box ${uploadProgress ? "" : "success"}`}>
              {uploadProgress ? <IconFileText size={18} /> : <IconCheckCircle size={18} />}
            </div>
            <div className="file-meta">
              <div className="file-name" title={file.name}>
                {file.name}
              </div>
              <div className="file-sub">
                <span className="tabular-nums">{formatSize(file.size)}</span>
                <span>·</span>
                <span>PDF</span>
                {successMessage && !uploadProgress && (
                  <>
                    <span>·</span>
                    <span style={{ color: "var(--success)", fontWeight: 500 }}>
                      {successMessage}
                    </span>
                  </>
                )}
              </div>
            </div>
          </div>
          <div className="file-actions">
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              onClick={triggerBrowse}
              disabled={disabled}
            >
              Replace
            </button>
            {onFileRemove && (
              <button
                type="button"
                className="btn btn-danger-ghost btn-sm"
                onClick={() => {
                  setLocalError("");
                  onFileRemove();
                }}
                disabled={disabled}
                aria-label="Remove resume file"
              >
                <IconTrash size={14} />
              </button>
            )}
          </div>
        </div>
      )}

      {uploadProgress && (
        <div className="progress-wrap" role="status" aria-live="polite">
          <div className="progress-meta">
            <span>
              {uploadProgress.stage === "uploading"
                ? "Uploading resume to analyzer..."
                : "Extracting skills and scoring..."}
            </span>
            <span className="tabular-nums">
              {uploadProgress.stage === "uploading" ? `${uploadProgress.percent}%` : "Processing"}
            </span>
          </div>
          <div className="progress-track">
            <div
              className={`progress-fill ${
                uploadProgress.stage === "processing" ? "indeterminate" : ""
              }`}
              style={
                uploadProgress.stage === "uploading"
                  ? { width: `${uploadProgress.percent}%` }
                  : undefined
              }
            />
          </div>
        </div>
      )}

      {localError && (
        <div className="alert alert-error" style={{ marginTop: 10 }} role="alert">
          <IconAlertCircle size={15} />
          <span>{localError}</span>
        </div>
      )}
    </div>
  );
}

