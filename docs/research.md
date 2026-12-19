# 原版 Vimana 3.15B5 开发参考

[系统研究总览](research/systems.md) · [3.10e 研究手册](research/stock-310e.zh-CN.md) · [2.14 研究手册](research/stock-214.zh-CN.md)

以下地址及示例只适用于 B5。查其他版本时用 `tools.research --system 3.10e` 或 `--system 2.14` 选择独立索引。

本文供实现和复核本工具包使用。工作基线是 256 KiB 的原版 Vimana 3.15B5 合并 ROM，SHA-256 为 `8995715f6297a7e42ddf8f0552d8c2c28d025776ce83a3aa885b1516e717bee9`。实物 EPROM 芯片位置、其他 ROM 版本和不同机型分别验证。

[English stock B5 handbook](research/stock-b5.md) · [Native function index](research/native-functions.csv)

## 启动与内存

| 区域或环节 | 首版知道的范围 | 证据 |
| --- | --- | --- |
| 主 CPU RAM `00000h–7FFFFh` | MCP 可读取模拟环境中的主 RAM。 | [MAME 0.289 内存映射](https://github.com/mamedev/mame/blob/mame0289/src/mame/akai/mpc60.cpp#L197-L202)及原版 B5 动态读回。 |
| ROM 物理地址 `C0000h–FFFFFh` | 80186 实模式。合并 ROM 用低、高半区与奇偶字节拆成 MAME 所需的四片。 | ROM 身份检查与 MAME 冷启动。 |
| 原生数据段 `DS=049Eh` | 示例调用仍使用原生数据段，将自有文字和状态留在自己的代码段。 | 源码与启动、返回测试。 |
| SYS 正文地址 `05000h` | 原版冷启动可从磁盘加载小型 MZ；示例从机器自己的 ROM 恢复正文覆盖的原生数据。 | 前后内存逐字节比对。 |
| 音序器内存顶端 | 原生上界 `7000:FFFE`。示例暂设 `7000:F9FE`，在 `7FA0:0000` 运行，退出回交 1,536 字节。 | MAME 比对上界与原生返回。 |
| 采样内存 | 由原生 Sound 例程管理，和音序内存分开。合成示例临时加载 44,100 字，退页前释放。 | 试听、原生归属表与音色表检查。 |

详细进入顺序、栈和中断安排见 [启动合同](hello-contract.md)。

## 接口和输入

| 能力 | 目前公开给开发者的范围 |
| --- | --- |
| 文本 LCD | 文本清屏、定位和字符串绘制。见 [自定义页面](page-development.md)。 |
| 按键 | 原生前台普通键队列。取出的为逻辑键值，Main Screen 为 4Dh，Soft 1 为 78h，Soft 2 为 79h。 |
| Pad | 读取最近一次原生解析所得的 Pad 序号。Input Monitor 在 MAME 中观察到两个不同 Pad 的序号。快照不会消费原生事件，无法识别同一个 Pad 的重复敲击。 |
| 转轮 | Input Monitor 在 MAME 中验证了正反转轮分别进入前台普通键队列。逻辑键值与面板 +/− 共用。 |
| 图形 LCD | Graphics 示例使用 3,072 字节的前台租约，在 MAME 验证完整 240×64 显示、显示指针恢复与原生界面返回。 |
| 采样 | [试听示例](audition.md) 覆盖一个预先生成的 SND。保留独占条目与声部归属，先停声再删除。 |
| 音序器与 Program | 可读原生播放时钟与已校验的 Program 槽地址。回到原生 Main 后的音序加载、播放和停止已在 MAME 观察。 |
| MIDI 与磁盘 | 可向单个 MIDI 输出队列提交时钟脉冲，或从冷启动软盘读取固定名称的小配置文件。接口证据见 [API 手册](api.md)。 |

前台 Pad 快照、图形和转轮的现有证据来自 MAME。音序及 Program 写入、并发预览声部和通用文件事务仍需建立各自的调用条件。
