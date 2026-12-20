// Local persistence for user preferences and REAL completed analysis history.
// Raw PDF bytes are never stored — only structured JSON results from the backend.

const HISTORY_KEY = "hirelens.history.v1";
const SETTINGS_KEY = "hirelens.settings.v1";
const LEGACY_LANG_KEY = "videoLanguage";
const MAX_HISTORY_ITEMS = 30;

export function loadSettings() {
  try {
    const raw = localStorage.getItem(SETTINGS_KEY);
    if (raw) {
      const parsed = JSON.parse(raw);
      return {
        videoLanguage: parsed.videoLanguage === "hindi" ? "hindi" : "english",
        saveHistory: parsed.saveHistory !== false,
      };
    }
    const legacyLang = localStorage.getItem(LEGACY_LANG_KEY);
    return {
      videoLanguage: legacyLang === "hindi" ? "hindi" : "english",
      saveHistory: true,
    };
  } catch {
    return { videoLanguage: "english", saveHistory: true };
  }
}

export function saveSettings(settings) {
  try {
    localStorage.setItem(SETTINGS_KEY, JSON.stringify(settings));
    localStorage.setItem(LEGACY_LANG_KEY, settings.videoLanguage);
  } catch {
    // storage may be disabled or full
  }
}

export function loadHistory() {
  try {
    const raw = localStorage.getItem(HISTORY_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}

export function persistHistory(entries) {
  try {
    localStorage.setItem(HISTORY_KEY, JSON.stringify(entries.slice(0, MAX_HISTORY_ITEMS)));
  } catch {
    // ignore quota failures gracefully
  }
}

export function clearStoredHistory() {
  try {
    localStorage.removeItem(HISTORY_KEY);
  } catch {
    // ignore
  }
}

export function getStorageBytes() {
  try {
    const h = localStorage.getItem(HISTORY_KEY) || "";
    const s = localStorage.getItem(SETTINGS_KEY) || "";
    return (h.length + s.length) * 2;
  } catch {
    return 0;
  }
}

export function extractJdHeadline(jobDescription) {
  if (!jobDescription) return "";
  const firstLine = jobDescription
    .split(/\r?\n/)
    .map((line) => line.trim())
    .find((line) => line.length >= 4);
  if (!firstLine) return "";
  return firstLine.length > 68 ? `${firstLine.slice(0, 65)}...` : firstLine;
}

export function createMatchHistoryEntry({ fileName, fileSize, jobDescription, result }) {
  const techSkills = (result.candidate_profile?.technical_skills || []).map((s) => s.skill);
  const softSkills = (result.candidate_profile?.soft_skills || []).map((s) => s.skill);
  return {
    id: `match-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
    type: "match",
    timestamp: new Date().toISOString(),
    fileName,
    fileSize,
    label: extractJdHeadline(jobDescription) || "Job description match",
    jobDescription,
    overallScore: Number(result.final_match_score ?? 0),
    skillMatchScore: Number(result.skill_match_score ?? 0),
    textScore: Number(result.semantic_similarity_score ?? 0),
    confidence: result.confidence || "moderate",
    matchedCount: (result.matched_skills || []).length,
    missingCount: (result.missing_skills || []).length,
    skillsIdentified: [...new Set([...techSkills, ...softSkills])],
    result,
  };
}

export function createJobHistoryEntry({ fileName, fileSize, result }) {
  const topJob = result.recommended_jobs?.[0] || null;
  const techSkills = (result.candidate_profile?.technical_skills || []).map((s) => s.skill);
  const softSkills = (result.candidate_profile?.soft_skills || []).map((s) => s.skill);
  return {
    id: `jobs-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
    type: "jobs",
    sourceMode: result.source_mode === "live" ? "live" : "catalog",
    timestamp: new Date().toISOString(),
    fileName,
    fileSize,
    label: topJob ? `Top match: ${topJob.job_title}` : "Catalog job matching",
    overallScore: topJob ? Number(topJob.final_match_score ?? 0) : 0,
    skillMatchScore: topJob ? Number(topJob.skill_match ?? 0) : 0,
    textScore: topJob ? Number(topJob.score_breakdown?.semantic_similarity ?? 0) : 0,
    confidence: result.confidence || "moderate",
    matchedCount: topJob ? (topJob.matched_skills || []).length : 0,
    missingCount: topJob ? (topJob.missing_skills || []).length : 0,
    jobsCount: (result.recommended_jobs || []).length,
    skillsIdentified: [...new Set([...techSkills, ...softSkills])],
    result,
  };
}

export function computeDashboardStats(history) {
  const totalAnalyses = history.length;
  const uniqueResumes = new Set(history.map((h) => h.fileName)).size;

  const matchEntries = history.filter((h) => h.type === "match");
  const allWithScore = history.filter((h) => Number.isFinite(h.overallScore));

  const avgMatchScore =
    allWithScore.length > 0
      ? Math.round(
          (allWithScore.reduce((sum, item) => sum + item.overallScore, 0) /
            allWithScore.length) *
            10
        ) / 10
      : null;

  const avgSkillMatch =
    allWithScore.length > 0
      ? Math.round(
          (allWithScore.reduce((sum, item) => sum + item.skillMatchScore, 0) /
            allWithScore.length) *
            10
        ) / 10
      : null;

  const avgJdScore =
    matchEntries.length > 0
      ? Math.round(
          (matchEntries.reduce((sum, item) => sum + item.overallScore, 0) /
            matchEntries.length) *
            10
        ) / 10
      : null;

  const skillCounts = new Map();
  history.forEach((entry) => {
    (entry.skillsIdentified || []).forEach((skill) => {
      skillCounts.set(skill, (skillCounts.get(skill) || 0) + 1);
    });
  });

  const topSkills = [...skillCounts.entries()]
    .sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]))
    .slice(0, 6)
    .map(([skill, count]) => ({ skill, count }));

  return {
    totalAnalyses,
    uniqueResumes,
    matchRunsCount: matchEntries.length,
    avgMatchScore,
    avgSkillMatch,
    avgJdScore,
    uniqueSkillsCount: skillCounts.size,
    topSkills,
  };
}

// Deterministic, evidence-based resume completeness breakdown derived solely
// from the fields returned by backend/resume_parser.py.
export function computeProfileEvidence(profile) {
  if (!profile) {
    return { score: 0, passed: 0, total: 5, checks: [] };
  }
  const techSkills = profile.technical_skills || [];
  const demonstratedCount = techSkills.filter((s) => s.demonstrated).length;
  const hasExp =
    (profile.work_experience || []).length > 0 || (profile.internships || []).length > 0;
  const hasEdu = (profile.education || []).some((e) => Boolean(e.degree));
  const hasProjects = (profile.projects || []).length > 0;
  const hasDates = profile.experience_years !== null && profile.experience_years !== undefined;

  const checks = [
    {
      label: "Technical skills verified",
      ok: techSkills.length > 0,
      detail:
        techSkills.length > 0
          ? `${techSkills.length} found (${demonstratedCount} demonstrated)`
          : "None detected in resume text",
    },
    {
      label: "Experience or internships",
      ok: hasExp,
      detail: hasExp
        ? `${(profile.work_experience || []).length} role(s), ${(profile.internships || []).length} internship(s)`
        : "No role or internship entries found",
    },
    {
      label: "Dated experience span",
      ok: hasDates,
      detail: hasDates
        ? `${profile.experience_years} yrs computed from dates`
        : "No explicit date range detected",
    },
    {
      label: "Education degree",
      ok: hasEdu,
      detail: hasEdu
        ? profile.highest_education || `${profile.education.length} entry(s) found`
        : "No explicit degree found",
    },
    {
      label: "Project evidence",
      ok: hasProjects,
      detail: hasProjects
        ? `${profile.projects.length} project(s) extracted`
        : "No project entries found",
    },
  ];

  const passed = checks.filter((c) => c.ok).length;
  return {
    passed,
    total: checks.length,
    score: Math.round((passed / checks.length) * 100),
    checks,
  };
}

export function formatRelativeTime(isoString) {
  const date = new Date(isoString);
  if (Number.isNaN(date.getTime())) return "";
  const diffSec = Math.floor((Date.now() - date.getTime()) / 1000);
  if (diffSec < 60) return "Just now";
  const diffMin = Math.floor(diffSec / 60);
  if (diffMin < 60) return `${diffMin}m ago`;
  const diffHr = Math.floor(diffMin / 60);
  if (diffHr < 24) return `${diffHr}h ago`;
  const diffDay = Math.floor(diffHr / 24);
  if (diffDay < 7) return `${diffDay}d ago`;
  return date.toLocaleDateString(undefined, { month: "short", day: "numeric" });
}

export function formatDateTime(isoString) {
  const date = new Date(isoString);
  if (Number.isNaN(date.getTime())) return "";
  return date.toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function scoreTone(score) {
  if (score >= 70) return "success";
  if (score >= 45) return "warning";
  return "error";
}

