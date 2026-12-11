import { useEffect, useState } from "react";
import { Badge, Button, DialogContent, DialogRoot, Input, Textarea } from "./components/ui";
import { MarkdownView } from "./components/MarkdownView";
import { api, getToken, setToken } from "./lib/api";

const TABS = [
  { id: "plans", label: "方案货架" },
  { id: "feedback", label: "翻车本" },
  { id: "stats", label: "人气榜" },
];

export default function App() {
  const [token, setTokenState] = useState(getToken());
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [tab, setTab] = useState("plans");

  if (!token) {
    return (
      <main className="mx-auto flex min-h-screen max-w-md flex-col justify-center px-4">
        <div className="rounded-[28px] border-[3px] border-ink bg-card p-6 shadow-stampLg">
          <div className="mb-2 inline-block -rotate-3 rounded-xl border-[3px] border-ink bg-tomato px-3 py-1 font-display text-2xl text-white">后厨重地</div>
          <h1 className="font-display text-5xl">装了吗</h1>
          <p className="mb-4 mt-1 text-sm font-bold">管理员口令对上了才能翻方案、处理翻车反馈。</p>
          <form
            className="space-y-3"
            onSubmit={async (event) => {
              event.preventDefault();
              setError("");
              try {
                const data = await api("/api/admin/login", { method: "POST", body: JSON.stringify({ password }) });
                setToken(data.token);
                setTokenState(data.token);
              } catch (err) {
                setError(err.message);
              }
            }}
          >
            <Input type="password" value={password} onChange={(event) => setPassword(event.target.value)} placeholder="口令" />
            <Button type="submit" className="w-full">我是管理员（大概）</Button>
            {error && <div className="text-sm font-bold text-tomato">{error}</div>}
          </form>
        </div>
      </main>
    );
  }

  return (
    <main className="mx-auto max-w-6xl px-4 py-5">
      <header className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="font-display text-5xl leading-none">后厨</div>
          <div className="text-sm font-bold">今天你装了吗 · 管理员值班表</div>
        </div>
        <Button variant="outline" onClick={() => { setToken(""); setTokenState(""); }}>下班</Button>
      </header>
      <div className="mb-4 flex gap-2">
        {TABS.map((item) => (
          <button key={item.id} type="button" onClick={() => setTab(item.id)} className={`rounded-full border-[3px] border-ink px-4 py-2 font-black shadow-stamp ${tab === item.id ? "bg-ink text-banana" : "bg-card"}`}>
            {item.label}
          </button>
        ))}
      </div>
      {tab === "plans" && <Plans onAuth={() => { setToken(""); setTokenState(""); }} />}
      {tab === "feedback" && <FeedbackBoard />}
      {tab === "stats" && <StatsBoard />}
    </main>
  );
}

function Plans({ onAuth }) {
  const [q, setQ] = useState("");
  const [data, setData] = useState({ total: 0, items: [] });
  const [error, setError] = useState("");
  const [current, setCurrent] = useState(null);
  const [markdown, setMarkdown] = useState("");
  const [preview, setPreview] = useState(false);
  const [busy, setBusy] = useState("");

  async function load(keyword = q) {
    try {
      setData(await api(`/api/admin/plans?q=${encodeURIComponent(keyword)}`));
      setError("");
    } catch (err) {
      if (err.status === 401) onAuth();
      setError(err.message);
    }
  }

  useEffect(() => { load(""); }, []);

  return (
    <section className="rounded-[28px] border-[3px] border-ink bg-card p-4 shadow-stamp">
      <form className="mb-3 flex gap-2" onSubmit={(event) => { event.preventDefault(); load(q); }}>
        <Input value={q} onChange={(event) => setQ(event.target.value)} placeholder="搜软件、版本、平台" />
        <Button type="submit" variant="banana">搜</Button>
      </form>
      {error && <div className="mb-2 text-sm font-bold text-tomato">{error}</div>}
      <div className="mb-2 text-sm font-bold">一共 {data.total} 份方案</div>
      <div className="overflow-auto">
        <table className="w-full border-separate border-spacing-y-2 text-left text-sm">
          <thead>
            <tr className="text-xs font-black">
              <th>软件</th><th>版本</th><th>平台</th><th>更新</th><th></th>
            </tr>
          </thead>
          <tbody>
            {data.items.map((item) => (
              <tr key={item.id} className="bg-white">
                <td className="rounded-l-xl border-y-[3px] border-l-[3px] border-ink px-3 py-2 font-black">{item.software_name}</td>
                <td className="border-y-[3px] border-ink px-3 py-2 font-mono">{item.version}</td>
                <td className="border-y-[3px] border-ink px-3 py-2">{item.platform}</td>
                <td className="border-y-[3px] border-ink px-3 py-2">{item.updated_at?.slice(0, 16).replace("T", " ")}</td>
                <td className="rounded-r-xl border-y-[3px] border-r-[3px] border-ink px-3 py-2">
                  <Button size="sm" variant="outline" onClick={() => { setCurrent(item); setMarkdown(item.markdown); setPreview(false); }}>打开</Button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {data.items.length === 0 && <div className="py-8 text-center font-bold">货架还是空的，等用户来装。</div>}
      </div>
      <DialogRoot open={Boolean(current)} onOpenChange={(open) => !open && setCurrent(null)}>
        {current && (
          <DialogContent title={`${current.software_name} ${current.version}`}>
            <div className="mb-3 flex flex-wrap gap-2">
              <Badge>{current.platform}</Badge>
              <Badge tone="mint">{current.script_shell}</Badge>
              <Button size="sm" variant="outline" onClick={() => setPreview((value) => !value)}>{preview ? "改原文" : "看渲染"}</Button>
              <Button size="sm" variant="banana" disabled={busy === "save"} onClick={async () => {
                setBusy("save");
                try {
                  const saved = await api(`/api/admin/plans/${current.id}`, { method: "PUT", body: JSON.stringify({ markdown }) });
                  setMarkdown(saved.markdown);
                  await load();
                } catch (err) { setError(err.message); } finally { setBusy(""); }
              }}>保存</Button>
              <Button size="sm" disabled={busy === "regen"} onClick={async () => {
                setBusy("regen");
                try {
                  const saved = await api(`/api/admin/plans/${current.id}/regenerate`, { method: "POST" });
                  setMarkdown(saved.markdown);
                  setCurrent({ ...current, ...saved, software_name: current.software_name });
                  await load();
                } catch (err) { setError(err.message); } finally { setBusy(""); }
              }}>{busy === "regen" ? "正在重写…" : "让 AI 重写"}</Button>
              <Button size="sm" variant="outline" onClick={async () => {
                if (!window.confirm("这份方案收起来？反馈也会一起清掉。")) return;
                await api(`/api/admin/plans/${current.id}`, { method: "DELETE" });
                setCurrent(null);
                await load();
              }}>删除</Button>
            </div>
            {preview ? <MarkdownView markdown={markdown} /> : <Textarea value={markdown} onChange={(event) => setMarkdown(event.target.value)} />}
          </DialogContent>
        )}
      </DialogRoot>
    </section>
  );
}

function FeedbackBoard() {
  const [items, setItems] = useState([]);
  const [status, setStatus] = useState("");
  const [error, setError] = useState("");

  async function load(next = status) {
    try {
      const data = await api(`/api/admin/feedback${next ? `?status=${next}` : ""}`);
      setItems(data.items || []);
    } catch (err) {
      setError(err.message);
    }
  }

  useEffect(() => { load(""); }, []);

  return (
    <section className="space-y-3">
      <div className="flex gap-2">
        {["", "pending", "resolved"].map((item) => (
          <button key={item || "all"} type="button" className={`rounded-full border-[3px] border-ink px-3 py-1 text-sm font-black ${status === item ? "bg-banana" : "bg-card"}`} onClick={() => { setStatus(item); load(item); }}>
            {item === "" ? "全部" : item === "pending" ? "待处理" : "已处理"}
          </button>
        ))}
      </div>
      {error && <div className="font-bold text-tomato">{error}</div>}
      {items.map((item) => (
        <article key={item.id} className="rounded-3xl border-[3px] border-ink bg-card p-4 shadow-stamp">
          <div className="mb-2 flex flex-wrap items-center gap-2">
            <strong>{item.software_name}</strong>
            <Badge>{item.version}</Badge>
            <Badge>{item.platform}</Badge>
            <Badge tone={item.rating === "valid" ? "mint" : "tomato"}>{item.rating === "valid" ? "能打" : "翻车"}</Badge>
            <Badge tone={item.status === "resolved" ? "mint" : "banana"}>{item.status === "resolved" ? "已处理" : "待处理"}</Badge>
          </div>
          <p className="text-sm font-bold">{item.comment || "没有写字，只盖了章。"}</p>
          {item.status !== "resolved" && (
            <Button className="mt-3" size="sm" onClick={async () => { await api(`/api/admin/feedback/${item.id}/resolve`, { method: "POST" }); load(); }}>标记已处理</Button>
          )}
        </article>
      ))}
      {items.length === 0 && <div className="rounded-3xl border-[3px] border-dashed border-ink p-8 text-center font-bold">翻车本还是空白。</div>}
    </section>
  );
}

function StatsBoard() {
  const [stats, setStats] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    api("/api/admin/stats").then(setStats).catch((err) => setError(err.message));
  }, []);

  if (error) return <div className="font-bold text-tomato">{error}</div>;
  if (!stats) return <div className="font-bold">在数人气…</div>;
  const max = Math.max(1, ...stats.by_software.map((item) => item.count));
  return (
    <section className="grid gap-4 lg:grid-cols-[280px_1fr]">
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-1">
        {[
          ["软件", stats.totals.software],
          ["方案", stats.totals.plans],
          ["待处理反馈", stats.totals.feedback_pending],
          ["选择次数", stats.totals.selections],
        ].map(([label, value]) => (
          <div key={label} className="rounded-3xl border-[3px] border-ink bg-card p-4 shadow-stamp">
            <div className="text-sm font-black">{label}</div>
            <div className="font-display text-4xl">{value}</div>
          </div>
        ))}
      </div>
      <div className="rounded-[28px] border-[3px] border-ink bg-card p-4 shadow-stamp">
        <h2 className="mb-3 font-display text-3xl">谁被点得最多</h2>
        <div className="space-y-3">
          {stats.by_software.map((item) => (
            <div key={item.slug}>
              <div className="mb-1 flex justify-between text-sm font-black"><span>{item.name}</span><span>{item.count}</span></div>
              <div className="h-4 rounded-full border-2 border-ink bg-white">
                <div className="h-full rounded-full bg-tomato" style={{ width: `${(item.count / max) * 100}%` }} />
              </div>
            </div>
          ))}
          {stats.by_software.length === 0 && <div className="font-bold">还没有人选过版本。</div>}
        </div>
        <h2 className="mb-2 mt-6 font-display text-3xl">版本明细</h2>
        <div className="overflow-auto">
          <table className="w-full text-left text-sm">
            <thead><tr className="font-black"><th>软件</th><th>版本</th><th>平台</th><th>次数</th></tr></thead>
            <tbody>
              {stats.by_choice.map((item) => (
                <tr key={`${item.slug}-${item.version}-${item.platform}`} className="border-t-2 border-ink/20">
                  <td className="py-2">{item.name}</td>
                  <td className="font-mono">{item.version}</td>
                  <td>{item.platform}</td>
                  <td>{item.count}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </section>
  );
}
