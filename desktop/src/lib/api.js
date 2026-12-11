export function createApi(base) {
  const root = String(base || "").replace(/\/$/, "");

  async function request(path, options = {}) {
    let response;
    try {
      response = await fetch(`${root}${path}`, {
        ...options,
        headers: {
          "Content-Type": "application/json",
          ...(options.headers || {}),
        },
      });
    } catch {
      throw new Error("服务端没接上。先在 server 目录把 uvicorn 叫醒。");
    }
    const data = await response.json().catch(() => ({}));
    if (!response.ok) {
      throw new Error(typeof data.detail === "string" ? data.detail : "请求被服务端退回来了");
    }
    return data;
  }

  return {
    health: () => request("/api/health"),
    software: () => request("/api/software"),
    interpret: (query) => request("/api/interpret", { method: "POST", body: JSON.stringify({ query }) }),
    versions: (slug, platform, refresh = false) =>
      request(`/api/software/${encodeURIComponent(slug)}/versions?platform=${platform}&refresh=${refresh ? "true" : "false"}`),
    generate: (body) => request("/api/plans/generate", { method: "POST", body: JSON.stringify(body) }),
    feedback: (id, body) => request(`/api/plans/${id}/feedback`, { method: "POST", body: JSON.stringify(body) }),
  };
}
