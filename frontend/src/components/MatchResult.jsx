import { computeProfileEvidence, scoreTone } from "../utils/storage.js";
import { IconAlertTriangle, IconCheckCircle, IconChevronDown } from "./Icons.jsx";
import { MetricBar, ScoreRing } from "./ScoreVisuals.jsx";
import Profile from "./Profile.jsx";

const PRIORITY_META = {
  1: { label: "High priority", cls: "badge-error" },
  2: { label: "Medium priority", cls: "badge-warning" },
  3: { label: "Low priority", cls: "badge-neutral" },
};

const CONFIDENCE_META = {
  high: { label: "High confidence", cls: "badge-success" },
  moderate: { label: "Moderate confidence", cls: "badge-warning" },
  low: { label: "Low confidence", cls: "badge-error" },
};

// Full analysis results page backed strictly by /analyze response data.
export default function MatchResult({ result }) {
  const profile = result.candidate_profile || {};
  const evidence = computeProfileEvidence(profile);
  const conf = CONFIDENCE_META[result.confidence] || CONFIDENCE_META.moderate;

  const techSkills = profile.technical_skills || [];
  const demonstratedCount = techSkills.filter((s) => s.demonstrated).length;
  const listedOnly = techSkills.filter((s) => !s.demonstrated);

  const reqTotal = (result.required_skills || []).length;
  const prefTotal = (result.preferred_skills || []).length;
  const prefMatched = result.matched_preferred_skills || [];
  const prefPartial = result.partially_matched_preferred_skills || [];
  const prefMissing = result.missing_preferred_skills || [];

  const requiredCoveragePct =
    reqTotal > 0 ? Math.round(((result.matched_skills || []).length / reqTotal) * 100) : 0;
  const prefCoveragePct =
    prefTotal > 0 ? Math.round((prefMatched.length / prefTotal) * 100) : 0;
  const demonstratedPct =
    techSkills.length > 0 ? Math.round((demonstratedCount / techSkills.length) * 100) : 0;

  // Factual strengths derived solely from parsed/matched signals
  const strengths = [];
  if ((result.matched_skills || []).length > 0) {
    strengths.push(
      `Matched ${(result.matched_skills || []).length} of ${reqTotal} required skills exactly.`
    );
  }
  if (prefMatched.length > 0) {
    strengths.push(
      `Covered ${prefMatched.length} preferred skill(s): ${prefMatched.slice(0, 4).join(", ")}${
        prefMatched.length > 4 ? "…" : ""
      }.`
    );
  }
  if (demonstratedCount > 0) {
    strengths.push(
      `${demonstratedCount} of ${techSkills.length} technical skill(s) are demonstrated in jobs, internships, or projects.`
    );
  }
  if ((profile.projects || []).length > 0) {
    strengths.push(`Includes ${(profile.projects || []).length} extracted project entry(s).`);
  }
  if ((profile.work_experience || []).length + (profile.internships || []).length > 0) {
    strengths.push(
      `Contains ${(profile.work_experience || []).length} role(s) and ${(profile.internships || []).length} internship(s).`
    );
  }
  if ((profile.certifications || []).length > 0) {
    strengths.push(`Lists ${(profile.certifications || []).length} certification(s).`);
  }

  // Factual areas requiring improvement derived solely from gaps & warnings
  const improvements = [];
  if ((result.missing_skills || []).length > 0) {
    improvements.push(
      `Missing ${(result.missing_skills || []).length} required skill(s): ${result.missing_skills
        .slice(0, 5)
        .join(", ")}${result.missing_skills.length > 5 ? "…" : ""}.`
    );
  }
  if ((result.partially_matched_skills || []).length > 0) {
    improvements.push(
      `${result.partially_matched_skills.length} required skill(s) are only partially covered by related tools.`
    );
  }
  if (listedOnly.length > 0) {
    improvements.push(
      `${listedOnly.length} skill(s) appear in your skills list without supporting project or job evidence.`
    );
  }
  if (result.semantic_similarity_score < 40) {
    improvements.push(
      "Keyword and phrasing overlap with the job description is low — mirror relevant terminology truthfully."
    );
  }
  (result.data_quality_warnings || []).forEach((w) => improvements.push(w));

  return (
    <div className="section-stack">
      {/* Score Overview Card */}
      <section className="card">
        <div className="card-header">
          <div>
            <h2 className="card-title">Analysis summary</h2>
            <p className="card-desc">Overall fit based on your skills and resume content</p>
          </div>
          <span className={`badge ${conf.cls}`}>{conf.label}</span>
        </div>
        <div className="card-body">
          <div className="score-hero">
            <ScoreRing score={result.final_match_score} label="Overall match" />
            <div className="score-breakdown-grid">
              <div className="mini-metric">
                <div className="mini-metric-label">Job skill match</div>
                <div className="mini-metric-val tabular-nums">
                  {result.skill_match_score}%
                </div>
                <div className="mini-metric-sub">
                  <div className="progress-track">
                    <div
                      className={`progress-fill ${scoreTone(result.skill_match_score)}`}
                      style={{ width: `${Math.min(100, result.skill_match_score)}%` }}
                    />
                  </div>
                </div>
              </div>

              <div className="mini-metric">
                <div className="mini-metric-label">Keyword similarity</div>
                <div className="mini-metric-val tabular-nums">
                  {result.semantic_similarity_score}%
                </div>
                <div className="mini-metric-sub">
                  <div className="progress-track">
                    <div
                      className={`progress-fill ${scoreTone(result.semantic_similarity_score)}`}
                      style={{ width: `${Math.min(100, result.semantic_similarity_score)}%` }}
                    />
                  </div>
                </div>
              </div>

              <div className="mini-metric">
                <div className="mini-metric-label">Resume completeness</div>
                <div className="mini-metric-val tabular-nums">
                  {evidence.passed}/{evidence.total}
                </div>
                <div className="mini-metric-sub">
                  <div className="progress-track">
                    <div
                      className={`progress-fill ${scoreTone(evidence.score)}`}
                      style={{ width: `${evidence.score}%` }}
                    />
                  </div>
                </div>
              </div>
            </div>
          </div>

          {result.data_quality_warnings?.length > 0 && (
            <div className="alert alert-warning" style={{ marginTop: 18 }}>
              <IconAlertTriangle size={15} />
              <div className="alert-list">
                {result.data_quality_warnings.map((text) => (
                  <div key={text}>{text}</div>
                ))}
              </div>
            </div>
          )}
        </div>
      </section>

      {/* Keyword & Completeness Indicators */}
      <div className="two-col-grid">
        <section className="card">
          <div className="card-header">
            <div>
              <h3 className="card-title">Keyword &amp; skill coverage</h3>
              <p className="card-desc">Comparison across parsed requirements</p>
            </div>
          </div>
          <div className="card-body section-stack" style={{ gap: 14 }}>
            <MetricBar
              label={`Exact required skills (${result.matched_skills.length}/${reqTotal})`}
              value={requiredCoveragePct}
              tone={scoreTone(requiredCoveragePct)}
            />
            <MetricBar
              label={`Preferred skills (${prefMatched.length}/${prefTotal})`}
              value={prefTotal > 0 ? prefCoveragePct : 0}
              tone={prefTotal > 0 ? scoreTone(prefCoveragePct) : "accent"}
            />
            <MetricBar
              label="Keyword similarity"
              value={result.semantic_similarity_score}
              tone={scoreTone(result.semantic_similarity_score)}
            />
            <MetricBar
              label={`Demonstrated skills (${demonstratedCount}/${techSkills.length})`}
              value={demonstratedPct}
              tone="accent"
            />
          </div>
        </section>

        <section className="card">
          <div className="card-header">
            <div>
              <h3 className="card-title">Resume quality checklist</h3>
              <p className="card-desc">Based on extracted sections &amp; evidence</p>
            </div>
            <span className="badge badge-neutral tabular-nums">{evidence.score}%</span>
          </div>
          <div className="card-body">
            <ul className="insight-list">
              {evidence.checks.map((check) => (
                <li className="insight-item" key={check.label}>
                  <span
                    style={{
                      color: check.ok ? "var(--success)" : "var(--warning)",
                      marginTop: 2,
                      flexShrink: 0,
                      display: "inline-flex",
                    }}
                  >
                    {check.ok ? (
                      <IconCheckCircle size={15} />
                    ) : (
                      <IconAlertTriangle size={15} />
                    )}
                  </span>
                  <div>
                    <div style={{ fontWeight: 500, fontSize: 13 }}>{check.label}</div>
                    <div className="field-hint">{check.detail}</div>
                  </div>
                </li>
              ))}
            </ul>
          </div>
        </section>
      </div>

      {/* Required Skills Breakdown */}
      <div className="three-col-grid">
        <section className="card card-padded">
          <div className="field-label" style={{ marginBottom: 10 }}>
            <span>Skills matched</span>
            <span className="badge badge-success tabular-nums">
              {result.matched_skills.length}
            </span>
          </div>
          {result.matched_skills.length > 0 ? (
            <div className="chip-list">
              {result.matched_skills.map((skill) => (
                <span className="skill-chip matched" key={skill}>
                  {skill}
                </span>
              ))}
            </div>
          ) : (
            <p className="field-hint">No exact required skill matches found.</p>
          )}
        </section>

        <section className="card card-padded">
          <div className="field-label" style={{ marginBottom: 10 }}>
            <span>Partly covered</span>
            <span className="badge badge-warning tabular-nums">
              {result.partially_matched_skills.length}
            </span>
          </div>
          {result.partially_matched_skills.length > 0 ? (
            <div className="chip-list">
              {result.partially_matched_skills.map((item) => (
                <span className="skill-chip partial" key={item.required_skill}>
                  {item.required_skill}
                  <span className="skill-chip-sub">
                    via {item.candidate_skill} ({Math.round(item.transferability * 100)}%)
                  </span>
                </span>
              ))}
            </div>
          ) : (
            <p className="field-hint">No transferable/partial matches detected.</p>
          )}
        </section>

        <section className="card card-padded">
          <div className="field-label" style={{ marginBottom: 10 }}>
            <span>Missing skills</span>
            <span className="badge badge-error tabular-nums">
              {result.missing_skills.length}
            </span>
          </div>
          {result.missing_skills.length > 0 ? (
            <div className="chip-list">
              {result.missing_skills.map((skill) => (
                <span className="skill-chip missing" key={skill}>
                  {skill}
                </span>
              ))}
            </div>
          ) : (
            <p className="field-hint">All detected required skills are covered.</p>
          )}
        </section>
      </div>

      {/* Preferred Skills (when present in JD) */}
      {prefTotal > 0 && (
        <section className="card">
          <div className="card-header">
            <div>
              <h3 className="card-title">Preferred skills</h3>
              <p className="card-desc">Nice-to-have criteria parsed from the job description</p>
            </div>
            <span className="badge badge-neutral tabular-nums">
              {prefMatched.length}/{prefTotal} matched
            </span>
          </div>
          <div className="card-body chip-list">
            {prefMatched.map((s) => (
              <span className="skill-chip matched" key={`pm-${s}`}>
                {s}
              </span>
            ))}
            {prefPartial.map((p) => (
              <span className="skill-chip partial" key={`pp-${p.required_skill}`}>
                {p.required_skill}
                <span className="skill-chip-sub">via {p.candidate_skill}</span>
              </span>
            ))}
            {prefMissing.map((s) => (
              <span className="skill-chip" key={`px-${s}`}>
                {s}
              </span>
            ))}
          </div>
        </section>
      )}

      {/* Strengths & Areas Requiring Improvement */}
      <div className="two-col-grid">
        <section className="card">
          <div className="card-header">
            <h3 className="card-title">Resume strengths</h3>
          </div>
          <div className="card-body">
            {strengths.length > 0 ? (
              <ul className="insight-list">
                {strengths.map((item) => (
                  <li className="insight-item" key={item}>
                    <span className="insight-dot success" />
                    <span>{item}</span>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="field-hint">
                Upload a more detailed text-based resume to surface verified strengths.
              </p>
            )}
          </div>
        </section>

        <section className="card">
          <div className="card-header">
            <h3 className="card-title">Areas requiring improvement</h3>
          </div>
          <div className="card-body">
            {improvements.length > 0 ? (
              <ul className="insight-list">
                {improvements.map((item) => (
                  <li className="insight-item" key={item}>
                    <span className="insight-dot warning" />
                    <span>{item}</span>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="field-hint">
                No major gaps or parsing warnings were flagged for this comparison.
              </p>
            )}
          </div>
        </section>
      </div>

      {/* Actionable Recommendations */}
      {result.recommendations?.length > 0 && (
        <section className="card">
          <div className="card-header">
            <div>
              <h3 className="card-title">Actionable recommendations</h3>
              <p className="card-desc">
                Ordered learning roadmap tailored to the missing and partial skills for this role
              </p>
            </div>
            <span className="badge badge-accent tabular-nums">
              {result.recommendations.length} item(s)
            </span>
          </div>
          <div className="card-body section-stack" style={{ gap: 12 }}>
            {result.recommendations.map((item) => {
              const pMeta = PRIORITY_META[item.priority] || PRIORITY_META[3];
              return (
                <div className="recommendation-card" key={item.skill}>
                  <div className="recommendation-head">
                    <div className="recommendation-title-row">
                      <span className="recommendation-skill">{item.skill}</span>
                      <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
                        {item.status === "partially_matched" && (
                          <span className="badge badge-warning">Partial match</span>
                        )}
                        <span className={`badge ${pMeta.cls}`}>{pMeta.label}</span>
                      </div>
                    </div>
                    <p className="recommendation-path">{item.learning_path}</p>
                    <div className="recommendation-meta">
                      {item.why && <span>{item.why}</span>}
                      {item.prerequisites_missing?.length > 0 && (
                        <span>
                          <strong>Learn first:</strong> {item.prerequisites_missing.join(", ")}
                        </span>
                      )}
                    </div>
                  </div>
                  {(item.first_steps?.length > 0 || item.practice_project) && (
                    <details className="accordion-details">
                      <summary>
                        <span>First steps &amp; practice project</span>
                        <IconChevronDown size={14} />
                      </summary>
                      <div className="accordion-body">
                        {item.first_steps?.length > 0 && (
                          <ul className="step-list">
                            {item.first_steps.map((step) => (
                              <li key={step}>{step}</li>
                            ))}
                          </ul>
                        )}
                        {item.practice_project && (
                          <div className="practice-callout">
                            <strong>Practice project:</strong> {item.practice_project}
                          </div>
                        )}
                      </div>
                    </details>
                  )}
                </div>
              );
            })}
          </div>
        </section>
      )}

      {/* Experience, Education & Parsed Profile */}
      <Profile profile={profile} />
    </div>
  );
}
