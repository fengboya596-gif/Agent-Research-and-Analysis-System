import type { AgentReport } from "../api_client/backend";
import { colors, font, radius } from "../styles/theme";
import { SectionTitle } from "./ComparisonTable";

// ── 评级颜色映射 ──────────────────────────────────────────────────────────────

const RATING_STYLE: Record<string, { bg: string; color: string; border: string }> = {
  A: { bg: "#0f2a1a", color: "#3fb950", border: "#1a4731" },
  B: { bg: "#0a1a2a", color: "#388bfd", border: "#0d3060" },
  C: { bg: "#2a1f0a", color: "#d29922", border: "#4a3510" },
  D: { bg: "#2a0a0a", color: "#f85149", border: "#4a1010" },
};

// ── 子组件 ────────────────────────────────────────────────────────────────────

function RatingBadge({ rating }: { rating: string }) {
  const letter = rating.trim().charAt(0).toUpperCase();
  const style  = RATING_STYLE[letter] ?? { bg: "#1c2128", color: "#8b949e", border: "#30363d" };
  return (
    <span
      style={{
        display:      "inline-flex",
        alignItems:   "center",
        justifyContent: "center",
        width:        "40px",
        height:       "40px",
        borderRadius: radius.sm,
        background:   style.bg,
        border:       `1px solid ${style.border}`,
        color:        style.color,
        fontSize:     "20px",
        fontWeight:   800,
        fontFamily:   font.mono,
        flexShrink:   0,
      }}
    >
      {letter === "N" ? "—" : letter}
    </span>
  );
}

function BulletList({
  items,
  accent,
}: {
  items: string[];
  accent: string;
}) {
  if (items.length === 0) {
    return (
      <p style={{ fontSize: "13px", color: colors.text.muted, margin: 0 }}>—</p>
    );
  }
  return (
    <ul style={{ margin: 0, padding: 0, listStyle: "none", display: "flex", flexDirection: "column", gap: "8px" }}>
      {items.map((item, i) => (
        <li
          key={i}
          style={{
            display:    "flex",
            alignItems: "flex-start",
            gap:        "8px",
            fontSize:   "13px",
            color:      colors.text.primary,
            lineHeight: 1.55,
          }}
        >
          <span
            style={{
              color:      accent,
              fontSize:   "16px",
              lineHeight: 1,
              flexShrink: 0,
              marginTop:  "1px",
            }}
          >
            ●
          </span>
          {item}
        </li>
      ))}
    </ul>
  );
}

function Column({
  title,
  accent,
  children,
}: {
  title: string;
  accent: string;
  children: React.ReactNode;
}) {
  return (
    <div
      style={{
        background:   colors.bg.surface,
        border:       `1px solid ${colors.border}`,
        borderRadius: radius.md,
        padding:      "16px 18px",
        display:      "flex",
        flexDirection: "column",
        gap:          "10px",
      }}
    >
      <div
        style={{
          fontSize:      "11px",
          fontWeight:    700,
          letterSpacing: "0.09em",
          textTransform: "uppercase",
          color:         accent,
        }}
      >
        {title}
      </div>
      {children}
    </div>
  );
}

// ── 占位态：LLM 未配置 ────────────────────────────────────────────────────────

function LLMNotConfigured() {
  return (
    <div
      style={{
        background:    colors.bg.card,
        border:        `1px dashed ${colors.border}`,
        borderRadius:  radius.md,
        padding:       "28px 24px",
        display:       "flex",
        flexDirection: "column",
        alignItems:    "center",
        gap:           "10px",
        textAlign:     "center",
      }}
    >
      <span style={{ fontSize: "28px", opacity: 0.4 }}>🤖</span>
      <p style={{ margin: 0, fontSize: "14px", fontWeight: 600, color: colors.text.secondary }}>
        LLM 诊断报告未启用
      </p>
      <p style={{ margin: 0, fontSize: "12px", color: colors.text.muted, maxWidth: "380px", lineHeight: 1.6 }}>
        设置环境变量 <code style={{ fontFamily: font.mono, color: colors.accent.blue }}>LLM_API_KEY</code> 后重启后端，
        即可自动生成 AI 财务诊断报告。支持 OpenAI / DeepSeek / Qwen 等兼容接口。
      </p>
    </div>
  );
}

// ── 主组件 ────────────────────────────────────────────────────────────────────

export function ReportPanel({ report }: { report: AgentReport | null | undefined }) {
  return (
    <section>
      <SectionTitle>AI 财务诊断报告</SectionTitle>

      {/* 未配置 LLM */}
      {!report && <LLMNotConfigured />}

      {/* LLM 调用失败 */}
      {report && report.status === "failed" && (
        <div
          style={{
            background:   "#1a0a0a",
            border:       `1px solid #4a1010`,
            borderRadius: radius.md,
            padding:      "16px 20px",
            color:        colors.accent.red,
            fontSize:     "13px",
          }}
        >
          LLM 报告生成失败：{report.error ?? "未知错误"}
        </div>
      )}

      {/* 报告正文 */}
      {report && report.status === "ok" && (
        <div
          style={{
            background:    colors.bg.card,
            border:        `1px solid ${colors.border}`,
            borderRadius:  radius.md,
            overflow:      "hidden",
          }}
        >
          {/* 顶部：公司 + 评级 + 摘要 */}
          <div
            style={{
              display:        "flex",
              alignItems:     "flex-start",
              gap:            "16px",
              padding:        "20px 24px",
              borderBottom:   `1px solid ${colors.border}`,
            }}
          >
            <RatingBadge rating={report.rating} />
            <div style={{ flex: 1, minWidth: 0 }}>
              <div
                style={{
                  display:    "flex",
                  alignItems: "center",
                  gap:        "10px",
                  marginBottom: "8px",
                }}
              >
                <span
                  style={{
                    fontSize:   "15px",
                    fontWeight: 700,
                    color:      colors.text.primary,
                  }}
                >
                  {report.company || "未知公司"}
                </span>
                {report.stock_code && (
                  <span
                    style={{
                      fontSize:     "12px",
                      fontFamily:   font.mono,
                      color:        colors.accent.blue,
                      background:   "#0a1a2a",
                      border:       "1px solid #0d3060",
                      borderRadius: radius.sm,
                      padding:      "2px 8px",
                    }}
                  >
                    {report.stock_code}
                  </span>
                )}
                <span
                  style={{
                    fontSize:     "11px",
                    fontFamily:   font.mono,
                    color:        colors.text.muted,
                    marginLeft:   "auto",
                  }}
                >
                  综合评级 · {report.rating}
                </span>
              </div>
              <p
                style={{
                  margin:     0,
                  fontSize:   "13px",
                  color:      colors.text.secondary,
                  lineHeight: 1.65,
                }}
              >
                {report.summary || "—"}
              </p>
            </div>
          </div>

          {/* 底部：三栏 */}
          <div
            style={{
              display:             "grid",
              gridTemplateColumns: "repeat(3, 1fr)",
              gap:                 "12px",
              padding:             "16px 20px",
            }}
          >
            <Column title="核心亮点" accent={colors.accent.green}>
              <BulletList items={report.highlights} accent={colors.accent.green} />
            </Column>
            <Column title="主要风险" accent={colors.accent.red}>
              <BulletList items={report.risks} accent={colors.accent.red} />
            </Column>
            <Column title="投资建议" accent={colors.accent.blue}>
              <BulletList items={report.recommendations} accent={colors.accent.blue} />
            </Column>
          </div>
        </div>
      )}
    </section>
  );
}
