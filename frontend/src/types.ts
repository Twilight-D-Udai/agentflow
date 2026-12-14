export type ProviderId = "anthropic" | "ollama" | "demo";
export type TaskStatus = "queued" | "running" | "completed" | "failed" | "cancelled";
export type AgentRole =
  | "planner"
  | "researcher"
  | "analyst"
  | "builder"
  | "reviewer"
  | "synthesizer"
  | "system";

export interface CodeArtifactItem {
  filename: string;
  language: string;
  purpose: string;
  code: string;
  run_instructions?: string;
}

export interface CodeBundleItem {
  step_index: number;
  subtask_title: string;
  summary: string;
  files: CodeArtifactItem[];
  setup_commands?: string[];
  verification_notes?: string[];
}

export interface ProviderInfo {
  id: ProviderId;
  name: string;
  configured: boolean;
  default_model: string;
  available_models: string[];
  notes: string;
}

export interface ProvidersResponse {
  default_provider: ProviderId;
  providers: ProviderInfo[];
}

export interface SubtaskItem {
  id: string;
  step_index: number;
  title: string;
  description: string;
  assigned_agent: string;
  status: "pending" | "in_progress" | "completed" | "failed";
  depends_on: number[];
  output: string | null;
  started_at?: string | null;
  completed_at?: string | null;
}

export interface AgentActivityItem {
  id: number;
  agent_role: AgentRole | string;
  action: string;
  message: string;
  metadata_json: Record<string, unknown>;
  created_at: string;
}

export interface SharedMemoryItem {
  id: number;
  memory_key: string;
  author_agent: string;
  value_json: unknown;
  updated_at: string;
}

export interface TaskSummary {
  id: string;
  title: string;
  prompt: string;
  status: TaskStatus;
  provider: ProviderId | string;
  model: string;
  current_agent: string | null;
  max_revisions: number;
  revision_count: number;
  quality_score: number | null;
  created_at: string;
  started_at: string | null;
  completed_at: string | null;
}

export interface TaskDetail extends TaskSummary {
  final_response: string | null;
  error_message: string | null;
  subtasks: SubtaskItem[];
  activities: AgentActivityItem[];
  memories: SharedMemoryItem[];
}

export interface CreateTaskPayload {
  prompt: string;
  title?: string;
  provider: ProviderId;
  model?: string;
  max_revisions: number;
  api_key?: string;
  ollama_base_url?: string;
}
