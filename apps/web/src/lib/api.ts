const API_BASE_URL =
  (import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000")
  .replace(/\/$/, "");

const TOKEN_KEY = "dataflow_access_token";

export interface LoginRequest {
  email:    string;
  password: string;
}

export interface RegisterRequest {
  username: string;
  email:    string;
  password: string;
}

export interface UserResponse {
  id: string;
  username: string;
  email: string;
}

export interface UpdateUserRequest {
  username?: string;
  email?: string;
  password?: string;
}

export interface TokenResponse {
  access_token:  string;
  token_type:    string;
}

export interface DatasetDefinition {
  name:   string;
  source: string;
}

export interface OperationDefinition {
  id:         string;
  type:       string;
  parameters: Record<string, unknown>;
}

export interface OperationEdge {
  source: string;
  target: string;
}

export interface AnalysisDefinition {
  name:       string;
  dataset:    DatasetDefinition;
  operations: OperationDefinition[];
  edges:      OperationEdge[];
}

export interface SavedAnalysis {
  id:         string;
  dataset_id:  string;
  name:       string;
  dataset:    DatasetDefinition;
  definition: AnalysisDefinition;
  created_at:  string;
  updated_at:  string;
}

export interface AnalysisListItem {
  id:         string;
  dataset_id:  string;
  name:       string;
  dataset:    DatasetDefinition;
  created_at:  string;
  updated_at:  string;
}

export interface DatasetPreview {
  id?: string;
  name: string;
  filename?: string;
  format?: string;
  source?: string;
  size_bytes?: number | null;
  columns: Array<{ name: string; dtype: string }>;
  rows: Array<Record<string, unknown>>;
  preview_row_count: number;
}

export interface DatasetFile {
  id: string;
  name: string;
  filename: string;
  format: string;
  source: string;
  size_bytes?: number | null;
}

export interface AnalysisExecutionResponse {
  id: string;
  analysis_id: string;
  status: string;
  error?: string | null;
}

export class ApiError extends Error {
  readonly status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

export function getAccessToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem(TOKEN_KEY);
}

export function setAccessToken(token: string): void {
  if (typeof window === "undefined") return;
  localStorage.setItem(TOKEN_KEY, token);
}

export function clearAccessToken(): void {
  if (typeof window === "undefined") return;
  localStorage.removeItem(TOKEN_KEY);
}

export async function apiRequest<T>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  const token = getAccessToken();
  const headers = new Headers(options.headers ?? {});

  if (!headers.has("Content-Type") && !(options.body instanceof FormData)) {
    headers.set("Content-Type", "application/json");
  }

  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...options,
    headers,
  });

  if (response.status === 401) {
    const hadToken = Boolean(token);
    clearAccessToken();
    if (hadToken && typeof window !== "undefined") {
      window.dispatchEvent(new Event("dataflow:unauthorized"));
    }
  }

  if (!response.ok) {
    const body = await response.json().catch(() => null);

    const message =
      typeof body?.detail === "string"
        ? body.detail
        : `API request failed (${response.status})`;

    throw new ApiError(message, response.status);
  }

  if (response.status === 204 || response.headers.get("content-length") === "0") {
    return undefined as T;
  }

  if (response.headers.get("content-type")?.includes("application/json")) {
    return response.json() as Promise<T>;
  }

  return response.blob() as Promise<T>;
}

export const api = {
  register(data: RegisterRequest) {
    return apiRequest<UserResponse>("/auth/register", {
      method: "POST",
      body: JSON.stringify(data),
    });
  },

  async login(data: LoginRequest) {
    const result = await apiRequest<TokenResponse>(
      "/auth/login",
      {
        method: "POST",
        body: JSON.stringify(data),
      },
    );

    setAccessToken(result.access_token);
    
    return result;
  },

  logout() {
    clearAccessToken();
  },

  getCurrentUser() {
    return apiRequest<UserResponse>("/users/me");
  },

  updateCurrentUser(data: UpdateUserRequest) {
    return apiRequest<UserResponse>("/users/me", {
      method: "PATCH",
      body: JSON.stringify(data),
    });
  },

  deleteCurrentUser() {
    return apiRequest<void>("/users/me", { method: "DELETE" });
  },

  listAnalyses() {
    return apiRequest<AnalysisListItem[]>("/analyses");
  },

  getAnalysis(id: string) {
    return apiRequest<SavedAnalysis>(`/analyses/${encodeURIComponent(id)}`);
  },

  createAnalysis(definition: AnalysisDefinition) {
    return apiRequest<SavedAnalysis>(
      "/analyses",
      {
        method: "POST",
        body: JSON.stringify(definition),
      },
    );
  },

  updateAnalysis(id: string, definition: AnalysisDefinition) {
    return apiRequest<SavedAnalysis>(
      `/analyses/${encodeURIComponent(id)}`,
      {
        method: "PUT",
        body: JSON.stringify(definition),
      },
    );
  },

  uploadDataset(file: File) {
    return apiRequest<DatasetPreview>("/datasets/upload", {
      method: "POST",
      headers: { "X-Filename": encodeURIComponent(file.name), "Content-Type": "application/octet-stream" },
      body: file,
    });
  },

  previewDataset(source: string) {
    return apiRequest<DatasetPreview>("/datasets/preview", {
      method: "POST",
      body: JSON.stringify({ source }),
    });
  },

  listDatasets() {
    return apiRequest<DatasetFile[]>("/datasets");
  },

  getDataset(id: string) {
    return apiRequest<DatasetFile>(`/datasets/${encodeURIComponent(id)}`);
  },

  downloadDataset(id: string) {
    return apiRequest<Blob>(`/datasets/${encodeURIComponent(id)}/download`, {
      headers: { Accept: "application/octet-stream" },
    });
  },

  deleteDataset(id: string) {
    return apiRequest<void>(`/datasets/${encodeURIComponent(id)}`, {
      method: "DELETE",
    });
  },

  executeAnalysis(definition: AnalysisDefinition) {
    return apiRequest<AnalysisExecutionResponse>(
      "/executions",
      {
        method: "POST",
        body: JSON.stringify({ analysis: definition }),
      },
    );
  }
};