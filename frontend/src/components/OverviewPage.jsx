import {
  computeDashboardStats,
  formatRelativeTime,
  scoreTone,
} from "../utils/storage.js";
import {
  IconArrowRight,
  IconBarChart,
  IconBriefcase,
  IconFileSearch,
  IconFileText,
  IconHistory,
  IconLayers,
  IconTarget,
} from "./Icons.jsx";
import { MetricBar, ScoreHistoryChart } from "./ScoreVisuals.jsx";
import UploadDropzone from "./UploadDropzone.jsx";

export default function OverviewPage({
  history,
  resume,
  onSelectResume,
  onRemoveResume,
  onNavigate,
  onOpenHistoryEntry,
}) {
  const stats = computeDashboardStats(history);
  const recentHistory = history.slice(0, 5);
  const maxSkillCount = stats.topSkills[0]?.count || 1;

  return (
    <div className="section-stack">
      <div className="page-header">
        <div>
          <h1 className="page-title">Overview</h1>
          <p className="page-subtitle">
            Match your resume to jobs, see missing skills, and track your analyses.
          </p>
        </div>
        <div className="page-header-actions">
          <button
            type="button"
            className="btn btn-secondary"
            onClick={() => onNavigate("jobs")}
          >
            <IconBriefcase size={15} />
            <span>Match jobs</span>
          </button>
          <button
            type="button"
            className="btn btn-primary"
            onClick={() => onNavigate("analyze")}
          >
            <IconFileSearch size={15} />
            <span>Analyze resume</span>
          </button>
        </div>
      </div>

      {/* KPI Metrics (strictly derived from real local history) */}
      <div className="kpi-grid">
        <div className="kpi-card">
          <div className="kpi-top">
            <span className="kpi-label">Resumes analyzed</span>
            <span className="kpi-icon">
              <IconFileText size={16} />
            </span>
          </div>
          <div className="kpi-value tabular-nums">{stats.totalAnalyses}</div>
          <div className="kpi-meta">
            {stats.uniqueResumes > 0
              ? `${stats.uniqueResumes} unique file(s)`
              : "No runs recorded yet"}
          </div>
        </div>

        <div className="kpi-card">
          <div className="kpi-top">
            <span className="kpi-label">Average match score</span>
            <span className="kpi-icon">
              <IconTarget size={16} />
            </span>
          </div>
          <div className={`kpi-value tabular-nums ${stats.avgMatchScore !== null ? "accent" : ""}`}>
            {stats.avgMatchScore !== null ? `${stats.avgMatchScore}%` : "—"}
          </div>
          <div className="kpi-meta">
            {stats.totalAnalyses > 0
              ? `Across ${stats.totalAnalyses} completed run(s)`
              : "Run an analysis to calculate"}
          </div>
        </div>

        <div className="kpi-card">
          <div className="kpi-top">
            <span className="kpi-label">Average skill match</span>
            <span className="kpi-icon">
              <IconBarChart size={16} />
            </span>
          </div>
          <div className="kpi-value tabular-nums">
            {stats.avgSkillMatch !== null ? `${stats.avgSkillMatch}%` : "—"}
          </div>
          <div className="kpi-meta">
            {stats.matchRunsCount > 0
              ? `${stats.matchRunsCount} JD comparison(s)`
              : "Required skill coverage avg"}
          </div>
        </div>

        <div className="kpi-card">
          <div className="kpi-top">
            <span className="kpi-label">Skills identified</span>
            <span className="kpi-icon">
              <IconLayers size={16} />
            </span>
          </div>
          <div className="kpi-value tabular-nums">{stats.uniqueSkillsCount}</div>
          <div className="kpi-meta">
            {stats.uniqueSkillsCount > 0
              ? "Unique verified skills"
              : "Extracted from parsed PDFs"}
          </div>
        </div>
      </div>

      {/* Quick Upload + Score Trend */}
      <div className="overview-grid">
        <section className="card">
          <div className="card-header">
            <div>
              <h2 className="card-title">Quick start</h2>
              <p className="card-desc">Upload your resume PDF to get started</p>
            </div>
          </div>
          <div className="card-body">
            <UploadDropzone
              file={resume}
              onFileSelect={onSelectResume}
              onFileRemove={onRemoveResume}
              successMessage="Ready"
            />
            {resume && (
              <div className="form-footer">
                <span className="field-hint">Choose what to do next</span>
                <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
                  <button
                    type="button"
                    className="btn btn-secondary btn-sm"
                    onClick={() => onNavigate("jobs")}
                  >
                    <span>Find matching jobs</span>
                    <IconArrowRight size={13} />
                  </button>
                  <button
                    type="button"
                    className="btn btn-primary btn-sm"
                    onClick={() => onNavigate("analyze")}
                  >
                    <span>Compare with JD</span>
                    <IconArrowRight size={13} />
                  </button>
                </div>
              </div>
            )}
          </div>
        </section>

        <section className="card">
          <div className="card-header">
            <div>
              <h2 className="card-title">Score trend</h2>
              <p className="card-desc">
                {history.length > 0 ? "Your recent match scores" : "Appears after your first run"}
              </p>
            </div>
          </div>
          <div className="card-body">
            {history.length > 0 ? (
              <ScoreHistoryChart entries={history} />
            ) : (
              <div className="empty-state compact">
                <div className="empty-icon">
                  <IconBarChart size={19} />
                </div>
                <div className="empty-title">No scores yet</div>
                <p className="empty-desc">
                  Analyze a resume to see your match scores over time.
                </p>
              </div>
            )}
          </div>
        </section>
      </div>

      {/* Recent Analyses Table + Recent Activity & Top Skills */}
      <div className="overview-grid">
        <section className="card">
          <div className="card-header">
            <div>
              <h2 className="card-title">Recent analyses</h2>
              <p className="card-desc">Reopen any saved report</p>
            </div>
            {history.length > 0 && (
              <button
                type="button"
                className="btn btn-ghost btn-sm"
                onClick={() => onNavigate("history")}
              >
                <span>View all</span>
                <IconArrowRight size={13} />
              </button>
            )}
          </div>
          {recentHistory.length > 0 ? (
            <div className="table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Resume / Target</th>
                    <th>Type</th>
                    <th>Score</th>
                    <th>Skills</th>
                    <th style={{ textAlign: "right" }}>Action</th>
                  </tr>
                </thead>
                <tbody>
                  {recentHistory.map((entry) => (
                    <tr key={entry.id}>
                      <td>
                        <div className="table-primary">{entry.fileName}</div>
                        <div className="table-sub">{entry.label}</div>
                      </td>
                      <td>
                        <span className="badge badge-neutral">
                          {entry.type === "match"
                            ? "JD Match"
                            : entry.sourceMode === "live"
                            ? "Live Jobs"
                            : "Catalog"}
                        </span>
                      </td>
                      <td>
                        <span className={`badge badge-${scoreTone(entry.overallScore)} tabular-nums`}>
                          {entry.overallScore}%
                        </span>
                      </td>
                      <td className="tabular-nums" style={{ color: "var(--text-secondary)" }}>
                        {entry.skillsIdentified.length}
                      </td>
                      <td>
                        <div className="table-actions">
                          <button
                            type="button"
                            className="btn btn-secondary btn-sm"
                            onClick={() => onOpenHistoryEntry(entry)}
                          >
                            Open
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <div className="empty-state compact">
              <div className="empty-icon">
                <IconHistory size={19} />
              </div>
              <div className="empty-title">No analyses yet</div>
              <p className="empty-desc">
                Your completed analyses will show up here.
              </p>
            </div>
          )}
        </section>

        <div className="section-stack">
          <section className="card">
            <div className="card-header">
              <div>
                <h2 className="card-title">Most frequent skills</h2>
                <p className="card-desc">Across your analyzed resumes</p>
              </div>
            </div>
            <div className="card-body">
              {stats.topSkills.length > 0 ? (
                <div className="section-stack" style={{ gap: 12 }}>
                  {stats.topSkills.map((item) => (
                    <MetricBar
                      key={item.skill}
                      label={item.skill}
                      value={(item.count / maxSkillCount) * 100}
                      suffix=""
                      tone="accent"
                    />
                  ))}
                </div>
              ) : (
                <p className="field-hint">
                  Skills extracted from your uploaded PDFs will be aggregated here.
                </p>
              )}
            </div>
          </section>

          <section className="card">
            <div className="card-header">
              <h2 className="card-title">Recent activity</h2>
            </div>
            {recentHistory.length > 0 ? (
              <div className="activity-list">
                {recentHistory.slice(0, 4).map((entry) => (
                  <div className="activity-item" key={`act-${entry.id}`}>
                    <span className="activity-icon accent">
                      {entry.type === "match" ? (
                        <IconFileSearch size={14} />
                      ) : (
                        <IconBriefcase size={14} />
                      )}
                    </span>
                    <div className="activity-body">
                      <div className="activity-text">
                        {entry.type === "match" ? "Scored" : "Matched"}{" "}
                        <strong>{entry.fileName}</strong> —{" "}
                        <span className="tabular-nums">{entry.overallScore}%</span>
                      </div>
                      <div className="activity-meta">
                        {formatRelativeTime(entry.timestamp)} · {entry.matchedCount} matched,{" "}
                        {entry.missingCount} missing
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            ) : (
              <div className="card-body">
                <p className="field-hint">No recent activity recorded in this workspace.</p>
              </div>
            )}
          </section>
        </div>
      </div>
    </div>
  );
}

