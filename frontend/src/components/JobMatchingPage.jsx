import { useState } from "react";
import { findJobs, findLiveJobs } from "../api.js";
import {
  IconAlertCircle,
  IconAlertTriangle,
  IconBriefcase,
  IconSearch,
} from "./Icons.jsx";
import JobList from "./JobList.jsx";
import Profile from "./Profile.jsx";
import UploadDropzone from "./UploadDropzone.jsx";
import VideoSection from "./VideoSection.jsx";

export default function JobMatchingPage({
  resume,
  onSelectResume,
  onRemoveResume,
  result,
  resultSourceLabel,
  onResult,
  language,
  onLanguageChange,
}) {
  const [mode, setMode] = useState("live"); // "live" | "catalog"
  const [query, setQuery] = useState("");
  const [location, setLocation] = useState("");
  const [loading, setLoading] = useState(false);
  const [progress, setProgress] = useState(null);
  const [error, setError] = useState("");

  async function handleSearch() {
    if (!resume || loading) return;
    setLoading(true);
    setError("");
    setProgress({ stage: "uploading", percent: 0 });
    try {
      const data =
        mode === "live"
          ? await findLiveJobs(resume, { query, location }, setProgress)
          : await findJobs(resume, setProgress);
      onResult(data, { fileName: resume.name, fileSize: resume.size });
    } catch (problem) {
      setError(problem.message);
    } finally {
      setLoading(false);
      setProgress(null);
    }
  }

  const videoSkills = (result?.learning_priorities || []).map((item) => item.skill);
  const level = result?.candidate_profile?.candidate_level;

  return (
    <div className="section-stack">
      <div className="page-header">
        <div>
          <h1 className="page-title">Job Matching</h1>
          <p className="page-subtitle">
            Find open roles tailored to your resume and apply directly.
          </p>
        </div>

        <div className="segmented" role="group" aria-label="Job data source">
          <button
            type="button"
            className={mode === "live" ? "active" : ""}
            onClick={() => setMode("live")}
            disabled={loading}
          >
            Live jobs
          </button>
          <button
            type="button"
            className={mode === "catalog" ? "active" : ""}
            onClick={() => setMode("catalog")}
            disabled={loading}
          >
            Sample jobs
          </button>
        </div>
      </div>

      <section className="card">
        <div className="card-header" style={{ flexWrap: "wrap" }}>
          <div>
            <h2 className="card-title">
              {mode === "live" ? "Search open roles" : "Try sample roles"}
            </h2>
            <p className="card-desc">
              {mode === "live"
                ? "Real listings ranked against your resume with direct apply links."
                : "Built-in demo roles for quick testing."}
            </p>
          </div>
          <button
            type="button"
            className="btn btn-primary"
            onClick={handleSearch}
            disabled={!resume || loading}
          >
            <IconBriefcase size={15} />
            <span>
              {loading
                ? mode === "live"
                  ? "Searching..."
                  : "Matching..."
                : mode === "live"
                ? "Find jobs"
                : "Match sample jobs"}
            </span>
          </button>
        </div>

        <div className="card-body section-stack" style={{ gap: 16 }}>
          <UploadDropzone
            file={resume}
            onFileSelect={(file) => {
              setError("");
              onSelectResume(file);
            }}
            onFileRemove={() => {
              setError("");
              onRemoveResume();
            }}
            uploadProgress={progress}
            successMessage="Ready"
            disabled={loading}
            compact
          />

          {mode === "live" && (
            <div className="two-col-grid" style={{ gap: 12 }}>
              <div>
                <label htmlFor="live-query" className="field-label">
                  <span>Role or skill</span>
                  <span className="field-hint">Optional</span>
                </label>
                <div className="input-with-icon">
                  <IconSearch size={14} />
                  <input
                    id="live-query"
                    type="text"
                    className="input"
                    value={query}
                    onChange={(e) => setQuery(e.target.value)}
                    placeholder="e.g. Data Analyst, Python, React"
                    disabled={loading}
                    maxLength={100}
                  />
                </div>
              </div>

              <div>
                <label htmlFor="live-location" className="field-label">
                  <span>Location</span>
                  <span className="field-hint">Optional</span>
                </label>
                <input
                  id="live-location"
                  type="text"
                  className="input"
                  value={location}
                  onChange={(e) => setLocation(e.target.value)}
                  placeholder="e.g. Remote, Europe, USA"
                  disabled={loading}
                  maxLength={100}
                />
              </div>
            </div>
          )}

          {error && (
            <div className="alert alert-error" role="alert">
              <IconAlertCircle size={15} />
              <span>{error}</span>
            </div>
          )}
        </div>
      </section>

      {loading && (
        <section className="card card-padded">
          <div className="skeleton-stack">
            <div className="skeleton-line" style={{ width: "32%" }} />
            <div className="skeleton-block" />
            <div className="skeleton-block" />
          </div>
        </section>
      )}

      {!loading && result && (
        <div className="section-stack">
          {resultSourceLabel && (
            <div className="alert alert-info">
              <span>{resultSourceLabel}</span>
            </div>
          )}

          {result.source_mode === "live" && result.data_quality_warnings?.some((w) => w.includes("location")) && (
            <div className="alert alert-warning">
              <IconAlertTriangle size={15} />
              <div className="alert-list">
                {result.data_quality_warnings
                  .filter((w) => w.includes("location"))
                  .map((text) => (
                    <div key={text}>{text}</div>
                  ))}
              </div>
            </div>
          )}

          <JobList
            jobs={result.recommended_jobs || []}
            priorities={result.learning_priorities || []}
            recommender={result.recommender}
            sourceMode={result.source_mode || "catalog"}
          />
          <Profile profile={result.candidate_profile} />
          {videoSkills.length > 0 && (
            <VideoSection
              key={`jobs-${result.source_mode || "catalog"}-${videoSkills.join("|")}`}
              skills={videoSkills}
              level={level}
              language={language}
              onLanguageChange={onLanguageChange}
            />
          )}
        </div>
      )}

      {!loading && !result && (
        <section className="card">
          <div className="empty-state">
            <div className="empty-icon">
              <IconBriefcase size={20} />
            </div>
            <div className="empty-title">No matched jobs yet</div>
            <p className="empty-desc">
              {mode === "live"
                ? "Upload your resume and click Find jobs to discover open roles with direct apply links."
                : "Upload your resume and click Match sample jobs to preview recommendations."}
            </p>
          </div>
        </section>
      )}
    </div>
  );
}
