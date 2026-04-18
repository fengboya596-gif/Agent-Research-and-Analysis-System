import { colors, font, radius } from "../styles/theme";
import { SectionTitle } from "./ComparisonTable";

type LogPanelProps = {
  logs: string[];
};

const levelColor: Record<string, string> = {
  error:   colors.accent.red,
  warning: colors.accent.amber,
  info:    colors.accent.blue,
};

function colorize(line: string): React.ReactNode {
  const level = Object.keys(levelColor).find((k) => line.toLowerCase().includes(k));
  const color = level ? levelColor[level] : colors.text.secondary;

  const parts = line.split("=");
  if (parts.length >= 2) {
    return (
      <>
        <span style={{ color: colors.text.muted }}>{parts[0]}=</span>
        <span style={{ color }}>{parts.slice(1).join("=")}</span>
      </>
    );
  }
  return <span style={{ color }}>{line}</span>;
}

export function LogPanel({ logs }: LogPanelProps) {
  return (
    <section>
      <SectionTitle>Trace Logs</SectionTitle>
      <div
        style={{
          background: "#090d14",
          border: `1px solid ${colors.border}`,
          borderRadius: radius.md,
          padding: "16px",
          maxHeight: "220px",
          overflowY: "auto",
          fontFamily: font.mono,
          fontSize: "12px",
          lineHeight: "1.8",
        }}
      >
        {logs.length === 0 ? (
          <span style={{ color: colors.text.muted }}>No logs yet.</span>
        ) : (
          logs.map((line, i) => (
            <div key={i} style={{ display: "flex", gap: "12px" }}>
              <span style={{ color: colors.text.muted, userSelect: "none" }}>
                {String(i + 1).padStart(2, "0")}
              </span>
              <span>{colorize(line)}</span>
            </div>
          ))
        )}
      </div>
    </section>
  );
}
