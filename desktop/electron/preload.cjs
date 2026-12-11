const { contextBridge, ipcRenderer } = require("electron");

contextBridge.exposeInMainWorld("zhuanglema", {
  platform: process.platform,
  isDesktop: true,
  runInstall: (payload) => ipcRenderer.invoke("install:run", payload),
  cancelInstall: () => ipcRenderer.invoke("install:cancel"),
  openExternal: (url) => ipcRenderer.invoke("open:external", url),
  onLog: (callback) => {
    const listener = (_event, data) => callback(data);
    ipcRenderer.on("install:log", listener);
    return () => ipcRenderer.removeListener("install:log", listener);
  },
  onExit: (callback) => {
    const listener = (_event, data) => callback(data);
    ipcRenderer.on("install:exit", listener);
    return () => ipcRenderer.removeListener("install:exit", listener);
  },
});
