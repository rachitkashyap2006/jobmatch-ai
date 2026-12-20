import { IconAlertTriangle, IconBriefcase, IconGraduationCap, IconLayers } from "./Icons.jsx";

function formatLevel(level) {
  if (!level || level === "unknown") return "Not specified";
  return level.charAt(0).toUpperCase() + level.slice(1);
}

// Structured, evidence-based view of what the backend parsed from the resume.
export default function Profile({ profile }) {
  if (!profile) return null;

  const techSkills = profile.technical_skills || [];
  const demonstratedSkills = techSkills.filter((item) => item.demonstrated);
  const listedOnlySkills = techSkills.filter((item) => !item.demonstrated);
  const softSkills = profile.soft_skills || [];
  const otherListed = profile.other_listed_skills || [];
  const experience = [...(profile.work_experience || []), ...(profile.internships || [])];
  const education = profile.education || [];
  const projects = profile.projects || [];
  const certifications = profile.certifications || [];
  const warnings = profile.data_quality_warnings || [];

  return (
    <div className="section-stack">
      <div className="two-col-grid">
        {/* Experience Analysis */}
        <section className="card">
          <div className="card-header">
            <div>
              <h3 className="card-title">Experience</h3>
              <p className="card-desc">Roles and internships found in your resume</p>
            </div>
            <IconBriefcase size={16} style={{ color: "var(--text-tertiary)" }} />
          </div>
          <div className="card-body">
            <div className="three-col-grid" style={{ marginBottom: 16 }}>
              <div className="mini-metric">
                <div className="mini-metric-label">Level</div>
                <div className="mini-metric-val" style={{ fontSize: 16 }}>
                  {formatLevel(profile.candidate_level)}
                </div>
              </div>
              <div className="mini-metric">
                <div className="mini-metric-label">Total exp.</div>
                <div className="mini-metric-val tabular-nums" style={{ fontSize: 16 }}>
                  {profile.experience_years !== null && profile.experience_years !== undefined
                    ? `${profile.experience_years} yrs`
                    : "N/A"}
                </div>
              </div>
              <div className="mini-metric">
                <div className="mini-metric-label">Internships</div>
                <div className="mini-metric-val tabular-nums" style={{ fontSize: 16 }}>
                  {(profile.internships || []).length}
                </div>
              </div>
            </div>

            {experience.length > 0 ? (
              <div className="timeline">
                {experience.map((item, idx) => (
                  <div className="timeline-item" key={idx}>
                    <div className="timeline-title">
                      {[item.role, item.organization].filter(Boolean).join(" at ") ||
                        item.evidence}
                    </div>
                    <div className="timeline-sub">
                      {item.start ? `${item.start} to ${item.end || "present"}` : "Date not detected"}
                      {item.duration_months ? ` · ${item.duration_months} mo` : ""}
                    </div>
                  </div>
                ))}
              </div>
            ) : (
              <p className="field-hint">
                No work experience or internship entries were detected in the resume text.
              </p>
            )}
          </div>
        </section>

        {/* Education Analysis */}
        <section className="card">
          <div className="card-header">
            <div>
              <h3 className="card-title">Education &amp; credentials</h3>
              <p className="card-desc">
                Highest level: {profile.highest_education || "Not detected"}
              </p>
            </div>
            <IconGraduationCap size={16} style={{ color: "var(--text-tertiary)" }} />
          </div>
          <div className="card-body">
            {education.length > 0 ? (
              <div className="timeline">
                {education.map((item, idx) => (
                  <div className="timeline-item" key={idx}>
                    <div className="timeline-title">
                      {[item.degree, item.field].filter(Boolean).join(" in ") || item.evidence}
                    </div>
                    <div className="timeline-sub">
                      {[item.institution, item.end_year].filter(Boolean).join(" · ") ||
                        "Institution / year not detected"}
                    </div>
                  </div>
                ))}
              </div>
            ) : (
              <p className="field-hint">No explicit degree entries were detected.</p>
            )}

            {certifications.length > 0 && (
              <div style={{ marginTop: 18 }}>
                <div className="job-skills-label">Certifications ({certifications.length})</div>
                <ul className="step-list" style={{ marginBottom: 0 }}>
                  {certifications.map((cert, idx) => (
                    <li key={idx}>{cert.name || cert.evidence}</li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        </section>
      </div>

      {/* Parsed Skills & Projects */}
      <section className="card">
        <div className="card-header">
          <div>
            <h3 className="card-title">Verified resume profile</h3>
            <p className="card-desc">
              {techSkills.length} technical skill(s) · {demonstratedSkills.length} backed by
              experience/projects · {projects.length} project(s)
            </p>
          </div>
          <IconLayers size={16} style={{ color: "var(--text-tertiary)" }} />
        </div>
        <div className="card-body section-stack">
          <div>
            <div className="job-skills-label">
              Demonstrated in roles, internships, projects, or certifications (
              {demonstratedSkills.length})
            </div>
            {demonstratedSkills.length > 0 ? (
              <div className="chip-list">
                {demonstratedSkills.map((item) => (
                  <span className="skill-chip demonstrated" key={item.skill}>
                    {item.skill}
                  </span>
                ))}
              </div>
            ) : (
              <p className="field-hint">
                No technical skills were linked directly to experience or project bullets.
              </p>
            )}
          </div>

          {listedOnlySkills.length > 0 && (
            <div>
              <div className="job-skills-label">
                Listed only — consider adding project evidence ({listedOnlySkills.length})
              </div>
              <div className="chip-list">
                {listedOnlySkills.map((item) => (
                  <span className="skill-chip" key={item.skill}>
                    {item.skill}
                  </span>
                ))}
              </div>
            </div>
          )}

          {softSkills.length > 0 && (
            <div>
              <div className="job-skills-label">Soft skills ({softSkills.length})</div>
              <div className="chip-list">
                {softSkills.map((item) => (
                  <span className="skill-chip" key={item.skill}>
                    {item.skill}
                  </span>
                ))}
              </div>
            </div>
          )}

          {otherListed.length > 0 && (
            <div>
              <div className="job-skills-label">Other listed skills</div>
              <p className="field-hint">{otherListed.join(", ")}</p>
            </div>
          )}

          {projects.length > 0 && (
            <div>
              <div className="job-skills-label">Extracted projects ({projects.length})</div>
              <div className="timeline">
                {projects.map((item, idx) => (
                  <div className="timeline-item" key={idx}>
                    <div className="timeline-title">{item.name || item.evidence}</div>
                    {item.name && item.evidence && item.evidence !== item.name && (
                      <div className="timeline-sub">{item.evidence}</div>
                    )}
                  </div>
                ))}
              </div>
            </div>
          )}

          {warnings.length > 0 && (
            <div className="alert alert-warning">
              <IconAlertTriangle size={15} />
              <div className="alert-list">
                {warnings.map((text) => (
                  <div key={text}>{text}</div>
                ))}
              </div>
            </div>
          )}
        </div>
      </section>
    </div>
  );
}
