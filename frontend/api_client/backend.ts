const BACKEND_URL =
  process.env.NEXT_PUBLIC_BACKEND_URL?.replace(/\/$/, "") ?? "http://127.0.0.1:8000";

// ── 公共辅助 ───────────────────────────────────────────────────────────────────

export function toDisplayValue(value: unknown): string {
  if (value === null || value === undefined || value === "") return "NULL";
  return String(value);
}

// ── 新管道：akshare 直连 ────────────────────────────────────────────────────────

export type DataApiParams = {
  stocks:     string;  // 逗号分隔，如 "600519,000858"
  start_year: number;  // 起始年份，如 2022
  periods:    number;  // 每股最多返回期数
};

export type AgentIssue = {
  stage:     string;
  row_index: number;
  error:     string;
  row?: {
    company?: string;
    period?:  string;
    metric?:  string;
    value?:   unknown;
  };
};

export type ComparisonRow = {
  company:         string;
  metric:          string;
  baseline_period: string | null;
  target_period:   string | null;
  baseline_value:  number | null;
  target_value:    number | null;
  delta:           number | null;
  change_ratio:    number | null;
};

export type DataApiOutput = {
  source:        string;
  stocks:        string[];
  total_records: number;
  status:        string;
  errors:        Array<{ stock_code: string; error?: string; errors?: string[] }>;
};

export type AgentReport = {
  company:         string;
  stock_code:      string;
  summary:         string;
  highlights:      string[];
  risks:           string[];
  recommendations: string[];
  rating:          string;   // "A" | "B" | "C" | "D" | "N/A"
  raw_llm_output:  string;
  status:          string;   // "ok" | "failed"
  error:           string | null;
};

export type AgentOutput = {
  tasks:         string[];
  input_tables:  number;
  valid_records: number;
  issues:        AgentIssue[];
  comparisons:   ComparisonRow[];
  status:        string;
  report:        AgentReport | null;
};

export type PipelineResult = {
  trace_id: string;
  mode:     string;
  data_api: DataApiOutput;
  agent:    AgentOutput;
  error?:   string;
};

export async function fetchDemoPipeline(): Promise<PipelineResult> {
  const response = await fetch(`${BACKEND_URL}/api/pipeline/demo`);
  if (!response.ok) throw new Error(`Backend returned ${response.status}`);
  return response.json();
}

export async function fetchDataApiPipeline(params: DataApiParams): Promise<PipelineResult> {
  const response = await fetch(`${BACKEND_URL}/api/pipeline/data-api`, {
    method:  "POST",
    headers: { "Content-Type": "application/json" },
    body:    JSON.stringify(params),
  });
  if (!response.ok) {
    let detail = "";
    try { detail = (await response.json())?.detail ?? ""; } catch { detail = ""; }
    throw new Error(`请求失败: ${response.status} ${detail}`);
  }
  return response.json();
}
