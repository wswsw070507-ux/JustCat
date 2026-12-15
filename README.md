# Just Cat · Windows 桌宠

[简体中文](README.zh-CN.md) · [Releases](https://github.com/wswsw070507-ux/JustCat/releases) · [Report a bug](https://github.com/wswsw070507-ux/JustCat/issues)

A little grey cat that lives on your Windows desktop. Its left ear gets darker as CPU load rises, its right ear tracks the GPU, and its fur follows memory usage. Hover over the cat for numbers.

![Just Cat pounces, pretends to work, catches a letter and launches a paper plane](preview.gif)

## Try it

Open **JustCat-2.0.exe** from the Windows release, or [run from source](#run-from-source). The menus are in Simplified Chinese. Right-click the cat or its tray icon.

| Try this | What happens |
| --- | --- |
| Sweep the pointer across its forehead twice | The cat leans into your hand. No click needed. |
| Wiggle the pointer just beside its face | It pounces, misses and tries to look busy. |
| Click or drag | Wake it up, make it jump or carry it to another monitor. |
| Start a large download or upload | Waves travel towards the left ear or away from the right. Sustained transfers can trigger a letter or a paper plane. |
| Return to an idle PC | You might catch the cat sleeping on the job. |

**做个动作** previews all 30 actions. **互动设置** controls automatic reactions, including audio and gestures. **回到主屏右下角** brings a lost cat back to the main display. **退出** quits. Start at login is optional and available in the packaged app.

## What stays on your PC

Just Cat runs offline. It reads system counters, cursor position, time since the last input, AC power status and the peak level of the default audio output. It does not record audio, read typed text or inspect packet contents. Preferences are stored per Windows user.

Network rates are estimates. VPNs and virtual adapters can affect them. GPU readings depend on Windows performance counters or NVIDIA NVML. You can still preview reactions manually if a sensor is unavailable.

## Run from source

Tested on Windows 11 with 64-bit Python 3.14 and PySide6 6.12. Run these commands in PowerShell at the repository root.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe justcat.py
```

## Test and build

```powershell
.\.venv\Scripts\python.exe -m unittest -v test_justcat
.\.venv\Scripts\python.exe justcat.py --self-test
.\build.ps1
```

The build script installs PyInstaller and the app dependencies, runs regression tests, packages the sprites and checks the resulting `dist\JustCat-2.0.exe` offscreen. FFmpeg is only needed for the optional video renderer in `tools/showcase.py`.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for the module map and how to reproduce a bug. Code and artwork terms are in [LICENSE](LICENSE). Third-party dependencies retain their own licenses.

## License

[MIT](LICENSE) for code and documentation text. The cat artwork, icon and previews are excluded. See [artwork terms](ARTWORK.md).
