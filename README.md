# GPULook

**0.10.0** · Compare workloads offline with `python -m gpu_sentinel budget docs/profile-example.json --target 80 --reserve 512 --workload 3584 --workload 4096`. The two workloads fit 8 and 5 of 10 recorded samples. Exit 1 if any misses the target. Each requirement excludes the reserve. Results distinguish insufficient memory from unavailable samples.

Let a render wait until you finish playing. GPULook checks NVIDIA load, free VRAM, temperature and running apps before it starts your next command. It runs locally on Windows and Linux.

## Offline memory budget · 0.9.0

    python -m gpu_sentinel budget docs/profile-example.json --target 80 --reserve 512

The synthetic example gives 3,584 MiB for 8 of 10 observations. At 50% the budget rises to 7,680 MiB. Unknown, busy and warming samples stay in the denominator. The calculation uses the lower edge of each 256 MiB bucket and requires a positive workload after reserve. Exit 1 with a null maximum means the requested coverage is unreachable. Exit 2 means invalid input. The histogram cannot establish continuous availability or predict future load. This command reads an existing profile offline and never starts a workload.

**[Download the source ZIP](https://github.com/KivancKaz/gpulook/archive/refs/heads/main.zip)** · [Türkçe rehber](docs/TR.md) · [MIT license](LICENSE)

![GPULook dashboard showing simulated GPU usage and a health report with five available readings](docs/dashboard.png)

*Demo data. The health check reads available sensors without running a stress test. It cannot estimate remaining GPU life.*

## Would shorter render batches have helped?

Open **Thresholds → Idle window lab**. Set the duration of one job and the grace period. Change the three sliders to replay up to 900 readings from the current card in this tab. The panel compares whole jobs with jobs that can save progress exactly halfway.

For example, two separate 35-second windows with five seconds of grace each leave two 30-second slots. A 60-second job fits zero times. Two resumable 30-second chunks fit once together. A lone sample adds no time. Missing values, failed thresholds, reversed clocks and gaps over eight seconds break a window. The calculation only counts time between passing samples.

This experiment assumes zero checkpoint overhead and no change to the GPU load from the hypothetical work. It excludes process and night rules, never starts or splits a real task, and does not predict future availability. The new panel uses Turkish or English, with English fallback.

[Explore three design experiments](docs/EXPERIMENTS.md)

## Replay GPU availability in TokenSpare

GPULook was previously called GPU Sentinel and QueueGlide. Update TokenSpare to read the new `gpulook.v1` export. Older `queueglide.v1` files remain readable there. Existing `gpu-sentinel` commands, Python imports and signal files still work. Installing the current package also provides the `gpulook` command.

Run this before loading a local model, while using the computer normally. It samples one GPU for about five minutes and creates a new file in the current directory. Choose an unused filename.

    python -m gpu_sentinel profile --gpu 0 --samples 60 --interval 5 --grace 30 --output availability.json

Open [TokenSpare](https://github.com/KivancKaz/tokenspare), load your usage data and choose **LocalLens → GPULook replay → Import profile**. You can also use **Try example** without an NVIDIA GPU.

The profiler runs the local checks without launching jobs or sending notifications. Each sample is classified as unknown, blocked, waiting through the grace period or eligible. A gap over ten seconds restarts the grace period. Eligible readings are grouped by free MiB rounded down to multiples of 256. The saved file contains counts only, without sample order, timestamps, hardware identifiers or process names. Aggregate availability can still reveal usage patterns. Keep the file local.

Use 1–3,600 samples and a 1–9 second interval. The defaults are three samples at five-second intervals, with zero grace unless configured. Use `--config` to apply your queue policy. Omit `--output` for JSON on stdout. Exit code 2 with an all-unknown profile means no usable readings. A profile cannot grant permission to start a job.

## Appearance

![Six additional dashboard themes using simulated readings](docs/themes.jpg)

Choose a theme in the header. The original green design remains available alongside six new palettes: Black/Blue, Black/White, Black/Yellow, White/Blue, White/Black and White/Gold. The selection survives page reloads while a dashboard server is running. To specify an initial theme for a new server, use, for example:

    python -m gpu_sentinel dashboard --theme light-blue --lang en

Use dark-blue, dark-white, dark-yellow, light-blue, light-black, light-yellow or original. Warning and ready indicators retain their own colors.

## Explore the dashboard

- Switch between GPU load, VRAM, temperature, power, CPU and RAM over 2, 10 or 30 minutes. Tap the graph or focus it and use the arrow keys to inspect a reading. Escape clears the cursor. Gaps indicate missing readings or an interruption longer than eight seconds.
- Compare each reading with the threshold beside it. The Events tab separates local previews from decisions reported by a connected `watch` process.
- In Thresholds, download the current sliders with **settings.json ↓** or restore them with **settings.json ↑**. Import accepts `max_load`, `min_free`, `max_temp` and an optional matching `gpu`. Advanced policies stay in the CLI. Loading a file only changes the preview.
- CSV includes up to 900 recent samples regardless of the visible range. Switching cards or reloading clears chart history.

## Try it in a minute

Extract the ZIP and open a terminal in the extracted folder. The core requires Python 3.10 or newer. No account or Python dependencies are needed. The demo works without NVIDIA hardware.

    python -m gpu_sentinel dashboard --demo --lang en

For live monitoring, install an NVIDIA driver with nvidia-smi and run the following commands.

    python -m gpu_sentinel doctor
    python -m gpu_sentinel dashboard --lang en

On Windows you can double-click DEMO.cmd, DOCTOR.cmd or START.cmd. The menu at the top of the panel offers 50 languages. Keep the local dashboard address private. Use Ctrl+C in the terminal to stop monitoring.

## Protect a queue

    python -m gpu_sentinel run --config settings.example.json -- python -c "print('Ready')"

Replace the part after -- with your own trusted command. The example policy needs three uninterrupted minutes of spare capacity. Run the check before each short task. A game starting after admission will not suspend an active job. A selected GPU index identifies the sensor. Configure your workload to use the same device.

For a long-lived queue, start these in separate terminals from the same directory.

    python -m gpu_sentinel watch --config settings.night.json --signal queue.sentinel.json
    python -m gpu_sentinel dashboard --lang en --signal queue.sentinel.json

**Upgrade to 0.5.1 or later before using --signal with status, wait or run.** Earlier versions accepted the argument without enforcing the watcher's decision. Verify the installed copy with `python -m gpu_sentinel --version`.

A worker can use the signal directly. Run this from the same directory while the watcher is active.

    python -m gpu_sentinel status --signal queue.sentinel.json
    python -m gpu_sentinel run --signal queue.sentinel.json -- python -c "print('Ready')"

The watcher and local checks must both permit the job. A busy watcher or a remaining grace period resets the local streak. A missing, expired, stopped or mismatched signal returns code 2 without launching. The signal is checked again immediately before returning permission. This does not reserve a GPU or stop jobs already running. Use the same --gpu index in both terminals.

The watch row shows the actual signal. The preview uses separate sliders. Your worker must check the signal before each job.

    from gpu_sentinel.scheduler import permitted

    if permitted("queue.sentinel.json", gpu=0):
        print("Start one short job")

Signals expire after eight seconds. Use a trusted local directory and one writer per signal path. The example night profile holds new work between 23:00 and 07:00 when power exceeds 90 W, fan speed exceeds 45%, or either reading is unavailable. It does not change hardware settings.

## Troubleshooting without uploading logs

    python -m gpu_sentinel doctor --config settings.example.json --directory .

Doctor tests the signal directory using a temporary file and prints local JSON. It omits paths, computer names, process names, credentials and raw exceptions. Review the output before sharing. An exit code of 1 means at least one check failed.

| Code | What to check |
|---|---|
| NVIDIA_SMI_MISSING | Run nvidia-smi in the same terminal. Check the driver and PATH. |
| GPU_XML_UNAVAILABLE or GPU_CSV_UNAVAILABLE | Check the card index with nvidia-smi -L and try --gpu 0. |
| TEMP_UNAVAILABLE | The XML report has no usable core temperature. Inspect the driver output locally. |
| CONFIG_INVALID | Check JSON keys, types and file access. |
| SIGNAL_DIR_UNWRITABLE | Select a writable local folder with --directory. |
| PROCESS_LIST_UNAVAILABLE | Verify that tasklist on Windows or ps on Linux works. |

## More options

- [Optional desktop widget](docs/TRAY.md) requires the tray extra. Try python -m gpu_sentinel tray --demo --lang en after installing it.
- [Daily activity and VRAM retention](docs/ANALYTICS.md) describe session counters and their limits.
- [HTTPS queue hooks, Telegram and Discord](docs/HOOKS.md) require explicit configuration. They are off by default.
- [Contributing and tests](CONTRIBUTING.md) explains how to reproduce the checks.

**Validation scope.** Linux, simulated GPU transitions, browser layout and Python packaging have automated checks. Physical NVIDIA readings, the Windows tray and live notifications still need field testing.

## CLI

From the extracted directory, use python (or py -3 on Windows).

    python -m gpu_sentinel status
    python -m gpu_sentinel wait --gpu 0 --min-free 8192 --block MyGame.exe
    python -m gpu_sentinel run -- python -c "print('Ready')"
    python -m unittest -v

Optional installation with pip install . adds gpulook and the legacy gpu-sentinel and queueglide aliases.
Status returns 0 for ready, 1 for busy and 2 for unknown. Wait and run
require three consecutive ready samples five seconds apart by default.
Busy resets the count. Unknown aborts immediately. Deadline is 600 seconds
and a probe in progress can delay the return. Wait failure returns 2.
Run passes through the child exit code. Read JSON diagnostics on stderr
for wait/run and stdout for status.

Default policy for GPU 0 requires load ≤15%, free VRAM ≥4096 MiB and
temperature <70°C. Tune with --max-load, --min-free and --max-temp.
Use --interval and --timeout in seconds and --samples for the streak.
Default blocked process names are cs2, gta5, gta5_enhanced,
valorant-win64-shipping, fortniteclient-win64-shipping, blender, ffmpeg and comfyui.
Repeat --block to add names. Matching ignores case and .exe.
Linux process names can be truncated, so long names also match a 15-character prefix.

## Cooperative scheduling

Call once per short unit of work. Only run trusted commands with permission.
Examples for locally installed tools, each started independently:

    python -m gpu_sentinel run -- blender -b scene.blend -f 1
    python -m gpu_sentinel run -- ffmpeg -n -i input.mp4 -c:v h264_nvenc output.mp4
    python -m gpu_sentinel run -- ollama run local-model "Hello"

Python API example for a queue where each item is a callable:

    from gpu_sentinel import Policy, wait_ready

    def dispatch(queue):
        policy = Policy(min_free=8192)
        for job in queue:
            if not wait_ready(policy, samples=3, interval=5, timeout=300):
                return False
            job()
        return True

This prototype does not interrupt running jobs or reserve the GPU.
A game may start after the check. Use one dispatcher and short jobs.
The GPU index selects the sensor only. Configure each app to use the same device.
Process visibility and the name list are limited. CPU and system RAM are
not checked. This is not a substitute for separate permission or host checks.
No MCP server or background service is installed.
