# MPC60 system research · 系统研究

Choose the **ROM on the machine** first. The same SYS filename, LCD label or
physical address can mean different things on different systems. All three
profiles can be searched offline with the Python standard library.

先确认机器实际使用的 ROM。同名的 SYS、相同的界面或地址，都不足以判断两个版本能否共用程序。
三套资料均可离线查询，查资料无需 ROM 或模拟器。

| System / 系统 | Handbook / 手册 | Index / 索引 | Tools runtime / 运行支持 |
| --- | --- | --- | --- |
| Roger Linn Design 3.10e | [English](stock-310e.md) · [中文](stock-310e.zh-CN.md) | [164 records](stock-310e.csv) | Research only / 研究资料 |
| Akai 2.14 | [English](stock-214.md) · [中文](stock-214.zh-CN.md) | [131 records](stock-214.csv) | Research only / 研究资料 |
| Vimana 3.15B5 | [English](stock-b5.md) · [中文](../research.md) | [512 records](native-functions.csv) | [SYS, examples and MAME MCP](../compatibility.md) |

The newer research profiles cover native landmarks, RAM fields, observed
workflows and unresolved questions. They do **not** enable the B5 SYS builder,
example disks, `romprep` or MCP boot workflow on those systems. The port
experiments used separate software. No extension binary is included.

新增的两套资料记录原生入口、RAM 字段、测试现象和未知项。随包的构建器、示例盘、
`romprep` 和 MCP 启动流程仍限定于 3.15B5。移植实验使用了另写的程序，工具包不附带那些程序。

## Look up a result · 查资料

Run from the repository root. Without a selector, queries keep the original
B5 JSON format. Select one system at a time. A missing entry means only that
this index has no match. Use `--limit` for more than 20 results.

在仓库根目录运行。默认查 B5，保留原来的 JSON 格式。一条命令只查一个版本。
无结果只表示当前索引未收录。默认最多列出 20 条，可用 `--limit` 调整。

```sh
python3 -B -m tools.research --system 3.10e 244B:0686
python3 -B -m tools.research --system 3.10e swing --evidence CPU-OBSERVED
python3 -B -m tools.research --system 2.14 05F4:A656
python3 -B -m tools.research --system 2.14 "Sequence" --limit 40
python3 -B -m tools.research --system 2.14
python3 -B -m tools.research --rom /path/to/combined.bin
python3 -B -m tools.research --rom /path/to/combined.bin PCM
```

`--rom` reads a local 262,144-byte combined CPU image, checks its full SHA-256
and selects the matching profile. It rejects a wrong size or unknown digest.
It never uploads, writes or runs the image. Use `--system` **or** `--rom`.
Both accept an optional query. Without a query they return the profile,
including `tools_runtime_supported`. A ROM match identifies the firmware,
not the model badge, RAM expansion or SCSI hardware.

`--rom` 只在本机读取 262,144 字节的合并 CPU 镜像，按完整 SHA-256 识别版本。
长度或指纹不符即拒绝，不上传、不写入、不执行。`--system` 与 `--rom` 二选一。
省略查询词可查看版本信息及 `tools_runtime_supported`。ROM 指纹不能确定机型、内存扩展或 SCSI 硬件。

## Read the index · 读懂索引

- Address queries match **exact** ROM or runtime locations, including RAM data.
  Use five hex digits, `0x` notation or `segment:offset`. Physical address =
  segment × 16 + offset. A range interior is not a separate entry.
- `kind` separates entries, call sites, interrupt paths, data, RAM, boot
  landmarks and relocated code. For **data** the segmented column gives a
  data address. `UNKNOWN` means that the particular field was not established
  or does not apply. No field grants permission to call a routine.
- `b5_reference` is a comparison address in the B5 image or B5 RAM.
  It is excluded from address matching. A correspondence does not transfer
  arguments, registers, locks or return conventions. `reference` points into
  the matching handbook, relative to this directory.
- Keyword search covers English annotations, including record kind and
  handbook section. With no ROM, the tool trusts the version you select.

按物理地址或段地址精确查找，支持 ROM、重定位后的 RAM 和数据字段。区间中间的任意字节
不会自动匹配。`kind` 区分入口、调用位置、中断、数据、启动节点及重定位代码。
数据行的段地址表示数据位置。`UNKNOWN` 表示未确定或不适用。
`b5_reference` 只供对照，不参与地址匹配，也不能据此套用 B5 参数、锁或返回约定。
`reference` 是相对于本目录的手册章节。关键词使用英文，例如 `PCM`、`Sequence`、`MIDI`。

| Evidence / 证据 | Scope / 含义 |
| --- | --- |
| `ROM-SCOPED` | Static ROM or native field mapping. No free-standing call test. / 静态定位或宿主字段映射。 |
| `STATIC-CANDIDATE` | Tentative association. / 候选对应关系，仍待确认。 |
| `CPU-OBSERVED` | Native computation or branch exercised in an isolated CPU fixture. / 隔离 CPU 验证的计算或分支。 |
| `MAME-STOCK` | Behavior observed in a stock control. / 原厂对照组的模拟器现象。 |
| `MAME-PROBE` | Observed during a diagnostic SYS or its startup path. / 诊断 SYS 或启动路径中的观察。 |
| `MAME-PORT` | Observed in a separate extension experiment, possibly using modeled inputs. / 独立扩展实验，可能包含模拟输入。 |
| `WRAPPER-OBSERVED` | Existing B5 Tools wrapper exercised in its documented context. / 已有 B5 封装在指定场景下运行过。 |

A row classifies its **observation**, not every instruction at the address.
For example, stock playback demonstrated a Pad alias. The location of the mask
comes from static analysis. No new row represents a supported API or physical
hardware acceptance. Only the [B5 API guide](../api.md) defines Tools calls.

证据等级针对该条观察。例如原厂对照组验证了 Pad 映射重合，掩码位置由静态分析确定。
新增条目均不代表可随意调用的 API 或实机验收。正式接口以 [B5 API 手册](../api.md) 为准。

## ROM identity · 镜像身份

| System | SHA-256 of combined CPU ROM |
| --- | --- |
| 3.10e | `951f1d702daa235e74a44246ab7a015b3acc41b42a5e47ddc19eec1faefa9c9f` |
| 2.14 | `b283eaf6fd13892c15bd2d2081d9520c0a94d3333218ebaf431e9e593ce1a165` |
| 3.15B5 | `8995715f6297a7e42ddf8f0552d8c2c28d025776ce83a3aa885b1516e717bee9` |

Each CPU image spans `C0000–FFFFF`. Each byte lane contains 65,536 bytes.
The four CRC32 values below identify **logical lanes** in the studied dumps.
Interleave even and odd bytes within each half, low half first. Numbers in
parentheses are file numbers in those source sets. Labels on other sets
may differ. They are not installation or chip-placement instructions.

每版 CPU 镜像覆盖 `C0000–FFFFF`。四列分别是四条逻辑字节通道的 CRC32，每条 65,536 字节。
每个半区内偶、奇字节交错，先低半区再高半区。括号仅为研究样本的文件编号。
请用校验值核对，勿按编号推断其他文件或机器的插槽位置。

| System | C0000 even / 偶 | C0001 odd / 奇 | E0000 even / 偶 | E0001 odd / 奇 |
| --- | --- | --- | --- | --- |
| 3.10e | `A238B841` (2) | `43B67F42` (4) | `D7EBE413` (1) | `2BF6C07A` (3) |
| 2.14 | `62A3DA24` (3) | `63EB7C2D` (4) | `6A452666` (1) | `0CB5D810` (2) |

## First comparison · 开发前先对照

| Item / 项目 | 3.10e | 2.14 | 3.15B5 |
| --- | --- | --- | --- |
| Stock floppy name / 软盘文件名 | `*.SYS` | `SYSTEM.SYS` | `*.SYS` |
| Load phase / 装载阶段 | Native startup / 原生启动中 | Before application init / 主程序初始化前 | Native startup / 原生启动中 |
| Probe entry / 探针入口 | `0500:0000` | `02FE:0000` | `0500:0000` |
| Entry SS:SP / 入口栈 | `0040:45B4` | `0000:2FDC` | `0040:45B4` |
| Native DS / 运行数据段 | `049E` | `05F4` | `049E` |
| Sequence base / 音序起点 | `2000:69C0` | `1000:E970` | `2000:6380` |
| Sequence limit field / 音序上界字段 | `DS:5930` | `DS:9B92` | `DS:59AC` |
| Sound table / 音色表 | `DS:AB27` | `DS:A656` | `DS:ABA3` |
| Descriptors × bytes / 槽数 × 字节 | 128 × 36 | 34 × 59 | 128 × 36 |

Entry values refer to the tested MZ headers. The stock empty Sequence top was
`7000:FFFE` in all three cases. **Never infer a free allocation from this
table.** Validate the live extent, edit state, active DMA and ownership first.

入口值只适用于所测 MZ 头。三版空机音序上界同为 `7000:FFFE`，并不代表尾部可直接占用。
实际开发须重新检查已用范围、编辑状态、DMA 和内存归属。

See also the [520 Timing Correct CPU observations](timing-correct.csv),
[comparison notes](stock-310e.md#timing) and [source review](../provenance.md).
