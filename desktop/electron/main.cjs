const { app, BrowserWindow, ipcMain, shell } = require("electron");
const path = require("path");
const { startInstall, cancelInstall } = require("./runner.cjs");

function createWindow() {
  const win = new BrowserWindow({
    width: 1180,
    height: 820,
    minWidth: 980,
    minHeight: 680,
    title: "装了吗",
    backgroundColor: "#ffe7c2",
    autoHideMenuBar: true,
    webPreferences: {
      preload: path.join(__dirname, "preload.cjs"),
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: false,
    },
  });

  if (process.env.ELECTRON_DEV === "1") {
    win.loadURL("http://127.0.0.1:5173");
  } else {
    win.loadFile(path.join(__dirname, "../dist/index.html"));
  }
}

app.whenReady().then(() => {
  createWindow();
  app.on("activate", () => {
    if (BrowserWindow.getAllWindows().length === 0) createWindow();
  });
});

app.on("window-all-closed", () => {
  if (process.platform !== "darwin") app.quit();
});

ipcMain.handle("install:run", async (event, payload) => {
  const sender = event.sender;
  try {
    startInstall({
      script: payload?.script,
      shell: payload?.shell,
      elevated: Boolean(payload?.elevated),
      onLog: (data) => {
        if (!sender.isDestroyed()) sender.send("install:log", data);
      },
      onExit: (data) => {
        if (!sender.isDestroyed()) sender.send("install:exit", data);
      },
    });
    return { ok: true };
  } catch (error) {
    return { ok: false, error: error.message || "启动失败" };
  }
});

ipcMain.handle("install:cancel", async () => {
  return { ok: cancelInstall() };
});

ipcMain.handle("open:external", async (_event, url) => {
  if (typeof url !== "string" || !/^https?:\/\//i.test(url)) return { ok: false };
  await shell.openExternal(url);
  return { ok: true };
});
