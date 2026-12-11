const fs = require("fs");
const path = require("path");

const root = path.resolve(__dirname, "..");
const electronDir = path.join(root, "node_modules", "electron");

function platformFile() {
  if (process.platform === "win32") return "electron.exe";
  if (process.platform === "darwin") return "Electron.app/Contents/MacOS/Electron";
  return "electron";
}

async function main() {
  const version = require(path.join(electronDir, "package.json")).version;
  const relative = platformFile();
  const target = path.join(electronDir, "dist", relative);
  const pathFile = path.join(electronDir, "path.txt");
  if (fs.existsSync(pathFile) && fs.existsSync(target)) {
    console.log(`electron ${version} ready`);
    return;
  }
  const { downloadArtifact } = require("@electron/get");
  const extract = require("extract-zip");
  const zip = await downloadArtifact({ version, artifactName: "electron" });
  const keepalive = setInterval(() => {}, 400);
  try {
    await extract(zip, { dir: path.join(electronDir, "dist") });
  } finally {
    clearInterval(keepalive);
  }
  fs.writeFileSync(pathFile, relative);
  console.log(`electron ${version} extracted`);
}

main().catch((error) => {
  console.error(error);
  process.exit(1);
});
