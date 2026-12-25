import { ApiError, apiFetch } from "./http";

type AnalysisJobStatus = "queued" | "running" | "completed" | "failed";

interface AnalysisJobResponse {
  id: string;
  table_id: number;
  analysis_key: string;
  status: AnalysisJobStatus;
  params: Record<string, unknown>;
  created_at: string;
  updated_at: string;
  cached: boolean;
  error_status: number | null;
  error_detail: string | null;
}

function isMessageEvent(event: Event): event is MessageEvent<string> {
  return "data" in event && typeof (event as MessageEvent).data === "string";
}

function jobError(job: AnalysisJobResponse): ApiError {
  return new ApiError(
    job.error_status ?? 500,
    job.error_detail ?? "Analysis failed.",
  );
}

async function fetchResult<T>(jobId: string): Promise<T> {
  return apiFetch<T>(`/api/analysis-jobs/${encodeURIComponent(jobId)}/result`);
}

async function pollUntilDone<T>(jobId: string): Promise<T> {
  for (;;) {
    const job = await apiFetch<AnalysisJobResponse>(
      `/api/analysis-jobs/${encodeURIComponent(jobId)}`,
    );
    if (job.status === "completed") return fetchResult<T>(jobId);
    if (job.status === "failed") throw jobError(job);
    await new Promise((resolve) => setTimeout(resolve, 250));
  }
}

export async function runAnalysisJob<T>(
  tableId: number | string,
  analysisKey: string,
  params: unknown,
): Promise<T> {
  const job = await apiFetch<AnalysisJobResponse>(
    `/api/tables/${tableId}/analysis-jobs`,
    {
      method: "POST",
      body: JSON.stringify({ analysis_key: analysisKey, params }),
    },
  );
  if (job.status === "completed") return fetchResult<T>(job.id);
  if (job.status === "failed") throw jobError(job);
  if (typeof EventSource === "undefined") return pollUntilDone<T>(job.id);

  return new Promise<T>((resolve, reject) => {
    let settled = false;
    const source = new EventSource(
      `/api/analysis-jobs/${encodeURIComponent(job.id)}/events`,
    );
    const finish = (action: () => void) => {
      if (settled) return;
      settled = true;
      source.close();
      action();
    };

    source.addEventListener("result", (event) => {
      try {
        const data = JSON.parse((event as MessageEvent).data as string) as T;
        finish(() => resolve(data));
      } catch {
        finish(() => reject(new ApiError(500, "Invalid analysis result.")));
      }
    });

    source.addEventListener("error", (event) => {
      if (isMessageEvent(event)) {
        let status = 500;
        let detail = "Analysis failed.";
        try {
          const payload = JSON.parse(event.data) as {
            status?: number;
            detail?: string;
          };
          if (typeof payload.status === "number") status = payload.status;
          if (typeof payload.detail === "string") detail = payload.detail;
        } catch {
          // Keep the default error.
        }
        finish(() => reject(new ApiError(status, detail)));
        return;
      }
      if (settled) return;
      settled = true;
      source.close();
      void pollUntilDone<T>(job.id).then(resolve, reject);
    });
  });
}
