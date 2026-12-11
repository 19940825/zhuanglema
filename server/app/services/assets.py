from __future__ import annotations

import logging
from urllib.parse import urlparse

import httpx

from app.services.http_client import make_client

log = logging.getLogger("zhuanglema")

GITHUB_HEADERS = {
    "Accept": "application/vnd.github+json",
    "User-Agent": "zhuanglema/1.0",
}


def _hosts(urls: list[str]) -> list[str]:
    hosts = []
    for url in urls:
        host = urlparse(url).netloc
        if host and host not in hosts:
            hosts.append(host)
    return hosts


def _series(version: str) -> str:
    parts = version.split(".")
    if len(parts) >= 2:
        return f"{parts[0]}.{parts[1]}"
    return version


def _major(version: str) -> str:
    return version.split(".")[0].split("+")[0]


async def _github_assets(client: httpx.AsyncClient, repo: str, version: str, picker) -> list[str]:
    response = await client.get(
        f"https://api.github.com/repos/{repo}/releases",
        params={"per_page": 100},
        headers=GITHUB_HEADERS,
    )
    if response.status_code != 200:
        return []
    for release in response.json():
        if release.get("draft") or release.get("prerelease"):
            continue
        tag = str(release.get("tag_name") or "").lstrip("vV")
        if not (tag == version or tag.startswith(version + ".") or tag.startswith(version + "-") or tag.startswith(version + "+")):
            continue
        urls = picker(release.get("assets") or [])
        if urls:
            return urls
    return []


def _pick_git_windows(assets: list[dict]) -> list[str]:
    urls = []
    for asset in assets:
        name = asset.get("name", "")
        lower = name.lower()
        if lower.endswith(".exe") and "64-bit" in lower and "portable" not in lower:
            urls.append(asset["browser_download_url"])
    return urls[:1]


def _pick_nvm_setup(assets: list[dict]) -> list[str]:
    for asset in assets:
        if asset.get("name", "").lower() == "nvm-setup.exe":
            return [asset["browser_download_url"]]
    return []


async def _idea_links(client: httpx.AsyncClient, version: str, platform: str) -> list[str]:
    response = await client.get(
        "https://data.services.jetbrains.com/products/releases",
        params={"code": "IIC", "type": "release"},
    )
    if response.status_code != 200:
        return ["https://www.jetbrains.com/idea/download/"]
    urls = []
    for item in response.json().get("IIC") or []:
        if str(item.get("version")) != version:
            continue
        downloads = item.get("downloads") or {}
        if platform == "windows":
            keys = ["windows", "windowsARM64"]
        elif platform == "macos":
            keys = ["macM1", "mac"]
        else:
            keys = ["linux", "linuxARM64"]
        for key in keys:
            link = (downloads.get(key) or {}).get("link")
            if link:
                urls.append(link)
        break
    return urls or ["https://www.jetbrains.com/idea/download/"]


def _notes(slug: str, version: str, platform: str, urls: list[str]) -> tuple[str, str, str]:
    joined = "\n".join(urls)
    verify = f"验证输出必须包含 {version}"
    env = "把可执行文件目录写入用户级 PATH，并刷新当前进程的 PATH"
    if slug == "nodejs":
        verify = f"node -v 应输出 v{version}，npm -v 能运行"
        env = "MSI 会写系统 Path。脚本仍要把 Machine 和 User 的 Path 拼回当前会话"
        notes = (
            "Windows 用 msiexec /i 安装包 /qn /norestart，先判断 AMD64 还是 ARM64。"
            "macOS arm64 没有 pkg 时下载 darwin-arm64 的 tar.gz，解压到 $HOME/.local/node，并 export PATH。"
            "macOS x64 用 pkg，installer -pkg。Linux 用官方 tar.xz 解压到 $HOME/.local/node。"
            f"地址已经给出：\n{joined}"
        )
    elif slug == "python":
        verify = f"python --version 包含 Python {version}，pip --version 能运行"
        env = "把用户级 Python 安装目录和 Scripts 目录写入用户 Path"
        notes = (
            "Windows 静默参数：/quiet InstallAllUsers=0 PrependPath=1 Include_pip=1 Include_test=0。"
            "安装后除了刷新 Path，还要直接调用 LocalAppData 下的 python.exe 做验证。"
            "macOS 依次尝试 python-{version}-macos11.pkg，失败再提示官方目录而不是编造别的域名。"
            "Linux 下载 Python-{version}.tgz 源码包，安装编译依赖后安装到 $HOME/.local/python-{version}。"
            f"Windows 地址：\n{joined}"
        )
    elif slug == "jdk":
        major = _major(version)
        verify = f"java -version 的输出包含 {major}"
        env = "设置用户级 JAVA_HOME 指向解压后的 JDK 目录，并把 %JAVA_HOME%\\bin 或 $JAVA_HOME/bin 加入 PATH"
        notes = (
            f"这是 Eclipse Temurin {version}。下载接口会 302 到真实压缩包，脚本保存响应体并解压。"
            "解压后的目录名以 jdk- 开头，JAVA_HOME 指到这一层，不要指到里面的 bin。"
            "不要同时安装别的 JDK 发行版。macOS/Linux 用 tar，Windows 用 zip。"
            f"地址：\n{joined}"
        )
    elif slug == "git":
        verify = f"git --version 包含 {version}"
        env = "刷新当前会话 Path，确保 git.exe 或 git 在 PATH 中"
        notes = (
            "Windows 使用给定的 Git for Windows 安装包，静默参数 /VERYSILENT /NORESTART。"
            "macOS 用 brew install git，装完后主次版本必须与所选版本一致，否则退出。"
            "Linux 优先用发行版包，版本不一致就从 https://github.com/git/git 的 tag 源码包安装到 $HOME/.local，并说明需要的编译依赖。"
            f"已解析到的地址：\n{joined or '当前没解析到 Windows 安装包，Windows 脚本应访问 GitHub API 查找 git-for-windows/git 里文件名含 64-bit.exe 且不含 portable 的资产'}"
        )
    elif slug == "maven":
        verify = "mvn -version 能运行并包含 Apache Maven 与指定版本"
        env = "设置 MAVEN_HOME，把 %MAVEN_HOME%\\bin 加入用户 PATH。脚本开头如果没有 java 命令就退出并提示先装 JDK"
        notes = (
            "三个平台都使用官方 bin.zip。解压到用户目录，不要解压到需要管理员的 Program Files。"
            f"地址：\n{joined}"
        )
    elif slug == "mysql":
        verify = "mysqld --version 包含所选版本"
        env = "设置 MYSQL_HOME，把 bin 加入用户 PATH"
        notes = (
            "Windows 下载官方 zip，写 my.ini（basedir、datadir、port=3306），执行 mysqld --initialize-insecure，"
            "再用 mysqld --version 验证。不要默认占用失败就硬装服务。3306 被占用时把端口改成 3307 并打印出来。"
            "初始化后 root 本机密码为空，脚本用中文提醒立即设置密码，并给出 ALTER USER 语句，但不要长篇介绍数据库。"
            "macOS/Linux 先请求同样 CDN 上的对应压缩包，404 再试下一个文件名，全部失败则退出。"
            f"Windows 地址：\n{joined}"
        )
    elif slug == "nginx":
        verify = "nginx -v 的错误流输出包含所选版本"
        env = "Windows 把解压目录加入用户 PATH。Linux/macOS 安装到 $HOME/.local 并把 sbin 加入 PATH"
        notes = (
            "Windows 只解压官方 zip，不要安装成开机服务，也不要在脚本里启动并占住 80 端口。验证用 nginx -v。"
            "装完之后的说明里写启动 nginx 和 nginx -s stop。"
            "macOS/Linux 使用官方 tar.gz 编译安装到 $HOME/.local，configure 前检查 gcc、make、pcre、zlib、openssl，缺了就退出。"
            f"地址：\n{joined}"
        )
    elif slug == "go":
        verify = f"go version 包含 go{version}"
        env = "MSI 会写 Path。脚本刷新当前会话 Path。Linux 解压到 /usr/local/go 或 $HOME/.local/go，设置 PATH 包含 bin"
        notes = (
            "Windows 用 msiexec 静默安装对应架构的 msi。macOS 用 pkg。Linux 用 tar.gz 解压。"
            f"地址：\n{joined}"
        )
    elif slug == "rust":
        verify = f"rustc --version 包含 {version}，cargo --version 能运行"
        env = "把 $HOME/.cargo/bin 或 %USERPROFILE%\\.cargo\\bin 加入 PATH，并在当前会话生效"
        notes = (
            f"使用 rustup-init -y --default-toolchain {version}。不要交互提问。"
            "Windows 运行 rustup-init.exe，Unix 运行 rustup-init.sh。"
            f"地址：\n{joined}"
        )
    elif slug == "postgresql":
        verify = f"psql --version 包含 {version}"
        env = "把 PostgreSQL 的 bin 目录加入用户 PATH 并刷新当前会话"
        notes = (
            "Windows 静默参数使用 --mode unattended --superpassword postgres --serverport 5432。"
            "超级用户密码 postgres 只适合本机学习，脚本用中文提醒装完后修改。"
            "安装包文件名的构建号先试 -1，404 再试 -2、-3。"
            "macOS 用官方 dmg 或 brew 安装同一主版本，版本不符则退出。Linux 使用官方 PostgreSQL 仓库的对应主版本包。"
            f"参考地址：\n{joined}"
        )
    elif slug == "mongodb":
        verify = "mongod --version 包含所选版本"
        env = "把 MongoDB 的 bin 加入用户 PATH"
        notes = (
            "Windows 用 msiexec /qn 安装给定 msi，数据目录放在用户目录，不强制注册成服务。"
            "验证 mongod --version。macOS/Linux 使用 fastdl.mongodb.org 上对应平台的 tgz，解压到用户目录。"
            f"地址：\n{joined}"
        )
    elif slug == "redis":
        verify = "redis-server --version 包含所选版本"
        env = "把安装前缀的 bin 加入 PATH"
        notes = (
            "Linux/macOS 下载官方源码包，make 后安装到 $HOME/.local，不要用第三方 Windows 移植 exe。"
            "Windows 没有官方原生包：检测 wsl 是否存在，存在则在 WSL 里执行同一套安装；不存在就用中文说明并 exit 1。"
            f"官方源码包：\n{joined}"
        )
    elif slug == "docker":
        verify = f"docker --version 的输出需要包含 {version}。如果包管理器只能装到别的版本，打印实际版本并 exit 1"
        env = "安装器通常会写 Path。脚本刷新当前会话；Linux 还要把用户加入 docker 组的说明写进“装完之后”，脚本里可以用 sudo"
        notes = (
            "Windows 优先 winget install -e --id Docker.DockerDesktop，或使用官方安装器 install --quiet。"
            "macOS 使用 brew install --cask docker 或官方 Docker.dmg。"
            "Linux 按 Docker 官方 apt/dnf 仓库安装 docker-ce，并尝试锁定指定版本，锁不住就退出。"
            "不要在脚本里拉取无关镜像。"
            f"参考地址：\n{joined}"
        )
    elif slug == "homebrew":
        verify = "brew --version 能运行"
        env = "按官方脚本的提示把 brew shellenv 写进当前用户的 shell 配置，并在当前会话 eval"
        notes = (
            "官方安装脚本只会安装最新稳定版。如果用户选的版本不是最新稳定版，脚本打印一句说明并 exit 1，不要装错版本。"
            "macOS/Linux 执行官方 install.sh。Windows 没有原生 Homebrew，检测 WSL，有则在 WSL 执行，没有则 exit 1。"
            f"脚本地址：\n{joined}"
        )
    elif slug == "nvm":
        verify = "nvm version 或 nvm --version 包含所选版本"
        env = "Windows 刷新 Path。macOS/Linux 设置 NVM_DIR=$HOME/.nvm 并 source nvm.sh，同时把这两行写入 shell 配置"
        notes = (
            "Windows 安装 nvm-windows 的 nvm-setup.exe，静默参数 /S，这是另一个项目，不要跑 nvm-sh 的 bash 脚本。"
            "macOS/Linux 只使用 nvm-sh 官方 install.sh。"
            f"地址：\n{joined}"
        )
    elif slug == "vscode":
        verify = "code --version 的第一行等于所选版本"
        env = "安装器会提供 code 命令。步骤里提醒勾选“添加到 PATH”"
        notes = "这是官方安装包，只给链接和点击步骤，不写脚本。\n" + joined
    elif slug == "idea":
        verify = "启动 IDEA 后在 About 里能看到所选版本"
        env = "不需要额外环境变量。不要写脚本"
        notes = "这是 IntelliJ IDEA Community 官方安装包。只给当前平台直链和点击步骤。\n" + joined
    else:
        notes = (
            "优先使用该平台常见的官方安装方式。Windows 用 winget 或官方安装包，macOS 用 brew 或官方包，Linux 用发行版包或官方压缩包。"
            "无法确认包名或地址时，脚本要退出，不要猜一个 URL。"
            f"{joined}"
        )
    return notes, verify, env


async def build_hints(software: dict, version: str, platform: str) -> dict:
    slug = software["slug"]
    urls: list[str] = []
    async with make_client(read=30) as client:
        urls = await _urls_for(client, software, version, platform)
    notes, verify, env = _notes(slug, version, platform, urls)
    return {"urls": urls, "hosts": _hosts(urls), "notes": notes, "verify": verify, "env": env}


async def _urls_for(client: httpx.AsyncClient, software: dict, version: str, platform: str) -> list[str]:
    slug = software["slug"]
    try:
        if slug == "nodejs":
            base = f"https://nodejs.org/dist/v{version}"
            if platform == "windows":
                return [f"{base}/node-v{version}-x64.msi", f"{base}/node-v{version}-arm64.msi"]
            if platform == "macos":
                return [f"{base}/node-v{version}-darwin-arm64.tar.gz", f"{base}/node-v{version}.pkg"]
            return [f"{base}/node-v{version}-linux-x64.tar.xz", f"{base}/node-v{version}-linux-arm64.tar.xz"]
        if slug == "python":
            if platform == "windows":
                return [
                    f"https://www.python.org/ftp/python/{version}/python-{version}-amd64.exe",
                    f"https://www.python.org/ftp/python/{version}/python-{version}-arm64.exe",
                ]
            if platform == "macos":
                return [f"https://www.python.org/ftp/python/{version}/python-{version}-macos11.pkg"]
            return [f"https://www.python.org/ftp/python/{version}/Python-{version}.tgz"]
        if slug == "go":
            if platform == "windows":
                return [
                    f"https://go.dev/dl/go{version}.windows-amd64.msi",
                    f"https://go.dev/dl/go{version}.windows-arm64.msi",
                ]
            if platform == "macos":
                return [
                    f"https://go.dev/dl/go{version}.darwin-arm64.pkg",
                    f"https://go.dev/dl/go{version}.darwin-amd64.pkg",
                ]
            return [
                f"https://go.dev/dl/go{version}.linux-amd64.tar.gz",
                f"https://go.dev/dl/go{version}.linux-arm64.tar.gz",
            ]
        if slug == "maven":
            return [
                f"https://repo.maven.apache.org/maven2/org/apache/maven/apache-maven/{version}/apache-maven-{version}-bin.zip"
            ]
        if slug == "jdk":
            major = _major(version)
            os_name = {"windows": "windows", "macos": "mac", "linux": "linux"}[platform]
            arches = ["x64", "aarch64"] if platform != "linux" else ["x64", "aarch64"]
            return [
                f"https://api.adoptium.net/v3/binary/latest/{major}/ga/{os_name}/{arch}/jdk/hotspot/normal/eclipse?project=jdk"
                for arch in arches
            ]
        if slug == "mysql":
            series = _series(version)
            if platform == "windows":
                return [f"https://cdn.mysql.com/Downloads/MySQL-{series}/mysql-{version}-winx64.zip"]
            if platform == "macos":
                return [
                    f"https://cdn.mysql.com/Downloads/MySQL-{series}/mysql-{version}-macos15-arm64.dmg",
                    f"https://cdn.mysql.com/Downloads/MySQL-{series}/mysql-{version}-macos14-arm64.dmg",
                ]
            return [
                f"https://cdn.mysql.com/Downloads/MySQL-{series}/mysql-{version}-linux-glibc2.28-x86_64.tar.xz",
                f"https://cdn.mysql.com/Downloads/MySQL-{series}/mysql-{version}-linux-glibc2.17-x86_64.tar.xz",
            ]
        if slug == "nginx":
            if platform == "windows":
                return [f"https://nginx.org/download/nginx-{version}.zip"]
            return [f"https://nginx.org/download/nginx-{version}.tar.gz"]
        if slug == "rust":
            if platform == "windows":
                return [
                    "https://static.rust-lang.org/rustup/dist/x86_64-pc-windows-msvc/rustup-init.exe",
                    "https://static.rust-lang.org/rustup/dist/aarch64-pc-windows-msvc/rustup-init.exe",
                ]
            if platform == "macos":
                return [
                    "https://static.rust-lang.org/rustup/dist/aarch64-apple-darwin/rustup-init",
                    "https://static.rust-lang.org/rustup/dist/x86_64-apple-darwin/rustup-init",
                ]
            return [
                "https://static.rust-lang.org/rustup/dist/x86_64-unknown-linux-gnu/rustup-init.sh",
                "https://static.rust-lang.org/rustup/dist/aarch64-unknown-linux-gnu/rustup-init.sh",
            ]
        if slug == "redis":
            return [f"https://download.redis.io/releases/redis-{version}.tar.gz"]
        if slug == "postgresql" and platform == "windows":
            return [
                f"https://get.enterprisedb.com/postgresql/postgresql-{version}-1-windows-x64.exe",
                f"https://get.enterprisedb.com/postgresql/postgresql-{version}-2-windows-x64.exe",
            ]
        if slug == "mongodb" and platform == "windows":
            return [f"https://fastdl.mongodb.org/windows/mongodb-windows-x86_64-{version}-signed.msi"]
        if slug == "mongodb" and platform == "macos":
            return [f"https://fastdl.mongodb.org/osx/mongodb-macos-arm64-{version}.tgz"]
        if slug == "mongodb":
            return [f"https://fastdl.mongodb.org/linux/mongodb-linux-x86_64-ubuntu2204-{version}.tgz"]
        if slug == "vscode":
            if platform == "windows":
                return [
                    f"https://update.code.visualstudio.com/{version}/win32-x64-user/stable",
                    f"https://update.code.visualstudio.com/{version}/win32-arm64-user/stable",
                ]
            if platform == "macos":
                return [f"https://update.code.visualstudio.com/{version}/darwin-universal/stable"]
            return [
                f"https://update.code.visualstudio.com/{version}/linux-deb-x64/stable",
                f"https://update.code.visualstudio.com/{version}/linux-rpm-x64/stable",
            ]
        if slug == "idea":
            return await _idea_links(client, version, platform)
        if slug == "git" and platform == "windows":
            return await _github_assets(client, "git-for-windows/git", version, _pick_git_windows)
        if slug == "homebrew":
            return ["https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh"]
        if slug == "nvm" and platform == "windows":
            return await _github_assets(client, "coreybutler/nvm-windows", version, _pick_nvm_setup)
        if slug == "nvm":
            return [f"https://raw.githubusercontent.com/nvm-sh/nvm/v{version}/install.sh"]
        if slug == "docker" and platform == "windows":
            return ["https://desktop.docker.com/win/main/amd64/Docker%20Desktop%20Installer.exe"]
        if slug == "docker" and platform == "macos":
            return [
                "https://desktop.docker.com/mac/main/arm64/Docker.dmg",
                "https://desktop.docker.com/mac/main/amd64/Docker.dmg",
            ]
        if software["version_source"] == "github" and "/" in (software.get("source_ref") or ""):
            return [f"https://github.com/{software['source_ref']}/releases/tag/v{version}"]
    except Exception as exc:
        log.warning("解析安装地址失败 %s: %s", slug, exc)
    return []
