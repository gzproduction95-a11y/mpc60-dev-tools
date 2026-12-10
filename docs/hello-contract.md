# Stock B5 cold-start contract

A Tools SYS runs through the native cold-start file search on original
Vimana 3.15B5. Use the exact combined stock ROM identified in the
[research handbook](research/stock-b5.md). Builds and evidence target that
ROM, cold entry and the documented Tools media profile.

## Load and enter the page

The native loader places the SYS body at physical `05000h`. Tools uses a
32-byte MZ header and at most 1,024 bytes of body. The body contains the
bootstrap and the developer's page. The bootstrap checks the cold stack
and native return frames, the empty Sequence arena, and the selected
pool bounds before copying the page into its temporary lease.

The 1,536-byte lease sets the native Sequence end from `7000:FFFE` to
`7000:F9FE` and runs the page at `7FA0:0000`. The 3,072-byte graphics lease
sets the end to `7000:F3FE` and runs the page at `7F40:0000`. Its bitmap
starts at offset `0400h`. Both builds use the same cold SYS body limit.

After the copy, a 128-byte tail runs on the owned startup stack. It
restores exactly the overwritten native bytes from the machine's EPROM.
It then restores the native stack, sets up the NMI and Timer 1 vectors
and Timer 0, and transfers to the leased page in the native `DS=049E`,
`SS=144D` context. Keep the original frame and pair the page entry and
exit macros. See the [page developer guide](page-development.md) and
[foreground API](api.md).

## Return and ownership

Release any open display or sample resources before leaving the page.
The ordinary handoff returns the reserved Sequence space and transfers
to the stock continuation. The optional resident handoff keeps its
1,536-byte lease through the continuation. Its code and data have been
observed across native ALL load and Play/Stop in MAME. A cold reboot
restores stock Sequence capacity.

If the bootstrap sees an unexpected native state, its guard holds the
boot before copying the page or restoring native data. Recover by
removing the test disk and cold booting with the usual media. See the
[validation and memory budget](validation.md) for the observed limits,
physical evidence, and the status of pending checks.

## 中文说明

目标是让一个只有 Tools 源码、自己的 ROM 和通用构建工具的开发者，从源码复现独立 SYS，演示 LCD 和按键，再完成原生启动。

- 已验证的目标是原版 Vimana **3.15B5** 合并 ROM，其 SHA-256 见 `tools/build.py`。示例从冷启动原生 SYS 查找路径进入。其他 ROM 与从原生菜单热加载均需要各自验证。
- `boot.asm` 根据项目既有 G1／G2 启动合同编写。它检查冷启动段寄存器、原生返回帧、空音序池的边界和相关标志，再把池顶界从 `7000:FFFE` 暂调至 `7000:F9FE`，在 `7FA0:0000` 放入示例页面。临时预算是 **1,536 字节 SEQ RAM**；示例的采样 RAM 占用和退出后的常驻内存占用均为零。
- 原版加载器把 SYS 正文放到物理 `05000h`。恢复代码在已分配的 **128 字节启动栈尾段**执行，按实际正文长度从机器自己的 ROM 恢复原生数据，然后切回原生栈，恢复 NMI／Timer1 向量、Timer0 和中断屏蔽。构建只接受 **最多 1,024 字节**的启动正文。
- `page.asm` 通过原生 INT 43h 和原生文本、取键例程工作。退出时恢复池顶界，通过原有的 ROM 返回序列继续磁盘加载与 Main。入口保护失败时停在保护循环。恢复方式是取下测试盘后冷启动，因此这个示例仅作为已注明环境的测试候选。
- 设计资料来自项目已有的 stock B5 启动合同、面板键值映射、原生 LCD 调用记录和 MAME 启动观察脚本。HFE 独立解码器复用此前已有的 MPC60 工具源码。启动过程中从在机 ROM 读取恢复数据，构建过程中不会把用户 ROM 或 TAO／YANG 产物链接进构建结果。

此页描述原版 B5 冷启动合同。后续证据和兼容范围见 [整体验收范围](validation.md)。

图形示例可显式选择 3,072 B 临时租约，程序位于 `7F40:0000`，画布位于同段 `0400h`，上界按原生规则临时设为 `7000:F3FE`。提交正文仍受 1,024 B 上限。参见 [图形接口与使用条件](api.md#bitmap-graphics)。

驻留示例保留原 1,536 B 租约后接续原版启动。MAME 核对片段经过原生 ALL 载入、播放、停止后保留。驻留不会安装后台任务，重启恢复原版内存上界。
