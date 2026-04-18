import { colors, font, radius } from "../styles/theme";

type Metric = {
  label:   string;
  value:   string | number;
  accent?: string;
  sub?:    string;
};

type SummaryCardsProps = {
  source:       string;    // "akshare" | "demo"
  totalRecords: number;    // 原始指标条数
  validRecords: number;    // agent 验证后有效条数
  comparisons:  number;    // 对比结果数量
  issueCount:   number;    // 验证问题数
  status:       string;    // agent 状态
};

export function SummaryCards({
  source,
  totalRecords,
  validRecords,
  comparisons,
  issueCount,
  status,
}: SummaryCardsProps) {
  const issueAccent   = issueCount > 0 ? colors.accent.amber : colors.accent.green;
  const statusAccent  = status === "ok" ? colors.accent.green
                      : status === "partial_with_issues" ? colors.accent.amber
                      : colors.accent.red;

  const metrics: Metric[] = [
    {
      label:  "数据源",
      value:  source.toUpperCase(),
      sub:    "新浪财经 via akshare",
      accent: colors.accent.blue,
    },
    {
      label:  "指标记录",
      value:  totalRecords,
      sub:    `有效 ${validRecords} 条`,
      accent: colors.accent.purple,
    },
    {
      label:  "验证问题",
      value:  issueCount,
      sub:    issueCount === 0 ? "全部通过" : "需人工复核",
      accent: issueAccent,
    },
    {
      label:  "对比结果",
      value:  comparisons,
      sub:    "跨期变化分析",
      accent: statusAccent,
    },
  ];

  return (
    <section>
      <div
        style={{
          display:             "grid",
          gridTemplateColumns: "repeat(4, 1fr)",
          gap:                 "12px",
        }}
      >
        {metrics.map((m) => (
          <article
            key={m.label}
            style={{
              background:   colors.bg.card,
              border:       `1px solid ${colors.border}`,
              borderRadius: radius.md,
              padding:      "16px 20px",
              position:     "relative",
              overflow:     "hidden",
            }}
          >
            {/* 左侧彩色边条 */}
            <div
              style={{
                position:     "absolute",
                top:          0,
                left:         0,
                width:        "3px",
                height:       "100%",
                background:   m.accent ?? colors.accent.blue,
                borderRadius: `${radius.md} 0 0 ${radius.md}`,
              }}
            />
            <div
              style={{
                fontSize:      "11px",
                fontWeight:    600,
                letterSpacing: "0.08em",
                color:         colors.text.muted,
                textTransform: "uppercase",
                marginBottom:  "8px",
              }}
            >
              {m.label}
            </div>
            <div
              style={{
                fontSize:     typeof m.value === "string" ? "16px" : "28px",
                fontWeight:   700,
                fontFamily:   font.mono,
                color:        m.accent ?? colors.text.primary,
                lineHeight:   1,
                marginBottom: "6px",
                letterSpacing: typeof m.value === "string" ? "0.04em" : "0",
              }}
            >
              {m.value}
            </div>
            {m.sub && (
              <div style={{ fontSize: "12px", color: colors.text.muted }}>
                {m.sub}
              </div>
            )}
          </article>
        ))}
      </div>
    </section>
  );
}
