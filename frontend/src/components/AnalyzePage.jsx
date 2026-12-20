import { useState } from "react";
import { analyzeResume } from "../api.js";
import { IconAlertCircle, IconFileSearch } from "./Icons.jsx";
import MatchResult from "./MatchResult.jsx";
import UploadDropzone from "./UploadDropzone.jsx";
import VideoSection from "./VideoSection.jsx";

export default function AnalyzePage({
  resume,
  onSelectResume,
  onRemoveResume,
  jobDescription,
  onJobDescriptionChange,
  result,
  resultSourceLabel,
  onResult,
  language,
  onLanguageChange,
}) {
  const [loading, setLoading] = useState(false);
  const [progress, setProgress] = useState(null);
  const [error, setError] = useState("");

  const trimmedLength = jobDescription.trim().length;
  const canRun = Boolean(resume) && trimmedLength >= 20 && trimmedLength <= 20000 && !loading;

  async function handleAnalyze() {
    if (!canRun) return;
    setLoading(true);
    setError("");
    setProgress({ stage: "uploading", percent: 0 });
    try {
      const data = await analyzeResume(resume, jobDescription, setProgress);
      onResult(data, {
        fileName: resume.name,
        fileSize: resume.size,
        jobDescription,
      });
    } catch (problem) {
      setError(problem.message);
    } finally {
      setLoading(false);
      setProgress(null);
    }
  }

  const videoSkills = (result?.recommendations || []).map((item) => item.skill);
  const level = result?.candidate_profile?.candidate_level;

  return (
    <div className="section-stack">
      <div className="page-header">
        <div>
          <h1 className="page-title">Analyze Resume</h1>
          <p className="page-subtitle">
            Compare your resume with a job description to see your match score, missing skills,
            and next steps.
          </p>
        </div>
      </div>

      <div className="workspace-grid">
        <section className="card">
          <div className="card-header">
            <div>
              <h2 className="card-title">Resume</h2>
              <p className="card-desc">Upload your PDF resume</p>
            </div>
          </div>
          <div className="card-body">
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
          </div>
        </section>

        <section className="card">
          <div className="card-header">
            <div>
              <h2 className="card-title">Job description</h2>
              <p className="card-desc">Paste the role details below</p>
            </div>
          </div>
          <div className="card-body">
            <label htmlFor="jd-textarea" className="field-label">
              <span>Description</span>
              {trimmedLength > 0 && (
                <span className="field-hint tabular-nums">
                  {trimmedLength.toLocaleString()} chars
                </span>
              )}
            </label>
            <textarea
              id="jd-textarea"
              className="textarea"
              rows={7}
              value={jobDescription}
              onChange={(e) => onJobDescriptionChange(e.target.value)}
              placeholder="Paste the job title, requirements, and responsibilities..."
              disabled={loading}
            />
            <div className="form-footer">
              <span className="field-hint">
                {trimmedLength > 0 && trimmedLength < 20
                  ? `Add ${20 - trimmedLength} more character(s)`
                  : ""}
              </span>
              <button
                type="button"
                className="btn btn-primary"
                onClick={handleAnalyze}
                disabled={!canRun}
              >
                <IconFileSearch size={15} />
                <span>{loading ? "Analyzing..." : "Analyze match"}</span>
              </button>
            </div>

            {error && (
              <div className="alert alert-error" style={{ marginTop: 12 }} role="alert">
                <IconAlertCircle size={15} />
                <span>{error}</span>
              </div>
            )}
          </div>
        </section>
      </div>

      {loading && (
        <section className="card card-padded">
          <div className="skeleton-stack">
            <div className="skeleton-line" style={{ width: "28%" }} />
            <div className="skeleton-block" />
            <div className="skeleton-line" style={{ width: "65%" }} />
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
          <MatchResult result={result} />
          {videoSkills.length > 0 && (
            <VideoSection
              key={`match-${videoSkills.join("|")}`}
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
              <IconFileSearch size={20} />
            </div>
            <div className="empty-title">No analysis results yet</div>
            <p className="empty-desc">
              Upload your resume and paste a job description above, then click{" "}
              <strong>Analyze match</strong>.
            </p>
          </div>
        </section>
      )}
    </div>
  );
}

