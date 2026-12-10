# Stock B5 Audition example

The example loads one Sound from a floppy, plays it through the native
preview routines, and releases the Sound and owned voice before resuming
stock Vimana 3.15B5. The included fixture uses a one-second mono tone.
A default Audition disk contains `HELLO.SYS` and `TOOLDEMO.SND`.

```sh
python3 -B -m tools.build --rom /path/to/stock-b5.bin --hxcfe /path/to/hxcfe \
  --page examples/audition/page.asm --tone --out build/audition

python3 -B -m tools.smoke --rom /path/to/stock-b5.bin \
  --support-roms /path/to/support --build build/audition \
  --audition --out build/audition-smoke
```

The smoke test boots the generated HFE. To check playback of an existing
Sequence after the page hands back to native startup, add a user-owned
nonempty ALL with `--native-all /path/to/native-nonempty.ALL`. The test
uses a separate disposable IMG for that path.

Wait for `TEST SAMPLE READY` before pressing **Soft 1** to preview.
**Soft 2** stops the preview and **MAIN SCREEN** exits. During startup,
stock B5 can show file loading and normalization. A native SCSI search
can also appear after exit. The smoke test uses the displayed Cancel
control to continue to Play/Record.

The foreground example leases 1,536 bytes of Sequence RAM for its page.
Sample RAM and the temporary Sound entry are managed by the native
allocator. The preview tracks its native voice owner and rechecks ownership
when stopping it. See [native sample calls](api.md#native-samples) for the
call conditions and [validation](validation.md) for the observed scope.

## Use your own sample

Pass `--sample-wav path/to/sample.wav` instead of `--tone` when building the
Audition page. The WAV must be uncompressed mono signed 16-bit PCM at
44,100 Hz, with 1–44,100 frames. The builder keeps your PCM unchanged and
creates the native TOOLDEMO.SND expected by the example. For a separate
automated smoke test, also pass the original WAV to `tools.smoke --audition
--sample-wav path/to/sample.wav`. Use a sample close to one second whose
signal is strong enough to exercise the early-stop check.

A separate locally synthesized 330 Hz WAV passed HFE readback, stock B5
MAME preview, active stop and cleanup. It is test evidence for the import
path; the generated 440 Hz example remains the hardware-tested baseline.

## Prepare or inspect a reusable SND

Use the host tool when you want to keep an intermediate sample artifact:

```sh
python3.12 -B -m tools.sample from-wav sample.wav --out TOOLDEMO.SND
python3.12 -B -m tools.sample inspect TOOLDEMO.SND
```

It reports the PCM frame count and payload hash. The supported SND profile
uses the `TOOLDEMO` Sound name and the same mono, limited-length envelope
as the Audition example. Use `--sample-snd TOOLDEMO.SND` with the builder
or the Audition smoke test in place of `--sample-wav`. Preserve the
sample hash when sharing your build evidence.

## Read back the active DSP owner

Build the optional `examples/audition/voice-state.asm` with the same
Audition build and smoke commands above. Give this separate build its own
output directory and pass `--tone`. The page checks out-of-range slot
rejection before loading. A preview message appears after the page reads
the owner byte of the voice the native preview just created. See the
[DSP voice snapshot contract](api.md#dsp-voice-ownership-snapshot).

## 中文补充与历史记录

### 内存与原生接口

- 启动器检查已有的冷启动栈帧和空音序池，临时占用 1,536 字节音序内存。修正版 SYS 为 1,000 字节，其中 968 字节正文由启动器恢复原生覆盖区。
- 原生 SND 加载建立本次独占的 TOOLDEMO 条目，样本有 44,100 个 PCM 字。存在同名条目时，示例停留在不可用状态。结果依赖原版分配器实际使用的采样内存。
- 播放前要求原生声部空闲。原版试听使用 61h 或 62h 的合成声部归属，和 Sound ID 是两个不同的值。示例保存对应声部编号与归属，停止时重查归属后释放该声部。退出前删除本次加载的音色。
- 这是固定测试音调和冷启动上下文的示例。通用的 SND 导入、热态调用、并行声部管理、多个 ROM 和硬件时序各自需要独立验证。

## RC2 实机问题与修正

RC2 在一台原版 3.15B5 机器上冷启到了试听页。原版加载器读取 SND 并显示归一化，随后在没有按键时回到原生 Main。用同一张 HFE 在 MAME 复现，读盘结束后 3,001 个系统时钟节拍（约 30 秒）离开页面。RC2 的自动测试在 READY 出现时立即注入 Soft 1，未覆盖这段等待。

修正版取消了试听页的超时退回，并在原版加载器完成后重画整个页面。自动测试在 READY 后等待 3,300 个节拍才开始播放、停声和退页。MAME 中保留 READY 33 秒后，播放、主动停声、回到 Main、临时音色清理全部通过。另用独立的原生工程盘确认 PLAY START 和 STOP。修正版 HFE SHA-256 为 `a3db33979c9d28a05af20280f283033be43f9994f54a91dafa75a79e0be80119`。项目操作者已报告修正版的实机冒烟测试通过。见 [实机验收](hardware-acceptance.md)。

## RC2 历史模拟器验收

- 使用 MAME 0.289 的 `mpc60scsi` 驱动。测试记录来自实际 DSP 音频回调，起声窗口观察到峰峰值约 1.128845。STOP 后，已释放示例占用的声部，随后 96,000 个模拟输出样本的峰峰值为 0。
- 在原版启动续接点单独检查了声部归属表和音色表，试听归属已清除，TOOLDEMO 条目已删除。
- 原版加载测试 ALL 后回到 Main。PLAY START 让音序时钟由 2 推进到 12；STOP 后时钟稳定停在 20。
- 采样路线共启动 MAME 10 次。中间定位了原生读盘耗时、试听声部归属和模拟器输出直流偏置。第 9 次使用隔离沙箱和另加自备 ALL 文件的测试 IMG，第 10 次直接启动重建的 HFE 并通过播停和退出。SYS SHA-256 为 `fe24c49f8ecfeb32c4c6e7d299e2cf082a0cbbfb0ca7d93827b072226ec0af7d`，用例盘 SHA-256 为 `63b5041fa3e72fd3eb7f1c17b893d7fc433ff28a1afe2497e3612dde6e15e`。HFE SHA-256 为 `83962ca5de486a83e7ae19fc534c3fb0255823e4dcb5f826911eb980ad5d52ec`。这些是模拟器证据。
