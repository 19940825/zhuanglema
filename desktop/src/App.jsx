import { useEffect, useMemo, useRef, useState } from "react";
import { RefreshCw, Settings, Square } from "lucide-react";
import { Badge } from "./components/ui/badge";
import { Button } from "./components/ui/button";
import { DialogContent, DialogRoot } from "./components/ui/dialog";
import { Input } from "./components/ui/input";
import { Textarea } from "./components/ui/textarea";
import { MarkdownView } from "./components/MarkdownView";
import { Mascot } from "./components/Mascot";
import { createApi } from "./lib/api";
import { CATEGORY_LABEL, PLATFORM_LABEL, SOURCE_LABEL, detectPlatform } from "./lib/platform";
import { copyText } from "./lib/utils";

const API_KEY = "zhuanglema-api";

export default function App() {
  const hostPlatform = useMemo(() => detectPlatform(), []);
  const [apiBase, setApiBase] = useState(() => localStorage.getItem(API_KEY) || "http://127.0.0.1:8000");
  const [draftApi, setDraftApi] = useState(apiBase);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [health, setHealth] = useState("unknown");
  const [presets, setPresets] = useState([]);
  const [query, setQuery] = useState("");
  const [software, setSoftware] = useState(null);
  const [platform, setPlatform] = useState(hostPlatform);
  const [versions, setVersions] = useState([]);
  const [version, setVersion] = useState("");
  const [versionSource, setVersionSource] = useState("");
  const [plan, setPlan] = useState(null);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [logs, setLogs] = useState([]);
  const [running, setRunning] = useState(false);
  const [exitCode, setExitCode] = useState(null);
  const [elevated, setElevated] = useState(false);
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [feedback, setFeedback] = useState("");
  const [feedbackSent, setFeedbackSent] = useState("");
  const [copiedScript, setCopiedScript] = useState(false);
  const [showBurst, setShowBurst] = useState(false);
  const refreshRef = useRef(false);
  const [nonce, setNonce] = useState(0);
  const logRef = useRef(null);

  useEffect(() => {
    const api = createApi(apiBase);
    let stop = false;
    api.health().then(() => !stop && setHealth("ok")).catch(() => !stop && setHealth("down"));
    api.software().then((rows) => !stop && setPresets(rows.filter((row) => row.preset))).catch(() => {});
    return () => {
      stop = true;
    };
  }, [apiBase]);

  useEffect(() => {
    if (!window.zhuanglema) return undefined;
    const offLog = window.zhuanglema.onLog((line) => setLogs((prev) => [...prev, line].slice(-400)));
    const offExit = window.zhuanglema.onExit((info) => {
      setRunning(false);
      setExitCode(info.code);
      setLogs((prev) => [...prev, { stream: "system", line: `装装收工，退出码 ${info.code}` }]);
    });
    return () => {
      offLog();
      offExit();
    };
  }, []);

  useEffect(() => {
    if (logRef.current) logRef.current.scrollTop = logRef.current.scrollHeight;
  }, [logs]);

  useEffect(() => {
    if (!software) return undefined;
    const refresh = refreshRef.current;
    refreshRef.current = false;
    let ignore = false;
    setBusy("versions");
    setError("");
    createApi(apiBase)
      .versions(software.slug, platform, refresh)
      .then((data) => {
        if (ignore) return;
        const rows = data.versions || [];
        setVersions(rows);
        setVersionSource(data.source || "");
        setVersion((current) => (rows.some((item) => item.version === current) ? current : (rows.find((item) => item.recommended) || rows[0])?.version || ""));
        setPlan(null);
        setFeedbackSent("");
        setLogs([]);
        setExitCode(null);
      })
      .catch((err) => {
        if (!ignore) setError(err.message);
      })
      .finally(() => {
        if (!ignore) setBusy("");
      });
    return () => {
      ignore = true;
    };
  }, [software, platform, apiBase, nonce]);

  async function onSearch(event) {
    event.preventDefault();
    const text = query.trim();
    if (!text) return;
    setBusy("interpret");
    setError("");
    try {
      const data = await createApi(apiBase).interpret(text);
      setSoftware(data.software);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy("");
    }
  }

  async function onGenerate() {
    if (!software || !version) return;
    setBusy("plan");
    setError("");
    setShowBurst(false);
    try {
      const data = await createApi(apiBase).generate({ slug: software.slug, version, platform });
      setPlan(data);
      setFeedback("");
      setFeedbackSent("");
      setShowBurst(true);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy("");
    }
  }

  async function onInstall() {
    setConfirmOpen(false);
    setLogs([]);
    setExitCode(null);
    setRunning(true);
    const result = await window.zhuanglema.runInstall({
      script: plan.script,
      shell: plan.script_shell,
      elevated,
    });
    if (!result?.ok) {
      setRunning(false);
      setError(result?.error || "没能启动安装");
    }
  }

  async function sendFeedback(rating) {
    if (!plan) return;
    setBusy("feedback");
    try {
      await createApi(apiBase).feedback(plan.id, { rating, comment: feedback });
      setFeedbackSent(rating);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy("");
    }
  }

  const samePlatform = hostPlatform === platform;
  const desktop = Boolean(window.zhuanglema?.isDesktop);
  const canInstall = desktop && Boolean(plan?.script) && samePlatform && !running;

  let installHint = "一键安装会在这台电脑上真的跑起来";
  if (!desktop) installHint = "浏览器里只能抄脚本。一键安装请打开桌面 APP。";
  else if (!plan?.script) installHint = "这份是官方安装包，去链接里下，不代跑安装器。";
  else if (!samePlatform) installHint = `脚本是给 ${PLATFORM_LABEL[platform]} 的，这台电脑是 ${PLATFORM_LABEL[hostPlatform]}。`;

  return (
    <div className="mx-auto flex min-h-screen max-w-[1180px] flex-col gap-4 px-4 py-4">
      <header className="flex items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <Mascot className="h-[72px] w-[72px] drop-shadow-[4px_4px_0_#241c15]" />
          <div>
            <h1 className="font-display text-5xl leading-none">装了吗</h1>
            <p className="mt-1 text-sm font-bold text-ink/70">先认软件，再选版本，最后把安装这件事干完。</p>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <span className="stamp-in inline-block -rotate-6 rounded-2xl border-[3px] border-ink bg-tomato px-3 py-2 font-display text-2xl text-white shadow-stamp">
            今天你装了吗
          </span>
          <Badge variant={health === "ok" ? "mint" : "tomato"}>{health === "ok" ? "服务端醒着" : health === "down" ? "服务端睡了" : "在敲门"}</Badge>
          <Button variant="outline" size="icon" aria-label="设置" onClick={() => { setDraftApi(apiBase); setSettingsOpen(true); }}>
            <Settings className="h-5 w-5" />
          </Button>
        </div>
      </header>

      <main className="grid flex-1 gap-4 lg:grid-cols-[390px_minmax(0,1fr)]">
        <section className="flex flex-col gap-4 rounded-[28px] border-[3px] border-ink bg-card p-4 shadow-stampLg">
          <form onSubmit={onSearch} className="space-y-3">
            <div className="font-display text-3xl">想装啥</div>
            <Input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="我想装 MySQL，或者只写 Git" maxLength={200} />
            <Button type="submit" className="w-full" disabled={busy === "interpret" || !query.trim()}>
              {busy === "interpret" ? "装装正在听你说…" : "让装装去认"}
            </Button>
          </form>

          <div>
            <div className="mb-2 text-sm font-black">常备货架</div>
            <div className="flex flex-wrap gap-2">
              {presets.map((item) => (
                <button
                  key={item.slug}
                  type="button"
                  onClick={() => { setSoftware(item); setQuery(item.name); }}
                  className={`rounded-full border-[3px] border-ink px-3 py-1 text-sm font-black shadow-stamp ${software?.slug === item.slug ? "bg-banana" : "bg-white"}`}
                >
                  {item.name}
                </button>
              ))}
            </div>
          </div>

          {software && (
            <div className="space-y-3">
              <div className="flex flex-wrap items-center gap-2">
                <span className="font-display text-3xl">{software.name}</span>
                <Badge>{CATEGORY_LABEL[software.category] || "工具"}</Badge>
                <Badge variant={software.install_kind === "official_link" ? "tomato" : "mint"}>
                  {software.install_kind === "official_link" ? "官方包" : "脚本"}
                </Badge>
              </div>
              <div className="text-sm font-black">装到哪</div>
              <div className="grid grid-cols-3 gap-2">
                {Object.entries(PLATFORM_LABEL).map(([id, label]) => (
                  <button
                    key={id}
                    type="button"
                    onClick={() => setPlatform(id)}
                    className={`rounded-2xl border-[3px] border-ink px-2 py-2 text-sm font-black ${platform === id ? "bg-ink text-banana" : "bg-white"}`}
                  >
                    {label}
                    {id === hostPlatform ? " · 本机" : ""}
                  </button>
                ))}
              </div>
              <div className="flex items-center justify-between">
                <div className="text-sm font-black">哪个版本</div>
                <button
                  type="button"
                  className="inline-flex items-center gap-1 text-xs font-black"
                  onClick={() => { refreshRef.current = true; setNonce((value) => value + 1); }}
                >
                  <RefreshCw className="h-3.5 w-3.5" /> 重新翻货架
                </button>
              </div>
              {versionSource && <div className="text-xs font-bold text-ink/60">版本来自 {SOURCE_LABEL[versionSource] || versionSource}</div>}
              {busy === "versions" && <div className="text-sm font-bold">正在货架上翻版本…</div>}
              <div className="grid grid-cols-2 gap-2">
                {versions.map((item) => (
                  <button
                    key={item.version}
                    type="button"
                    onClick={() => { setVersion(item.version); setPlan(null); }}
                    className={`relative rounded-2xl border-[3px] border-ink px-3 py-3 text-left shadow-stamp ${version === item.version ? "bg-banana" : "bg-white"}`}
                  >
                    {item.recommended && <span className="absolute -top-2 right-2 rounded-md border-2 border-ink bg-tomato px-1.5 text-[10px] font-black text-white">推荐</span>}
                    <div className="font-mono text-sm font-bold">{item.version}</div>
                    <div className="text-xs">{item.label}</div>
                  </button>
                ))}
              </div>
              <Button className="w-full" variant="banana" disabled={!version || busy === "plan"} onClick={onGenerate}>
                {busy === "plan" ? "正在写安装小抄…" : "写出安装方案"}
              </Button>
            </div>
          )}

          {error && <div className="rounded-2xl border-[3px] border-ink bg-tomato px-3 py-2 text-sm font-bold text-white">装装手滑了：{error}</div>}
        </section>

        <section className="receipt relative flex min-h-[640px] flex-col rounded-[28px] border-[3px] border-ink p-5 shadow-stampLg">
          {showBurst && (
            <div className="pointer-events-none absolute inset-x-0 top-0">
              {["装", "了", "吗", "✓", "!"].map((bit, index) => (
                <span key={bit} className="burst-bit" style={{ left: `${14 + index * 16}%`, animationDelay: `${index * 70}ms` }}>{bit}</span>
              ))}
            </div>
          )}
          {!plan && (
            <div className="flex flex-1 flex-col items-center justify-center text-center">
              <Mascot className="mb-3 h-28 w-28" />
              <div className="font-display text-4xl">方案还在烤箱里</div>
              <p className="mt-2 max-w-sm text-sm font-bold text-ink/70">左边点一个软件，选上版本，安装小抄才会热乎乎地掉出来。</p>
            </div>
          )}
          {plan && (
            <div className="flex min-h-0 flex-1 flex-col gap-3">
              <div className="flex flex-wrap items-end justify-between gap-2">
                <div>
                  <div className="stamp-in inline-block -rotate-2 rounded-xl border-[3px] border-ink bg-mint px-2 py-1 text-sm font-black">新鲜出炉</div>
                  <h2 className="mt-2 font-display text-4xl leading-none">{plan.software.name} {plan.version}</h2>
                  <div className="mt-1 text-sm font-bold text-ink/70">{PLATFORM_LABEL[plan.platform]} · {plan.cached ? "货架上本来就有" : "刚刚写的"}</div>
                </div>
                <div className="flex flex-wrap gap-2">
                  <Button
                    variant="outline"
                    size="sm"
                    disabled={!plan.script}
                    onClick={async () => {
                      await copyText(plan.script || "");
                      setCopiedScript(true);
                      window.setTimeout(() => setCopiedScript(false), 1200);
                    }}
                  >
                    {copiedScript ? "脚本抄到了" : "抄走脚本"}
                  </Button>
                  <Button size="sm" disabled={!canInstall} onClick={() => setConfirmOpen(true)}>一键安装</Button>
                  {running && (
                    <Button size="sm" variant="outline" onClick={() => window.zhuanglema?.cancelInstall()}>
                      <Square className="h-4 w-4" /> 停下
                    </Button>
                  )}
                </div>
              </div>
              <p className="text-xs font-bold text-ink/70">{installHint}</p>
              {plan.warning && <div className="rounded-2xl border-[3px] border-ink bg-banana px-3 py-2 text-sm font-bold">{plan.warning}</div>}
              <div className="min-h-0 flex-1 overflow-auto pr-1">
                <MarkdownView markdown={plan.markdown} />
              </div>
              <label className="flex items-center gap-2 text-sm font-bold">
                <input type="checkbox" checked={elevated} onChange={(event) => setElevated(event.target.checked)} />
                需要管理员权限时再勾上，装装会去敲门
              </label>
              {(running || logs.length > 0) && (
                <div ref={logRef} className="max-h-40 overflow-auto rounded-2xl border-[3px] border-ink bg-ink p-3 font-mono text-xs leading-5 text-banana">
                  <div className="mb-1 font-sans text-sm font-black text-white">安装现场 {exitCode == null ? "" : `· 退出码 ${exitCode}`}</div>
                  {logs.map((line, index) => (
                    <div key={`${index}-${line.line}`} className={line.stream === "stderr" ? "text-[#ffb4a8]" : ""}>
                      {line.line}
                    </div>
                  ))}
                </div>
              )}
              <div className="rounded-2xl border-[3px] border-dashed border-ink p-3">
                <div className="mb-2 text-sm font-black">这方案怎么样</div>
                <div className="mb-2 flex gap-2">
                  <Button size="sm" variant={feedbackSent === "valid" ? "mint" : "outline"} onClick={() => sendFeedback("valid")}>这方案能打</Button>
                  <Button size="sm" variant={feedbackSent === "invalid" ? "default" : "outline"} onClick={() => sendFeedback("invalid")}>这方案翻车了</Button>
                </div>
                <Textarea value={feedback} onChange={(event) => setFeedback(event.target.value)} placeholder="想补充就写两句，比如端口被占了" />
                {feedbackSent && <div className="mt-2 text-xs font-bold">收到，已经送到后厨。</div>}
              </div>
            </div>
          )}
        </section>
      </main>

      <DialogRoot open={confirmOpen} onOpenChange={setConfirmOpen}>
        <DialogContent title="真的要装？">
          <p className="mb-4 text-sm font-bold leading-6">
            这段脚本会在这台电脑上执行。装装只负责跑，不负责背锅。看过脚本再点头。
          </p>
          <div className="flex justify-end gap-2">
            <Button variant="outline" onClick={() => setConfirmOpen(false)}>再看看</Button>
            <Button onClick={onInstall}>跑起来</Button>
          </div>
        </DialogContent>
      </DialogRoot>

      <DialogRoot open={settingsOpen} onOpenChange={setSettingsOpen}>
        <DialogContent title="服务端地址">
          <p className="mb-3 text-sm font-bold">默认就是本机 8000 端口。后厨换地方了再改。</p>
          <Input value={draftApi} onChange={(event) => setDraftApi(event.target.value)} />
          <div className="mt-4 flex justify-end">
            <Button
              onClick={() => {
                const next = draftApi.trim().replace(/\/$/, "") || "http://127.0.0.1:8000";
                localStorage.setItem(API_KEY, next);
                setApiBase(next);
                setSettingsOpen(false);
              }}
            >
              记下来
            </Button>
          </div>
        </DialogContent>
      </DialogRoot>
    </div>
  );
}
