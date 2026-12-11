const { spawn } = require("child_process");
const fs = require("fs");
const os = require("os");
const path = require("path");

let current = null;

function emitLines(onLog, stream, chunk) {
  const text = Buffer.isBuffer(chunk) ? chunk.toString("utf8") : String(chunk);
  for (const line of text.split(/\r?\n/)) {
    if (line.trim()) onLog({ stream, line });
  }
}

function psLiteral(value) {
  return `'${String(value).replace(/'/g, "''")}'`;
}

function shQuote(value) {
  return `'${String(value).replace(/'/g, `'\\''`)}'`;
}

function tailFile(logFile, onLog) {
  let position = 0;
  return setInterval(() => {
    try {
      if (!fs.existsSync(logFile)) return;
      const size = fs.statSync(logFile).size;
      if (size < position) position = 0;
      if (size === position) return;
      const fd = fs.openSync(logFile, "r");
      const buffer = Buffer.alloc(size - position);
      fs.readSync(fd, buffer, 0, buffer.length, position);
      fs.closeSync(fd);
      position = size;
      emitLines(onLog, "stdout", buffer);
    } catch (error) {
      onLog({ stream: "system", line: `读日志失败：${error.message}` });
    }
  }, 400);
}

function startInstall({ script, shell, elevated, onLog, onExit }) {
  if (current) throw new Error("已经有一个安装在跑");
  if (typeof script !== "string" || !script.trim()) throw new Error("没有可执行的脚本");
  if (script.length > 150000) throw new Error("脚本太长了，装装搬不动");
  if (shell !== "powershell" && shell !== "bash") throw new Error("不认识的脚本类型");

  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "zhuanglema-"));
  let child;
  let timer = null;
  let settled = false;

  const finish = (code) => {
    if (settled) return;
    settled = true;
    if (timer) clearInterval(timer);
    if (current && current.child === child) current = null;
    onExit({ code: code == null ? 1 : code });
  };

  if (shell === "powershell") {
    const file = path.join(dir, "install.ps1");
    const body = [
      "[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new()",
      "$OutputEncoding = [System.Text.UTF8Encoding]::new()",
      script.replace(/^\uFEFF/, ""),
    ].join("\r\n");
    fs.writeFileSync(file, `\uFEFF${body}`, "utf8");
    if (elevated) {
      const logFile = path.join(dir, "install.log");
      const logged = path.join(dir, "run-logged.ps1");
      const launcher = path.join(dir, "elevate.ps1");
      fs.writeFileSync(
        logged,
        `\uFEFF$ErrorActionPreference = 'Continue'\r\n$log = ${psLiteral(logFile)}\r\n& ${psLiteral(file)} *>&1 | ForEach-Object { Add-Content -LiteralPath $log -Value ([string]$_) -Encoding utf8 }\r\nif ($null -ne $LASTEXITCODE) { exit $LASTEXITCODE }\r\n`,
        "utf8",
      );
      fs.writeFileSync(
        launcher,
        `\uFEFF$ErrorActionPreference = 'Stop'\r\nStart-Process -FilePath "$env:SystemRoot\\System32\\WindowsPowerShell\\v1.0\\powershell.exe" -Verb RunAs -Wait -ArgumentList @('-NoProfile','-ExecutionPolicy','Bypass','-File',${psLiteral(logged)})\r\n`,
        "utf8",
      );
      onLog({ stream: "system", line: "要弹出权限确认了，点同意之后日志才会跟上" });
      child = spawn("powershell.exe", ["-NoProfile", "-ExecutionPolicy", "Bypass", "-File", launcher], {
        cwd: dir,
        windowsHide: true,
      });
      timer = tailFile(logFile, onLog);
    } else {
      child = spawn("powershell.exe", ["-NoProfile", "-ExecutionPolicy", "Bypass", "-File", file], {
        cwd: dir,
        windowsHide: true,
      });
    }
  } else {
    const file = path.join(dir, "install.sh");
    fs.writeFileSync(file, script.replace(/\r\n/g, "\n"), { encoding: "utf8", mode: 0o755 });
    if (elevated && process.platform === "darwin") {
      const logFile = path.join(dir, "install.log");
      const cmd = `bash ${shQuote(file)} > ${shQuote(logFile)} 2>&1`;
      onLog({ stream: "system", line: "要弹出管理员确认了" });
      child = spawn("osascript", ["-e", `do shell script ${JSON.stringify(cmd)} with administrator privileges`], { cwd: dir });
      timer = tailFile(logFile, onLog);
    } else if (elevated && process.platform === "linux") {
      onLog({ stream: "system", line: "通过 pkexec 申请管理员权限" });
      child = spawn("pkexec", ["bash", file], { cwd: dir });
    } else {
      child = spawn("bash", [file], { cwd: dir });
    }
  }

  if (child.stdout) child.stdout.on("data", (chunk) => emitLines(onLog, "stdout", chunk));
  if (child.stderr) child.stderr.on("data", (chunk) => emitLines(onLog, "stderr", chunk));
  child.on("error", (error) => {
    onLog({ stream: "system", line: error.message });
    finish(1);
  });
  child.on("exit", (code) => finish(code));

  current = { child, dir, timer, elevated: Boolean(elevated), onLog };
  onLog({ stream: "system", line: "装装开始动手" });
}

function cancelInstall() {
  if (!current) return false;
  const { child, elevated, onLog } = current;
  onLog({ stream: "system", line: elevated ? "已要求停下。如果权限窗口还开着，请手动关掉" : "已要求停下" });
  if (process.platform === "win32" && child.pid) {
    spawn("taskkill", ["/pid", String(child.pid), "/t", "/f"], { windowsHide: true });
  } else {
    child.kill("SIGTERM");
  }
  return true;
}

module.exports = { startInstall, cancelInstall };
