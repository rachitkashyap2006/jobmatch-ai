import { useState } from "react";
import { findVideos } from "../api.js";
import {
  IconAlertCircle,
  IconAlertTriangle,
  IconExternalLink,
  IconPlay,
} from "./Icons.jsx";

function formatViews(count) {
  if (!Number.isFinite(count)) return "—";
  if (count >= 1_000_000) return `${(count / 1_000_000).toFixed(1)}M views`;
  if (count >= 1_000) return `${Math.round(count / 1_000)}K views`;
  return `${count} views`;
}

const LANGUAGE_NAMES = { english: "English", hindi: "Hindi" };

// YouTube course search for up to 5 missing/priority skills, in English or Hindi.
export default function VideoSection({ skills, level, language, onLanguageChange }) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const searchSkills = skills.slice(0, 5);

  async function load(chosenLanguage) {
    setLoading(true);
    setError("");
    try {
      setData(await findVideos(searchSkills, chosenLanguage, level));
    } catch (problem) {
      setError(problem.message);
    } finally {
      setLoading(false);
    }
  }

  function changeLanguage(newLanguage) {
    onLanguageChange(newLanguage);
    if (data) load(newLanguage);
  }

  return (
    <section className="card">
      <div className="card-header" style={{ flexWrap: "wrap" }}>
        <div>
          <h3 className="card-title">Learning resources</h3>
          <p className="card-desc">Recommended YouTube courses for your missing skills</p>
        </div>

        <div style={{ display: "flex", alignItems: "center", gap: 10, flexWrap: "wrap" }}>
          <div className="segmented" role="group" aria-label="Video language">
            {Object.entries(LANGUAGE_NAMES).map(([value, label]) => (
              <button
                key={value}
                type="button"
                className={language === value ? "active" : ""}
                onClick={() => changeLanguage(value)}
                disabled={loading}
              >
                {label}
              </button>
            ))}
          </div>
          <button
            type="button"
            className="btn btn-primary btn-sm"
            onClick={() => load(language)}
            disabled={loading}
          >
            <IconPlay size={13} />
            <span>{loading ? "Searching..." : data ? "Refresh videos" : "Find videos"}</span>
          </button>
        </div>
      </div>

      <div className="card-body">
        {error && (
          <div className="alert alert-error" role="alert">
            <IconAlertCircle size={15} />
            <span>{error}</span>
          </div>
        )}

        {loading && (
          <div className="three-col-grid">
            <div className="skeleton-block" style={{ height: 180 }} />
            <div className="skeleton-block" style={{ height: 180 }} />
            <div className="skeleton-block" style={{ height: 180 }} />
          </div>
        )}

        {!loading && !data && !error && (
          <p className="field-hint">
            Pick English or Hindi and click <strong>Find videos</strong> to load courses.
          </p>
        )}

        {!loading && data && (
          <div className="section-stack" style={{ gap: 22 }}>
            {searchSkills.map((skill) => {
              const videos = data.resources[skill] || [];
              return (
                <div key={skill}>
                  <div className="field-label" style={{ marginBottom: 8 }}>
                    <span style={{ fontSize: 14, fontWeight: 600 }}>{skill}</span>
                    <span className="badge badge-neutral tabular-nums">
                      {videos.length} video(s)
                    </span>
                  </div>

                  {data.errors[skill] && (
                    <div className="alert alert-error" style={{ marginBottom: 8 }}>
                      <IconAlertCircle size={15} />
                      <span>{data.errors[skill]}</span>
                    </div>
                  )}

                  {data.notes[skill] && (
                    <div className="alert alert-warning" style={{ marginBottom: 8 }}>
                      <IconAlertTriangle size={15} />
                      <span>{data.notes[skill]}</span>
                    </div>
                  )}

                  {videos.length > 0 ? (
                    <div className="video-grid">
                      {videos.map((video) => (
                        <a
                          key={video.video_id}
                          href={video.url}
                          target="_blank"
                          rel="noreferrer"
                          className="video-card"
                        >
                          {video.thumbnail && (
                            <img src={video.thumbnail} alt="" className="video-thumb" />
                          )}
                          <div className="video-card-body">
                            <div className="video-title">{video.title}</div>
                            <div className="video-meta">
                              {video.channel} · {video.duration} · {formatViews(video.views)}
                            </div>
                            <div
                              style={{
                                display: "flex",
                                alignItems: "center",
                                justifyContent: "space-between",
                                marginTop: 4,
                              }}
                            >
                              <span className="badge badge-neutral">
                                {LANGUAGE_NAMES[video.language] || video.language}
                              </span>
                              <IconExternalLink
                                size={13}
                                style={{ color: "var(--text-tertiary)" }}
                              />
                            </div>
                          </div>
                        </a>
                      ))}
                    </div>
                  ) : (
                    !data.errors[skill] && (
                      <p className="field-hint">No matching videos returned for this skill.</p>
                    )
                  )}
                </div>
              );
            })}
          </div>
        )}
      </div>
    </section>
  );
}
