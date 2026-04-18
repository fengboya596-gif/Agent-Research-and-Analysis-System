import { useEffect, useMemo, useState } from "react";

import {
  fetchDataApiPipeline,
  fetchDemoPipeline,
} from "../api_client/backend";
import type { DataApiParams, PipelineResult } from "../api_client/backend";
import { ComparisonTable } from "../components/ComparisonTable";
import { IssuesTable } from "../components/IssuesTable";
import { LogPanel } from "../components/LogPanel";
import { ReportPanel } from "../components/ReportPanel";
import { SearchPanel } from "../components/SearchPanel";
import { SummaryCards } from "../components/SummaryCards";
import { TopBar } from "../components/TopBar";
import { colors, space } from "../styles/theme";

export default function DashboardPage() {
  const [data,      setData]      = useState<PipelineResult | null>(null);
  const [error,     setError]     = useState<string | null>(null);
  const [loading,   setLoading]   = useState(true);
  const [searching, setSearching] = useState(false);

  // 首次加载：拉取 Demo 数据
  useEffect(() => {
    fetchDemoPipeline()
      .then((r) => { setData(r); setLoading(false); })
      .catch((e: Error) => { setError(e.message); setLoading(false); });
  }, []);

  async function handleSearch(params: DataApiParams) {
    setSearching(true);
    setError(null);
    try {
      const result = await fetchDataApiPipeline(params);
      if (result.error) setError(result.error);
      setData(result);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setSearching(false);
    }
  }

  // 组装日志行
  const logs = useMemo(() => {
    if (error) return [`error=${error}`];
    if (!data)  return ["status=loading"];

    const api   = data.data_api;
    const agent = data.agent;

    const lines = [
      `trace_id=${data.trace_id}`,
      `mode=${data.mode}`,
      `data_api_source=${api?.source ?? "—"}  stocks=${(api?.stocks ?? []).join(",")}`,
      `total_records=${api?.total_records ?? 0}  api_status=${api?.status ?? "—"}`,
      `agent_status=${agent?.status ?? "—"}  input=${agent?.input_tables ?? 0}  valid=${agent?.valid_records ?? 0}`,
      `comparisons=${agent?.comparisons?.length ?? 0}  issues=${agent?.issues?.length ?? 0}`,
    ];

    if (api?.errors?.length) {
      lines.push(`warning=fetch_errors count=${api.errors.length}`);
    }
    if (data.error) {
      lines.push(`pipeline_error=${data.error}`);
    }
    return lines;
  }, [data, error]);

  const hasData  = !!data && !data.error;
  const apiData  = data?.data_api;
  const agentData = data?.agent;

  return (
    <div style={{ minHeight: "100vh", background: colors.bg.page }}>
      <TopBar
        status={agentData?.status ?? null}
        traceId={data?.trace_id ?? null}
      />

      <main
        style={{
          maxWidth:      "1280px",
          margin:        "0 auto",
          padding:       `${space.lg} ${space.lg}`,
          display:       "flex",
          flexDirection: "column",
          gap:           space.lg,
        }}
      >
        {/* 搜索面板 */}
        <SearchPanel onSearch={handleSearch} loading={searching} />

        {/* 错误提示 */}
        {error && (
          <div
            style={{
              background:   "#1a0a0a",
              border:       `1px solid #4a1010`,
              borderRadius: "8px",
              padding:      "12px 20px",
              color:        colors.accent.red,
              fontSize:     "13px",
            }}
          >
            {error}
          </div>
        )}

        {/* 加载态 */}
        {(loading || searching) && (
          <div style={{ color: colors.text.muted, fontSize: "13px", padding: "8px 0" }}>
            {searching
              ? "正在通过 akshare 获取财务数据，请稍候…"
              : "加载 Demo 数据中…"}
          </div>
        )}

        {/* 数据结果 */}
        {hasData && (
          <>
            <SummaryCards
              source={apiData?.source ?? "—"}
              totalRecords={apiData?.total_records ?? 0}
              validRecords={agentData?.valid_records ?? 0}
              comparisons={agentData?.comparisons?.length ?? 0}
              issueCount={agentData?.issues?.length ?? 0}
              status={agentData?.status ?? "—"}
            />
            <ReportPanel report={agentData?.report} />
            <ComparisonTable rows={agentData?.comparisons ?? []} />
            <IssuesTable issues={agentData?.issues ?? []} />
          </>
        )}

        <LogPanel logs={logs} />
      </main>
    </div>
  );
}
