# <img src="assets/mpc60-dev-tools-icon.png" width="32" height="32" alt=""> MPC60 Dev Tools

一套工具，延续 MPC60 的进化之路。

[当前正式版 · v1.0.0](https://github.com/gzproduction95-a11y/mpc60-dev-tools/releases/tag/v1.0.0)

[English](README.md)

![MPC60 Dev Tools 主题图](assets/mpc60-dev-tools-cover.png)

[从空白电脑开始](docs/first-run.zh-CN.md) · [深度调试](docs/debugging.md)

把这个仓库链接和你自备的 ROM 交给编程 Agent，它就能帮你配置 MPC60 开发环境、构建示例并在 MAME 中验证运行。

MPC60 Dev Tools 是一套独立开发工具，用于为 Akai MPC60 系列的不同系统版本编写增强功能和实用程序。工具包包含 NASM 示例、磁盘镜像打包与校验、原生接口文档，以及面向开发者和 AI 的本地 MAME MCP 服务。

原版 Vimana 3.15B5 是首个支持目标。随包的 SYS 构建器、原生运行示例和 MAME 流程均按该版本验证。电脑端磁盘镜像检查和回读工具也适用于其他系统版本使用的兼容镜像。使用者自备 ROM。详见[兼容性说明](docs/compatibility.md)。

[快速入门](docs/quickstart.md) · [原生接口](docs/api.md) ·
[中文开发参考](docs/research.md) · [AI 开发指南](docs/agent-guide.md) ·
[项目模板](examples/project-template/README.md) · [故障排查](docs/troubleshooting.md)

## 按系统版本查资料

先看[三版对照](docs/research/systems.md)，也可以直接看
[3.10e](docs/research/stock-310e.zh-CN.md)、[2.14](docs/research/stock-214.zh-CN.md)
或 [3.15B5](docs/research.md)。3.10e 和 2.14 的手册与地址索引覆盖启动、内存、输入、
采样、音序、磁盘和同步。两版目前提供研究资料，SYS 构建器、示例和 MAME MCP 仍以 B5 为运行目标。

```sh
python3 -B -m tools.research --system 3.10e "Swing"
python3 -B -m tools.research --system 2.14 05F4:A656
```

查资料无需 ROM。已有合并镜像时，运行 `python3 -B -m tools.research --rom /path/to/combined.bin` 可在本机识别版本。

## 示例

| 示例 | 演示内容 |
| --- | --- |
| Hello | 显示 LCD 页面并响应按键。 |
| Audition | 载入、试听和停止一段 SND，退出时释放临时采样。 |
| Input Monitor | 查看按键、转轮和最近一次 Pad 输入。 |
| Graphics | 绘制 240×64 位图，响应面板输入并恢复原生文字模式。 |
| Resident | 在原生启动继续后保留一块小型 RAM。 |
| State | 读取音序时钟及 Program 状态。 |
| MIDI | 通过原生 MIDI 输出发送时钟字节。 |
| File | 读取配置文件并检测读取不全的情况。 |

## 构建和测试

按[快速入门](docs/quickstart.md)安装依赖。运行以下命令，生成并校验八套示例的 SYS、IMG 和 HFE。

```sh
python3 -B -m tools.bundle --all-examples \
  --rom /path/to/stock-b5.bin --hxcfe /path/to/hxcfe --out build/examples
```

在 MAME 中，先运行 Hello 示例，检查画面、按键和退出。

```sh
python3 -B -m tools.smoke --rom /path/to/stock-b5.bin \
  --support-roms /path/to/support --build build/examples/hello --out build/check-hello
```

查看 [MCP 操作说明](docs/mcp.md)、[验证与内存预算](docs/validation.md)和[实机验收](docs/hardware-acceptance.md)。

## 许可证

[MIT](LICENSE)。Copyright (c) 2026 GZ_Beatz.
