import type { AgentIssue } from "../api_client/backend";
import { colors, font, radius } from "../styles/theme";
import { SectionTitle } from "./ComparisonTable";

type IssuesTableProps = {
  issues: AgentIssue[];
};

export function IssuesTable({ issues }: IssuesTableProps) {
  if (issues.length === 0) return null;

  return (
    <section>
      <SectionTitle>
        验证问题
        <span
          style={{
            marginLeft:   "8px",
            fontFamily:   font.mono,
            fontSize:     "11px",
            fontWeight:   700,
            padding:      "1px 7px",
            borderRadius: "10px",
            background:   "#2a1f0a",
            color:        colors.accent.amber,
            border:       `1px solid #4a3510`,
            letterSpacing: 0,
          }}
        >
          {issues.length}
        </span>
      </SectionTitle>

      <div
        style={{
          background:   colors.bg.card,
          border:       `1px solid ${colors.border}`,
          borderRadius: radius.md,
          overflow:     "hidden",
        }}
      >
        {/* 表头 */}
        <div
          style={{
            display:             "grid",
            gridTemplateColumns: "80px 1fr 120px 160px 1fr",
            gap:                 "0 16px",
            padding:             "8px 16px",
            borderBottom:        `1px solid ${colors.border}`,
            fontSize:            "11px",
            fontWeight:          600,
            letterSpacing:       "0.07em",
            textTransform:       "uppercase",
            color:               colors.text.muted,
          }}
        >
          <span>阶段</span>
          <span>错误信息</span>
          <span>公司</span>
          <span>报告期</span>
          <span>指标</span>
        </div>

        {/* 数据行 */}
        {issues.map((issue, i) => (
          <div
            key={i}
            style={{
              display:             "grid",
              gridTemplateColumns: "80px 1fr 120px 160px 1fr",
              gap:                 "0 16px",
              alignItems:         "center",
              padding:             "10px 16px",
              borderBottom:        i < issues.length - 1 ? `1px solid ${colors.border}` : "none",
              transition:          "background 0.15s",
            }}
            onMouseEnter={(e) => (e.currentTarget.style.background = colors.bg.surface)}
            onMouseLeave={(e) => (e.currentTarget.style.background = "transparent")}
          >
            {/* 阶段 badge */}
            <span
              style={{
                fontFamily:   font.mono,
                fontSize:     "10px",
                fontWeight:   700,
                padding:      "2px 6px",
                borderRadius: "4px",
                background:   "#2a1f0a",
                color:        colors.accent.amber,
                border:       `1px solid #4a3510`,
                whiteSpace:   "nowrap",
                width:        "fit-content",
              }}
            >
              {issue.stage ?? "validation"}
            </span>

            {/* 错误信息 */}
            <span
              style={{
                fontSize:   "12px",
                color:      colors.accent.red,
                fontFamily: font.mono,
                overflow:   "hidden",
                textOverflow: "ellipsis",
                whiteSpace: "nowrap",
              }}
            >
              {issue.error}
            </span>

            {/* 公司 */}
            <span style={{ fontSize: "13px", color: colors.text.primary }}>
              {issue.row?.company ?? "—"}
            </span>

            {/* 报告期 */}
            <span
              style={{
                fontFamily: font.mono,
                fontSize:   "12px",
                color:      colors.text.secondary,
              }}
            >
              {issue.row?.period ?? "—"}
            </span>

            {/* 指标 */}
            <span
              style={{
                fontSize:     "12px",
                color:        colors.accent.blue,
                overflow:     "hidden",
                textOverflow: "ellipsis",
                whiteSpace:   "nowrap",
              }}
            >
              {issue.row?.metric ?? "—"}
            </span>
          </div>
        ))}
      </div>
    </section>
  );
}
