import { toDisplayValue } from "../api_client/backend";
import { colors, font, radius } from "../styles/theme";

type ComparisonRow = {
  company: string;
  metric: string;
  baseline_period: string | null;
  target_period: string | null;
  baseline_value: number | null;
  target_value: number | null;
  delta: number | null;
  change_ratio: number | null;
};

const HEADERS = [
  "Company", "Metric", "Baseline Period", "Target Period",
  "Baseline", "Target", "Delta", "Change",
];

function NullBadge() {
  return (
    <span
      style={{
        fontFamily: font.mono,
        fontSize: "11px",
        fontWeight: 700,
        padding: "2px 6px",
        borderRadius: "4px",
        background: "#2a0a0a",
        color: colors.accent.red,
        border: `1px solid #4a1010`,
        letterSpacing: "0.05em",
      }}
    >
      NULL
    </span>
  );
}

function DeltaCell({ delta, ratio }: { delta: number | null; ratio: number | null }) {
  if (delta === null) return <NullBadge />;
  const positive = delta >= 0;
  const color = positive ? colors.accent.green : colors.accent.red;
  const arrow = positive ? "▲" : "▼";
  const pct   = ratio !== null ? ` (${(ratio * 100).toFixed(1)}%)` : "";
  return (
    <span style={{ fontFamily: font.mono, color, fontWeight: 600 }}>
      {arrow} {delta > 0 ? "+" : ""}{delta.toFixed(2)}{pct}
    </span>
  );
}

function ValueCell({ v }: { v: number | null }) {
  if (v === null) return <NullBadge />;
  return (
    <span style={{ fontFamily: font.mono, color: colors.text.primary }}>
      {v.toLocaleString()}
    </span>
  );
}

export function ComparisonTable({ rows }: { rows: ComparisonRow[] }) {
  return (
    <section>
      <SectionTitle>Comparison Results</SectionTitle>
      <div
        style={{
          background: colors.bg.card,
          border: `1px solid ${colors.border}`,
          borderRadius: radius.md,
          overflow: "hidden",
        }}
      >
        <table>
          <thead>
            <tr style={{ borderBottom: `1px solid ${colors.border}` }}>
              {HEADERS.map((h) => (
                <th
                  key={h}
                  style={{
                    padding: "10px 16px",
                    fontSize: "11px",
                    fontWeight: 600,
                    letterSpacing: "0.07em",
                    textTransform: "uppercase",
                    color: colors.text.muted,
                    whiteSpace: "nowrap",
                  }}
                >
                  {h}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.length === 0 ? (
              <tr>
                <td
                  colSpan={HEADERS.length}
                  style={{ padding: "32px", textAlign: "center", color: colors.text.muted }}
                >
                  No comparisons available
                </td>
              </tr>
            ) : (
              rows.map((row, i) => (
                <tr
                  key={`${row.company}-${row.metric}-${i}`}
                  style={{
                    borderBottom: i < rows.length - 1 ? `1px solid ${colors.border}` : "none",
                    transition: "background 0.15s",
                  }}
                  onMouseEnter={(e) => (e.currentTarget.style.background = colors.bg.surface)}
                  onMouseLeave={(e) => (e.currentTarget.style.background = "transparent")}
                >
                  <td style={td}>{row.company}</td>
                  <td style={{ ...td, color: colors.accent.blue }}>{row.metric}</td>
                  <td style={{ ...td, color: colors.text.secondary }}>{toDisplayValue(row.baseline_period)}</td>
                  <td style={{ ...td, color: colors.text.secondary }}>{toDisplayValue(row.target_period)}</td>
                  <td style={td}><ValueCell v={row.baseline_value} /></td>
                  <td style={td}><ValueCell v={row.target_value} /></td>
                  <td style={td}><DeltaCell delta={row.delta} ratio={null} /></td>
                  <td style={td}><DeltaCell delta={row.delta} ratio={row.change_ratio} /></td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </section>
  );
}

const td: React.CSSProperties = {
  padding: "11px 16px",
  fontSize: "13px",
  color: colors.text.primary,
  whiteSpace: "nowrap",
};

export function SectionTitle({ children }: { children: React.ReactNode }) {
  return (
    <h2
      style={{
        fontSize: "12px",
        fontWeight: 700,
        letterSpacing: "0.1em",
        textTransform: "uppercase",
        color: colors.text.muted,
        marginBottom: "10px",
      }}
    >
      {children}
    </h2>
  );
}
