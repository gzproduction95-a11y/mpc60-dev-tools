# 从空白电脑开始使用 MPC60 Dev Tools

[English](first-run.md) · [分步骤开发手册](quickstart.md)

已验证的主机是 **macOS ARM64，建议用 Python 3.12**。MCP 最低需要 Python 3.10。拿到源码或发行 ZIP 后，从工具包目录运行命令。发行 ZIP 可以在没有 Git 的电脑上使用，先核对[发行校验值](troubleshooting.md#verify-the-package)。

仅查 [3.10e 或 2.14 的资料](research/systems.md)时，可以直接用离线查询命令，跳过下方的 B5 安装流程。

## 1. 安装与自检

| 电脑现状 | 做法 |
| --- | --- |
| 已有 Python 3.12 | 直接复用。把 `PYTHON` 设为 `python3.12` 或解释器完整路径，运行下面的检查。 |
| 已有 Homebrew、没有 Python 3.12 | 执行 `brew install python@3.12`。可用 `"$(brew --prefix python@3.12)/bin/python3.12"` 找到对应解释器。 |
| 没有 Homebrew，或不打算装 | 从 [Python 官网](https://www.python.org/downloads/macos/) 安装 64 位 macOS 版。希望复用已验证的 3.12 系列、并且不修改系统 Python 时，可用 [uv 独立安装器](https://docs.astral.sh/uv/getting-started/installation/)，运行 `uv python install 3.12`，再用 `uv python find --managed-python 3.12` 找路径。 |
| 不能在这台电脑装 Python | 可以换到已有 Python 的电脑或受控虚拟机运行。构建器和 MCP 都需要一个可运行的 Python。 |

```sh
PYTHON=python3.12  # 或替换成绝对路径
"$PYTHON" --version
"$PYTHON" -c 'import platform, sys; print(sys.executable, platform.machine()); assert sys.version_info >= (3, 10)'
"$PYTHON" -m ensurepip --version
"$PYTHON" -m venv --help
```

以上命令正常退出，能看到正确的解释器、架构、版本，且 `ensurepip` 和 `venv` 可用，就可以开始。建议在同一个终端用同一个解释器。

**如果选择 Homebrew 路线**，先跑 `brew --version` 和 `brew --prefix`。没有的话按 [Homebrew 官方安装说明](https://docs.brew.sh/Installation) 操作，Apple Silicon 也有官方安装包。安装器要求时用 `xcode-select --install` 安装 Apple 命令行工具，`xcode-select -p` 可以检查是否就绪。Apple Silicon 默认路径可在当前 shell 用 `eval "$(/opt/homebrew/bin/brew shellenv)"` 加载。需要持久生效时跟随安装器提示写入你的 shell 配置。主机安装需要权限或点确认时由使用者完成。

**如果选择不装 Homebrew**，从 [NASM 官网](https://www.nasm.us/) 获取 3.02，可按[指引](first-run.md#no-homebrew-route)从源码编译；从 [MAME 官方发行](https://www.mamedev.org/release.html)获取 0.289 源码或 Windows 安装包，Apple Silicon 还可选 [SDLMAME 的 0.289 ARM64 包](https://sdlmame.lngn.net/)和对应 [SDL3 运行库](https://github.com/libsdl-org/SDL/releases)。[HxC 2.16.13.1](https://github.com/jfdelnero/HxCFloppyEmulator/releases/tag/HxCFloppyEmulator_V2_16_13_1) 可以在 macOS 由工具包自动下载和校验，也可以传入已下载的发行 ZIP，或传入已装好的 `hxcfe` 路径。保留发行包配套的库。用 `nasm -v`、`mame -version`、`mame -listfull mpc60scsi`、`hxcfe -help` 核对版本和驱动，再将对应路径传给工具包。

## 2. 明确提供外部 ROM

构建需要 **原版 Vimana 3.15B5 的 256 KiB 合并文件**。已有自有机器的 IC2、IC3、IC4、IC5 四颗转储时，可以按[说明](quickstart.md#1-prepare-the-inputs)用 `tools.romprep` 合并。没有转储时，可由具备相应设备的维修人员从自有设备读取，或向有权提供的人取得授权副本。工具包接收已经取得的文件，不执行硬件读取、烧录或 ROM 下载。

启动 MAME 还需要**五个辅助 ROM**，包含面板、音色、面板 MCU 和 LCD 字库，文件名和目录见[这里](quickstart.md#2-build-and-test)。它们也属于外部输入。程序会核对主 ROM 的 SHA-256 和辅助 ROM 的尺寸、SHA-1。有缺失或校验错误时先补齐，工具包才会进入构建和 MAME 验收。

## 3. 一条命令跑完验收

先设置 `ROM` 为合并 ROM 的路径、`SUPPORT` 为辅助 ROM 目录，输出目录必须是新的。

**已有 Homebrew 的 macOS：**

```sh
"$PYTHON" -B -m tools.onboard --install --install-host --install-hxc \
  --rom "$ROM" --support-roms "$SUPPORT" --out build/first-run
```

**完全不用 Homebrew，已有工具路径：**

```sh
"$PYTHON" -B -m tools.onboard --install --rom "$ROM" --support-roms "$SUPPORT" \
  --nasm "$NASM" --mame "$MAME" --hxcfe "$HXCFE" --out build/first-run
```

离线安装 MCP 时加 `--wheelhouse`；复用现有 MCP 虚拟环境时传 `--venv` 并省略 `--install`。使用离线 HxC ZIP 时把 `--hxc-archive` 与 `--install-hxc` 一起传入。准备离线轮子的命令和平台边界见[英文完整说明](first-run.md#3-build-launch-and-verify)。

通过标准是新目录中的 `onboarding.json` 显示 **PASS**。它会指向八套产物校验、构建／MCP 日志和 LCD 截图。验收通过 MCP 启动 MAME、检查 Hello 页面、按 Soft 1、转动转轮、读 RAM、截屏、回到原版 Play/Record，再停止 MAME 并确认源 HFE 哈希不变。报错时查看指明的日志，修正后换一个新目录重跑。

**连接 Codex 或其他 AI。** 使用输出的 `codex.toml`，或把 `mcp-client.json` 中的本地 stdio 启动命令配置到支持该方式的客户端。AI 需要本地执行权限；客户端要求信任项目或允许 MCP 时由用户确认。[客户端说明](agent-guide.md) · [深度调试说明](debugging.md)
