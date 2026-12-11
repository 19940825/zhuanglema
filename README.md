# 装了吗

今天你装了吗。给学编程的同学认软件、选版本、生成安装方案，桌面端还可以一键执行脚本。

## 三块东西

- `server`：FastAPI + SQLite。统一调用 DeepSeek，缓存版本，保存方案、反馈和选择次数。
- `desktop`：Electron + React。用户端。
- `admin`：React 管理后台。开发时跑在 5174，构建后由服务端挂到 `/admin/`。

管理口令写在 `server/.env` 的 `ADMIN_PASSWORD`，默认 `zhuanglema`。AI 密钥也在这个文件里，不要提交。

## 启动

先开服务端：

```powershell
.\start-server.ps1
```

再开桌面端。项目里的 `.npmrc` 指向公网 npm，避免被本机私有源卡住。

```powershell
cd desktop
npm install
npm run dev
```

管理后台：

```powershell
cd admin
npm install
npm run dev
```

浏览器打开 http://127.0.0.1:5174 。构建进服务端：

```powershell
cd admin
npm run build
```

然后访问 http://127.0.0.1:8000/admin/ 。

## 桌面端怎么用

输入「我想装 Git」或点常备货架，选版本和平台，生成 Markdown。代码块可以抄走。在 Electron 里，平台和当前系统一致且方案里有脚本时，可以一键安装。Windows 跑 PowerShell，macOS / Linux 跑 Bash。勾选管理员后会弹出系统权限确认。

VS Code 和 IDEA 只给官方安装链接，不代跑安装器。
