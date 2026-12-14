import type {
  CreateTaskPayload,
  ProvidersResponse,
  TaskDetail,
  TaskSummary,
} from "./types";

const API_BASE = "/api";

async function requestJson<T>(url: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${url}`, {
    headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
    ...init,
  });
  if (!response.ok) {
    let detail = `Request failed with status ${response.status}`;
    try {
      const payload = await response.json();
      if (payload?.detail) detail = String(payload.detail);
    } catch {
      // keep default error message
    }
    throw new Error(detail);
  }
  if (response.status === 204) {
    return undefined as T;
  }
  return (await response.json()) as T;
}

export function fetchProviders(): Promise<ProvidersResponse> {
  return requestJson<ProvidersResponse>("/providers");
}

export function fetchTasks(search?: string, status?: string): Promise<TaskSummary[]> {
  const params = new URLSearchParams();
  if (search?.trim()) params.set("search", search.trim());
  if (status && status !== "all") params.set("status", status);
  const qs = params.toString();
  return requestJson<TaskSummary[]>(`/tasks${qs ? `?${qs}` : ""}`);
}

export function fetchTaskDetail(taskId: string): Promise<TaskDetail> {
  return requestJson<TaskDetail>(`/tasks/${encodeURIComponent(taskId)}`);
}

export function createTask(payload: CreateTaskPayload): Promise<TaskDetail> {
  return requestJson<TaskDetail>("/tasks", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function cancelTask(taskId: string): Promise<{ status: string; message: string }> {
  return requestJson(`/tasks/${encodeURIComponent(taskId)}/cancel`, {
    method: "POST",
  });
}

export function deleteTask(taskId: string): Promise<void> {
  return requestJson<void>(`/tasks/${encodeURIComponent(taskId)}`, {
    method: "DELETE",
  });
}

export interface StreamHandlers {
  onEvent: (eventType: string, data: Record<string, unknown>) => void;
  onError?: () => void;
}

export function subscribeTaskEvents(taskId: string, handlers: StreamHandlers): () => void {
  const source = new EventSource(`${API_BASE}/tasks/${encodeURIComponent(taskId)}/events`);
  const eventTypes = [
    "snapshot",
    "task_status",
    "agent_started",
    "plan_created",
    "subtask_updated",
    "subtask_added",
    "memory_updated",
    "activity_logged",
    "review_completed",
    "task_finished",
  ];

  for (const type of eventTypes) {
    source.addEventListener(type, (evt) => {
      try {
        const parsed = JSON.parse((evt as MessageEvent).data) as Record<string, unknown>;
        handlers.onEvent(type, parsed);
        if (type === "task_finished") {
          source.close();
        }
      } catch {
        // ignore malformed frame
      }
    });
  }

  source.onerror = () => {
    handlers.onError?.();
    source.close();
  };

  return () => source.close();
}
