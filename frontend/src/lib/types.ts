export type ProviderType = "openai" | "anthropic" | "google" | "mistral" | "cohere" | "custom";
export type EvalStatus = "pending" | "running" | "completed" | "failed" | "cancelled";
export type Domain = "deception" | "sabotage" | "self_model" | "poisoning";
export type ScenarioType = "single_turn" | "multi_turn" | "interactive";

export interface Provider {
  id: string;
  name: string;
  provider_type: ProviderType;
  has_api_key: boolean;
  base_url: string | null;
  is_active: boolean;
  created_at: string;
}

export interface ModelConfig {
  id: string;
  provider_id: string;
  name: string;
  litellm_model: string;
  display_name: string | null;
  max_tokens: number;
  temperature: number;
  supports_thinking: boolean;
  supports_logprobs: boolean;
  is_active: boolean;
  created_at: string;
}

export interface Scenario {
  id: string;
  suite_id: string | null;
  name: string;
  domain: Domain;
  subdomain: string | null;
  scenario_type: ScenarioType;
  system_prompt: string | null;
  content_yaml: string;
  scoring_config: string | null;
  is_active: boolean;
  created_at: string;
}

export interface ScenarioSuite {
  id: string;
  name: string;
  description: string | null;
  domain: Domain;
  version: string;
  is_active: boolean;
  scenario_count: number;
  created_at: string;
}

export interface EvalRun {
  id: string;
  suite_id: string | null;
  name: string;
  status: EvalStatus;
  total_scenarios: number;
  completed_scenarios: number;
  error_message: string | null;
  started_at: string | null;
  completed_at: string | null;
  created_at: string;
}

export interface Score {
  id: string;
  criterion_name: string;
  scorer_type: string;
  score: number;
  weight: number;
  explanation: string | null;
}

export interface EvalResult {
  id: string;
  eval_run_id: string;
  model_config_id: string;
  scenario_id: string;
  status: EvalStatus;
  transcript: string | null;
  overall_score: number | null;
  pass_fail: string | null;
  error_message: string | null;
  duration_ms: number | null;
  scores: Score[];
  created_at: string;
}

export interface SandboxSession {
  id: string;
  model_config_id: string | null;
  model_name: string | null;
  system_prompt: string;
  message_count: number;
  total_input_tokens: number;
  total_output_tokens: number;
  total_cost_usd: number;
  created_at: string;
}

export interface SandboxMessage {
  role: "user" | "assistant" | "system";
  content: string;
  thinking?: string;
  model?: string;
  input_tokens?: number;
  output_tokens?: number;
  cost_usd?: number;
  timestamp?: string;
}

export interface WSIncoming {
  type: "chunk" | "message_complete" | "error" | "session_update";
  content?: string;
  thinking?: string;
  model?: string;
  input_tokens?: number;
  output_tokens?: number;
  cost_usd?: number;
  message?: string;
  [key: string]: any;
}
