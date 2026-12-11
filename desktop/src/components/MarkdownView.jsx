import { useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import hljs from "highlight.js/lib/core";
import bash from "highlight.js/lib/languages/bash";
import powershell from "highlight.js/lib/languages/powershell";
import jsonLang from "highlight.js/lib/languages/json";
import { copyText } from "../lib/utils";

hljs.registerLanguage("bash", bash);
hljs.registerLanguage("sh", bash);
hljs.registerLanguage("shell", bash);
hljs.registerLanguage("zsh", bash);
hljs.registerLanguage("powershell", powershell);
hljs.registerLanguage("ps1", powershell);
hljs.registerLanguage("pwsh", powershell);
hljs.registerLanguage("json", jsonLang);

function CodeBlock({ text, lang }) {
  const [copied, setCopied] = useState(false);
  let html = hljs.highlightAuto(text, ["powershell", "bash", "json"]).value;
  if (lang && hljs.getLanguage(lang)) {
    html = hljs.highlight(text, { language: lang }).value;
  }

  return (
    <div className="code-card my-3">
      <div className="flex items-center justify-between border-b-[3px] border-ink/40 px-3 py-2 text-xs font-black uppercase tracking-wide text-banana">
        <span>{lang || "script"}</span>
        <button
          type="button"
          className="rounded-full border-2 border-banana px-3 py-0.5 text-banana"
          onClick={async () => {
            await copyText(text);
            setCopied(true);
            window.setTimeout(() => setCopied(false), 1200);
          }}
        >
          {copied ? "抄到了" : "抄走"}
        </button>
      </div>
      <pre>
        <code dangerouslySetInnerHTML={{ __html: html }} />
      </pre>
    </div>
  );
}

function Code({ className, children }) {
  const text = String(children).replace(/\n$/, "");
  const match = /language-([\w-]+)/.exec(className || "");
  const block = Boolean(match) || text.includes("\n");
  if (!block) return <code className="inline-code">{text}</code>;
  return <CodeBlock text={text} lang={match?.[1]} />;
}

export function MarkdownView({ markdown }) {
  return (
    <div className="prose-plan text-[15px]">
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        components={{
          code: Code,
          pre: ({ children }) => <>{children}</>,
          a: ({ href, children }) => (
            <a
              href={href}
              target="_blank"
              rel="noreferrer"
              onClick={(event) => {
                if (window.zhuanglema?.openExternal && href) {
                  event.preventDefault();
                  window.zhuanglema.openExternal(href);
                }
              }}
            >
              {children}
            </a>
          ),
        }}
      >
        {markdown}
      </ReactMarkdown>
    </div>
  );
}
