# 装了吗 · 开发进度

## 当前阶段
端到端验证完成，三个部分都可以跑。

## 已完成
- 服务端：FastAPI + SQLite，17 个预置软件，版本缓存，DeepSeek 生成方案，反馈和选择次数，管理员接口。
- 版本源已对过：Node.js、endoflife、Go、Maven、Adoptium、VS Code、JetBrains、GitHub（nvm / Homebrew）。
- 桌面端：Electron + React + Tailwind/shadcn 风格组件。搜索、选版本、渲染 Markdown、复制脚本。一键安装在本机 PowerShell 冒烟通过。
- 管理后台：登录、方案列表、反馈、人气统计。开发地址 5174，构建后由服务端 `/admin/` 提供。
- 单元测试 8 个通过。
- 真实 AI 流程：`我想装 Git` 生成 Windows 脚本；VS Code 只给官方链接。
- 浏览器里走完：搜索「我想装 MySQL」→ 选中 9.7.4 → 看到安装方案；后台能看到方案、反馈和选择次数。

## 进行中
无。

## 问题与解决方案
- 本机 `python` 是商店占位程序。已安装 Python 3.12.10，虚拟环境在 `server/.venv`。
- 用户级 npm 配置指向一个内网源，安装会卡住。项目里的 `.npmrc` 改用 registry.npmjs.org。
- 全局 npm 是 8.3.0，安装时用 Node 自带的 npm 11。
- Electron 压缩包下下来了，但原安装脚本的解压过程会提前退出。`desktop/scripts/ensure-electron.cjs` 会补做解压，当前 Electron 33.4.11 可用。
- nvm-windows 最近发布全是 beta。版本列表改为拉取更多 release，只留稳定版，当前推荐 2.0.1。
- 浏览器里一键安装按钮是禁用的，这是预期：脚本只在 Electron 窗口里执行。

## 怎么打开
服务端：`.\start-server.ps1`（本次验证时已在 8000 端口跑着）
桌面界面：`desktop` 里 `npm run dev`（本次验证时已在 http://127.0.0.1:5173/ ）
后厨：http://127.0.0.1:5174/ 或 http://127.0.0.1:8000/admin/ ，口令 `zhuanglema`
桌面壳：`desktop` 里 `npm run dev` 会同时拉起 Electron。
