import { useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import hljs from "highlight.js/lib/core";
import bash from "highlight.js/lib/languages/bash";
import powershell from "highlight.js/lib/languages/powershell";

hljs.registerLanguage("bash", bash);
hljs.registerLanguage("sh", bash);
hljs.registerLanguage("powershell", powershell);
hljs.registerLanguage("ps1", powershell);

function Code({ className, children }) {
  const text = String(children).replace(/\n$/, "");
  const match = /language-([\w-]+)/.exec(className || "");
  const [copied, setCopied] = useState(false);
  if (!match && !text.includes("\n")) return <code className="rounded bg-banana px-1">{text}</code>;
  const lang = match?.[1] && hljs.getLanguage(match[1]) ? match[1] : "bash";
  const html = hljs.highlight(text, { language: lang }).value;
  return (
    <div className="code-card my-2">
      <div className="flex justify-between px-3 py-1 text-xs font-black text-banana">
        <span>{lang}</span>
        <button
          type="button"
          onClick={async () => {
            await navigator.clipboard.writeText(text);
            setCopied(true);
            window.setTimeout(() => setCopied(false), 1000);
          }}
        >
          {copied ? "抄到了" : "抄走"}
        </button>
      </div>
      <pre><code dangerouslySetInnerHTML={{ __html: html }} /></pre>
    </div>
  );
}

export function MarkdownView({ markdown }) {
  return (
    <div className="prose-plan text-sm">
      <ReactMarkdown remarkPlugins={[remarkGfm]} components={{ code: Code, pre: ({ children }) => <>{children}</> }}>
        {markdown || ""}
      </ReactMarkdown>
    </div>
  );
}
