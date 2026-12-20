import { scoreTone } from "../utils/storage.js";

const TONE_COLOR = {
  success: "var(--success)",
  warning: "var(--warning)",
  error: "var(--error)",
  accent: "var(--accent)",
};

export function ScoreRing({ score, label = "Match score", size = 112 }) {
  const safe = Number.isFinite(score) ? Math.max(0, Math.min(100, score)) : 0;
  const strokeWidth = 8;
  const radius = (size - strokeWidth) / 2;
  const circumference = 2 * Math.PI * radius;
  const dashOffset = circumference - (safe / 100) * circumference;
  const tone = scoreTone(safe);

  return (
    <div className="score-ring-wrap" style={{ width: size, height: size }}>
      <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`} aria-hidden="true">
        <circle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          fill="none"
          stroke="var(--border)"
          strokeWidth={strokeWidth}
        />
        <circle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          fill="none"
          stroke={TONE_COLOR[tone]}
          strokeWidth={strokeWidth}
          strokeLinecap="round"
          strokeDasharray={circumference}
          strokeDashoffset={dashOffset}
          transform={`rotate(-90 ${size / 2} ${size / 2})`}
          style={{ transition: "stroke-dashoffset 0.35s ease" }}
        />
      </svg>
      <div className="score-ring-center">
        <span className="score-ring-value tabular-nums">{Math.round(safe)}</span>
        <span className="score-ring-label">{label}</span>
      </div>
    </div>
  );
}

export function MetricBar({ label, value, suffix = "%", tone = "accent" }) {
  const safe = Number.isFinite(value) ? Math.max(0, Math.min(100, value)) : 0;
  return (
    <div className="bar-row">
      <div className="bar-row-head">
        <span className="bar-row-label">{label}</span>
        <span className="bar-row-val">
          {Number.isFinite(value) ? `${Math.round(value * 10) / 10}${suffix}` : "—"}
        </span>
      </div>
      <div className="progress-track">
        <div
          className={`progress-fill ${tone === "accent" ? "" : tone}`}
          style={{ width: `${safe}%` }}
        />
      </div>
    </div>
  );
}

// Clean SVG bar chart showing scores across recent REAL analyses.
export function ScoreHistoryChart({ entries }) {
  const items = entries.slice(0, 8).reverse();
  if (items.length === 0) return null;

  const width = 560;
  const height = 210;
  const padLeft = 36;
  const padRight = 14;
  const padTop = 18;
  const padBottom = 42;
  const plotW = width - padLeft - padRight;
  const plotH = height - padTop - padBottom;
  const step = plotW / Math.max(items.length, 1);
  const barW = Math.min(40, Math.max(18, step * 0.56));
  const yTicks = [0, 25, 50, 75, 100];

  return (
    <div className="chart-container">
      <svg
        viewBox={`0 0 ${width} ${height}`}
        className="chart-svg"
        role="img"
        aria-label="Recent match scores bar chart"
      >
        {yTicks.map((tick) => {
          const y = padTop + plotH - (tick / 100) * plotH;
          return (
            <g key={tick}>
              <line
                x1={padLeft}
                x2={width - padRight}
                y1={y}
                y2={y}
                stroke="var(--border)"
                strokeWidth="1"
              />
              <text
                x={padLeft - 8}
                y={y + 4}
                textAnchor="end"
                fontSize="10.5"
                fill="var(--text-tertiary)"
              >
                {tick}
              </text>
            </g>
          );
        })}

        {items.map((item, idx) => {
          const val = Math.max(0, Math.min(100, item.overallScore || 0));
          const barH = (val / 100) * plotH;
          const x = padLeft + idx * step + (step - barW) / 2;
          const y = padTop + plotH - barH;
          const shortName = item.fileName.replace(/\.pdf$/i, "");
          const label = shortName.length > 10 ? `${shortName.slice(0, 9)}…` : shortName;
          const fill = item.type === "match" ? "#287C78" : "#6B9E9B";

          return (
            <g key={item.id}>
              <title>{`${item.fileName} (${item.type === "match" ? "JD Match" : "Job Match"}): ${item.overallScore}`}</title>
              <rect
                x={x}
                y={y}
                width={barW}
                height={Math.max(barH, 2)}
                rx="4"
                fill={fill}
              />
              <text
                x={x + barW / 2}
                y={Math.max(12, y - 5)}
                textAnchor="middle"
                fontSize="10.5"
                fontWeight="500"
                fill="var(--text-primary)"
              >
                {Math.round(val)}
              </text>
              <text
                x={x + barW / 2}
                y={height - 18}
                textAnchor="middle"
                fontSize="10.5"
                fill="var(--text-secondary)"
              >
                {label}
              </text>
              <text
                x={x + barW / 2}
                y={height - 5}
                textAnchor="middle"
                fontSize="9.5"
                fill="var(--text-tertiary)"
              >
                {item.type === "match" ? "JD" : "Jobs"}
              </text>
            </g>
          );
        })}
      </svg>
    </div>
  );
}

