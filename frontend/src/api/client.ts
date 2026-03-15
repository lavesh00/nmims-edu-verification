const API_BASE = import.meta.env.VITE_API_URL || "http://localhost:8000/api";

class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
    this.name = "ApiError";
  }
}

async function request<T = any>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const token = localStorage.getItem("authToken");
  const headers: Record<string, string> = {
    ...(options.headers as Record<string, string>),
    "ngrok-skip-browser-warning": "true",
  };

  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  // Don't set Content-Type for FormData (browser sets it with boundary)
  if (!(options.body instanceof FormData)) {
    headers["Content-Type"] = "application/json";
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  if (!res.ok) {
    let message = res.statusText;
    try {
      const err = await res.json();
      message = err.detail || err.message || message;
    } catch {
      // ignore parse error
    }
    throw new ApiError(message, res.status);
  }

  // Handle empty responses
  const text = await res.text();
  if (!text) return {} as T;
  return JSON.parse(text);
}

export const api = {
  get: <T = any>(path: string) => request<T>(path, { method: "GET" }),

  post: <T = any>(path: string, body?: any) =>
    request<T>(path, {
      method: "POST",
      body: body instanceof FormData ? body : JSON.stringify(body),
    }),

  patch: <T = any>(path: string, body?: any) =>
    request<T>(path, {
      method: "PATCH",
      body: body instanceof FormData ? body : JSON.stringify(body),
    }),

  delete: <T = any>(path: string) => request<T>(path, { method: "DELETE" }),

  upload: <T = any>(path: string, formData: FormData) =>
    request<T>(path, { method: "POST", body: formData }),

  downloadUrl: (path: string) => {
    const token = localStorage.getItem("authToken");
    return `${API_BASE}${path}${token ? `?token=${token}` : ""}`;
  },
};

export { ApiError };
export default api;
