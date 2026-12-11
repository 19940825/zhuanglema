const { startInstall } = require("../electron/runner.cjs");

startInstall({
  script: "Write-Output '装了吗 runner ok'",
  shell: "powershell",
  elevated: false,
  onLog: (message) => console.log(`${message.stream}: ${message.line}`),
  onExit: (result) => {
    console.log(`EXIT ${result.code}`);
    process.exit(result.code || 0);
  },
});
