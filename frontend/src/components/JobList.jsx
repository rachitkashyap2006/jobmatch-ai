import { useMemo, useState } from "react";
import { scoreTone } from "../utils/storage.js";
import { IconChevronDown, IconExternalLink, IconSearch } from "./Icons.jsx";

const FACTOR_LABELS = [
  { key: "required_skill_match", label: "Skills" },
  { key: "preferred_skill_match", label: "Bonus skills" },
  { key: "semantic_similarity", label: "Keywords" },
  { key: "role_keyword_match", label: "Role fit" },
  { key: "experience_relevance", label: "Experience" },
];

// Ranked job results (supports both live API openings with Apply links and local catalog).
export default function JobList({ jobs, priorities, recommender, sourceMode = "catalog" }) {
  const [modeFilter, setModeFilter] = useState("all");
  const [query, setQuery] = useState("");

  const workModes = useMemo(() => {
    const modes = new Set(jobs.map((j) => j.work_mode).filter(Boolean));
    return ["all", ...modes];
  }, [jobs]);

  const filteredJobs = useMemo(() => {
    const q = query.trim().toLowerCase();
    return jobs.filter((job) => {
      if (modeFilter !== "all" && job.work_mode !== modeFilter) return false;
      if (!q) return true;
      return (
        job.job_title.toLowerCase().includes(q) ||
        (job.company_name || "").toLowerCase().includes(q) ||
        (job.location || "").toLowerCase().includes(q) ||
        (job.source || "").toLowerCase().includes(q)
      );
    });
  }, [jobs, modeFilter, query]);

  return (
    <div className="section-stack">
      <div className="filter-bar">
        <div>
          <h2 className="card-title" style={{ fontSize: 16 }}>
            Top {jobs.length} matched roles
          </h2>
          <p className="card-desc">
            {sourceMode === "live"
              ? `From ${recommender?.catalog_size ?? jobs.length} open roles`
              : "From built-in sample roles"}
          </p>
        </div>

        <div className="filter-controls">
          <div className="input-with-icon" style={{ width: 210 }}>
            <IconSearch size={14} />
            <input
              type="text"
              className="input"
              placeholder="Filter title or company..."
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
          </div>
          {workModes.length > 2 && (
            <select
              className="select"
              style={{ width: 140 }}
              value={modeFilter}
              onChange={(e) => setModeFilter(e.target.value)}
              aria-label="Filter by work mode"
            >
              {workModes.map((mode) => (
                <option key={mode} value={mode}>
                  {mode === "all" ? "All modes" : mode}
                </option>
              ))}
            </select>
          )}
        </div>
      </div>

      {filteredJobs.length === 0 ? (
        <div className="card">
          <div className="empty-state compact">
            <div className="empty-title">No roles match your filter</div>
            <p className="empty-desc">
              Clear the search query or switch work mode to view all ranked matches.
            </p>
          </div>
        </div>
      ) : (
        filteredJobs.map((job, idx) => {
          const breakdown = job.score_breakdown || {};
          const hasApplyUrl = Boolean(job.apply_url && /^https?:\/\//i.test(job.apply_url));

          return (
            <article className="job-card" key={job.job_id}>
              <div className="job-card-head">
                <div style={{ minWidth: 0 }}>
                  <div className="job-title-row">
                    <span className="job-rank tabular-nums">#{idx + 1}</span>
                    {hasApplyUrl ? (
                      <a
                        href={job.apply_url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="job-title job-title-link"
                      >
                        {job.job_title}
                      </a>
                    ) : (
                      <h3 className="job-title">{job.job_title}</h3>
                    )}
                    {job.source && <span className="badge badge-accent">{job.source}</span>}
                    {job.work_mode && <span className="badge badge-neutral">{job.work_mode}</span>}
                  </div>
                  <div className="job-meta">
                    {[job.company_name, job.location, job.experience_level]
                      .filter((text, i, arr) => text && arr.indexOf(text) === i)
                      .join(" · ")}
                    {job.min_years_experience > 0 && ` · ${job.min_years_experience}+ yrs min`}
                    {job.salary && ` · ${job.salary}`}
                    {job.posted_at && ` · Posted ${job.posted_at}`}
                  </div>
                </div>

                <div className="job-head-right">
                  <div className="job-score-box">
                    <div className="job-score-num tabular-nums">{job.final_match_score}</div>
                    <div className="job-score-label">Relevance / 100</div>
                  </div>
                  {hasApplyUrl ? (
                    <a
                      href={job.apply_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="btn btn-primary btn-sm"
                    >
                      <span>Apply</span>
                      <IconExternalLink size={13} />
                    </a>
                  ) : (
                    <span className="badge badge-neutral">Demo</span>
                  )}
                </div>
              </div>

              <div className="job-card-body">
                {Object.keys(breakdown).length > 0 && (
                  <div className="job-factor-grid">
                    {FACTOR_LABELS.map(({ key, label }) => {
                      const val = Number(breakdown[key] ?? 0);
                      return (
                        <div key={key}>
                          <div className="factor-label">{label}</div>
                          <div className="factor-val tabular-nums">{Math.round(val)}%</div>
                          <div className="progress-track">
                            <div
                              className={`progress-fill ${scoreTone(val)}`}
                              style={{ width: `${Math.min(100, val)}%` }}
                            />
                          </div>
                        </div>
                      );
                    })}
                  </div>
                )}

                <div className="job-skills-grid">
                  <div>
                    <div className="job-skills-label">
                      Matched skills ({job.matched_skills.length})
                    </div>
                    {job.matched_skills.length > 0 ? (
                      <div className="chip-list">
                        {job.matched_skills.map((skill) => (
                          <span className="skill-chip matched" key={skill}>
                            {skill}
                          </span>
                        ))}
                        {job.partially_matched_skills.map((p) => (
                          <span className="skill-chip partial" key={p.required_skill}>
                            {p.required_skill}
                            <span className="skill-chip-sub">partial</span>
                          </span>
                        ))}
                      </div>
                    ) : (
                      <p className="field-hint">No required skills matched directly.</p>
                    )}
                  </div>

                  <div>
                    <div className="job-skills-label">
                      Missing skills ({job.missing_skills.length})
                    </div>
                    {job.missing_skills.length > 0 ? (
                      <div className="chip-list">
                        {job.missing_skills.map((skill) => (
                          <span className="skill-chip missing" key={skill}>
                            {skill}
                          </span>
                        ))}
                      </div>
                    ) : (
                      <p className="field-hint">No required skill gaps detected.</p>
                    )}
                  </div>
                </div>
              </div>

              {job.explanations?.length > 0 && (
                <details className="accordion-details">
                  <summary>
                    <span>Why this role matched</span>
                    <IconChevronDown size={14} />
                  </summary>
                  <div className="accordion-body">
                    <ul className="step-list" style={{ marginBottom: 0 }}>
                      {job.explanations.map((text) => (
                        <li key={text}>{text}</li>
                      ))}
                    </ul>
                  </div>
                </details>
              )}
            </article>
          );
        })
      )}

      {priorities?.length > 0 && (
        <section className="card">
          <div className="card-header">
            <div>
              <h3 className="card-title">Cross-job learning priorities</h3>
              <p className="card-desc">
                Skills that unlock the highest number of your top-ranked roles
              </p>
            </div>
          </div>
          <div className="card-body section-stack" style={{ gap: 12 }}>
            {priorities.map((item) => (
              <div className="recommendation-card" key={item.skill}>
                <div className="recommendation-head">
                  <div className="recommendation-title-row">
                    <span className="recommendation-skill">{item.skill}</span>
                    <span className="badge badge-accent tabular-nums">
                      In {item.appears_in_top_jobs} of {jobs.length} roles
                    </span>
                  </div>
                  <p className="recommendation-path">{item.learning_path}</p>
                  {item.prerequisites_missing?.length > 0 && (
                    <div className="recommendation-meta">
                      <span>
                        <strong>Learn first:</strong> {item.prerequisites_missing.join(", ")}
                      </span>
                    </div>
                  )}
                </div>
              </div>
            ))}
          </div>
        </section>
      )}
    </div>
  );
}
