import { colors, font } from "../styles/theme";

type TopBarProps = {
  status: string | null;
  traceId: string | null;
};

const statusColor: Record<string, string> = {
  ok:                   colors.accent.green,
  partial_with_issues:  colors.accent.amber,
  failed:               colors.accent.red,
};

const statusLabel: Record<string, string> = {
  ok:                   "LIVE",
  partial_with_issues:  "PARTIAL",
  failed:               "FAILED",
};

export function TopBar({ status, traceId }: TopBarProps) {
  const dot   = status ? (statusColor[status] ?? colors.text.muted) : colors.text.muted;
  const label = status ? (statusLabel[status] ?? status.toUpperCase()) : "LOADING";

  return (
    <header
      style={{
        position: "sticky",
        top: 0,
        zIndex: 100,
        display: "flex",
        alignItems: "center",
        justifyContent: "space-between",
        padding: "0 24px",
        height: "52px",
        background: colors.bg.card,
        borderBottom: `1px solid ${colors.border}`,
      }}
    >
      <div style={{ display: "flex", alignItems: "center", gap: "10px" }}>
        <span style={{ fontSize: "11px", fontWeight: 700, letterSpacing: "0.1em", color: colors.accent.blue }}>
          财务分析平台
        </span>
        <span style={{ color: colors.border }}>|</span>
        <span style={{ fontSize: "13px", color: colors.text.secondary }}>
          A 股财务数据 · akshare
        </span>
      </div>

      <div style={{ display: "flex", alignItems: "center", gap: "20px" }}>
        {traceId && (
          <span style={{ fontFamily: font.mono, fontSize: "11px", color: colors.text.muted }}>
            trace: {traceId.slice(0, 8)}…
          </span>
        )}
        <span
          style={{
            display: "flex",
            alignItems: "center",
            gap: "6px",
            fontSize: "11px",
            fontWeight: 700,
            letterSpacing: "0.08em",
            color: dot,
          }}
        >
          <span
            style={{
              width: "7px",
              height: "7px",
              borderRadius: "50%",
              background: dot,
              boxShadow: `0 0 6px ${dot}`,
            }}
          />
          {label}
        </span>
      </div>
    </header>
  );
}
