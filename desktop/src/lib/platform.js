export function detectPlatform() {
  const native = window.zhuanglema?.platform;
  if (native === "win32") return "windows";
  if (native === "darwin") return "macos";
  if (native === "linux") return "linux";
  const ua = navigator.userAgent.toLowerCase();
  if (ua.includes("windows")) return "windows";
  if (ua.includes("mac")) return "macos";
  return "linux";
}

export const PLATFORM_LABEL = {
  windows: "Windows",
  macos: "macOS",
  linux: "Linux",
};

export const CATEGORY_LABEL = {
  database: "数据库",
  runtime: "运行时",
  tool: "工具",
  editor: "编辑器",
};

export const SOURCE_LABEL = {
  nodejs_dist: "Node 官方",
  endoflife: "版本日历",
  go_dl: "Go 官方",
  maven: "Maven 仓库",
  adoptium: "Adoptium",
  vscode: "VS Code",
  jetbrains: "JetBrains",
  github: "GitHub",
  npm: "npm",
  pypi: "PyPI",
  ai: "AI 补位",
};
