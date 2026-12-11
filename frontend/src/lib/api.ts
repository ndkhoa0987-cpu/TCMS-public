import { useQuery } from "@tanstack/react-query";

export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    readonly requestId: string | undefined,
  ) {
    super("Yêu cầu API không thành công.");
  }
}

function property(value: unknown, key: string): unknown {
  if (value === null || typeof value !== "object") return undefined;
  return (value as Record<string, unknown>)[key];
}

async function getJson(path: "/api/v1" | "/health/ready", signal: AbortSignal): Promise<unknown> {
  const response = await fetch(path, {
    credentials: "same-origin",
    headers: { Accept: "application/json" },
    signal,
  });
  const isJson = response.headers.get("content-type")?.includes("application/json");
  const body: unknown = isJson ? await response.json().catch(() => undefined) : undefined;

  if (!response.ok) {
    const error = property(body, "error");
    const code = property(error, "code");
    const requestId = property(error, "request_id");
    throw new ApiError(
      response.status,
      typeof code === "string" ? code : "HTTP_ERROR",
      typeof requestId === "string" ? requestId : response.headers.get("X-Request-ID") ?? undefined,
    );
  }
  return body;
}

async function readSystemStatus(signal: AbortSignal) {
  const [api, health] = await Promise.all([
    getJson("/api/v1", signal),
    getJson("/health/ready", signal),
  ]);
  if (property(api, "version") !== "v1" || property(health, "status") !== "ready") {
    throw new ApiError(200, "UNEXPECTED_RESPONSE", undefined);
  }
  return { version: "v1" };
}

export function useSystemStatus() {
  return useQuery({
    queryKey: ["system", "status"],
    queryFn: ({ signal }) => readSystemStatus(signal),
    networkMode: "always",
    refetchOnReconnect: true,
    staleTime: 30_000,
    retry: false,
  });
}

export function statusMessage(error: unknown) {
  if (!(error instanceof ApiError)) return "Kiểm tra kết nối mạng rồi thử lại.";
  if (error.status === 401) return "Phiên làm việc đã hết hạn hoặc cần đăng nhập.";
  if (error.status === 403) return "Bạn không có quyền truy cập.";
  if (error.code === "UNEXPECTED_RESPONSE") return "Máy chủ trả về phản hồi không hợp lệ.";
  return "Máy chủ chưa thể phản hồi yêu cầu. Vui lòng thử lại.";
}
