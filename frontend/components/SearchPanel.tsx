import { useState } from "react";
import type { DataApiParams } from "../api_client/backend";
import { colors, font, radius } from "../styles/theme";

const CURRENT_YEAR = new Date().getFullYear();

const QUICK_STOCKS = [
  { label: "贵州茅台", code: "600519" },
  { label: "平安银行", code: "000001" },
  { label: "招商银行", code: "600036" },
  { label: "宁德时代", code: "300750" },
  { label: "比亚迪",   code: "002594" },
  { label: "五粮液",   code: "000858" },
];

const PERIOD_OPTIONS = [
  { value: 4,  label: "4 期" },
  { value: 8,  label: "8 期" },
  { value: 12, label: "12 期" },
];

const inputStyle: React.CSSProperties = {
  background:   colors.bg.page,
  border:       `1px solid ${colors.border}`,
  borderRadius: radius.sm,
  color:        colors.text.primary,
  fontFamily:   font.sans,
  fontSize:     "13px",
  padding:      "8px 12px",
  outline:      "none",
  width:        "100%",
  boxSizing:    "border-box",
};

const labelStyle: React.CSSProperties = {
  fontSize:      "11px",
  fontWeight:    600,
  letterSpacing: "0.07em",
  textTransform: "uppercase",
  color:         colors.text.muted,
  marginBottom:  "6px",
  display:       "block",
};

type SearchPanelProps = {
  onSearch: (params: DataApiParams) => void;
  loading:  boolean;
};

export function SearchPanel({ onSearch, loading }: SearchPanelProps) {
  const [stocks,    setStocks]    = useState("600519");
  const [startYear, setStartYear] = useState(CURRENT_YEAR - 3);
  const [periods,   setPeriods]   = useState(8);

  function addStock(code: string) {
    setStocks((prev) => {
      const list = prev.split(",").map((s) => s.trim()).filter(Boolean);
      return list.includes(code) ? prev : [...list, code].join(",");
    });
  }

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    onSearch({ stocks, start_year: startYear, periods });
  }

  return (
    <section
      style={{
        background:   colors.bg.card,
        border:       `1px solid ${colors.border}`,
        borderRadius: radius.md,
        padding:      "20px 24px",
      }}
    >
      {/* 标题 */}
      <div
        style={{
          fontSize:      "11px",
          fontWeight:    700,
          letterSpacing: "0.1em",
          textTransform: "uppercase",
          color:         colors.accent.blue,
          marginBottom:  "16px",
          display:       "flex",
          alignItems:    "center",
          gap:           "8px",
        }}
      >
        财务数据查询
        <span
          style={{
            fontSize:     "10px",
            padding:      "2px 7px",
            borderRadius: "10px",
            background:   "#0a1a2a",
            color:        colors.accent.blue,
            border:       `1px solid #0d3060`,
            fontWeight:   600,
          }}
        >
          akshare
        </span>
      </div>

      <form onSubmit={handleSubmit}>
        <div
          style={{
            display:             "grid",
            gridTemplateColumns: "3fr 1fr 1fr auto",
            gap:                 "16px",
            alignItems:          "end",
          }}
        >
          {/* 股票代码 */}
          <div>
            <label style={labelStyle}>股票代码（逗号分隔）</label>
            <input
              style={inputStyle}
              value={stocks}
              onChange={(e) => setStocks(e.target.value)}
              placeholder="如：600519,000858,300750"
            />
          </div>

          {/* 起始年份 */}
          <div>
            <label style={labelStyle}>起始年份</label>
            <select
              style={{ ...inputStyle, cursor: "pointer" }}
              value={startYear}
              onChange={(e) => setStartYear(Number(e.target.value))}
            >
              {Array.from({ length: 8 }, (_, i) => CURRENT_YEAR - 1 - i).map((y) => (
                <option key={y} value={y} style={{ background: colors.bg.card }}>
                  {y}
                </option>
              ))}
            </select>
          </div>

          {/* 查询期数 */}
          <div>
            <label style={labelStyle}>查询期数</label>
            <select
              style={{ ...inputStyle, cursor: "pointer" }}
              value={periods}
              onChange={(e) => setPeriods(Number(e.target.value))}
            >
              {PERIOD_OPTIONS.map((o) => (
                <option key={o.value} value={o.value} style={{ background: colors.bg.card }}>
                  {o.label}
                </option>
              ))}
            </select>
          </div>

          {/* 搜索按钮 */}
          <button
            type="submit"
            disabled={loading}
            style={{
              background:   loading ? colors.bg.surface : colors.accent.blue,
              border:       "none",
              borderRadius: radius.sm,
              color:        loading ? colors.text.muted : "#fff",
              cursor:       loading ? "not-allowed" : "pointer",
              fontFamily:   font.sans,
              fontSize:     "13px",
              fontWeight:   600,
              padding:      "8px 20px",
              whiteSpace:   "nowrap",
              height:       "36px",
              transition:   "background 0.15s",
            }}
          >
            {loading ? "获取中…" : "获取财报"}
          </button>
        </div>
      </form>

      {/* 快速选股 */}
      <div style={{ marginTop: "12px", display: "flex", gap: "8px", flexWrap: "wrap", alignItems: "center" }}>
        <span style={{ fontSize: "11px", color: colors.text.muted }}>快速选股：</span>
        {QUICK_STOCKS.map((s) => (
          <button
            key={s.code}
            type="button"
            onClick={() => addStock(s.code)}
            style={{
              background:   "transparent",
              border:       `1px solid ${colors.border}`,
              borderRadius: "4px",
              color:        colors.accent.blue,
              cursor:       "pointer",
              fontFamily:   font.mono,
              fontSize:     "11px",
              padding:      "2px 8px",
              transition:   "border-color 0.15s",
            }}
          >
            {s.label} <span style={{ color: colors.text.muted }}>{s.code}</span>
          </button>
        ))}
      </div>
    </section>
  );
}
