# Contributing to Just Cat

For a bug report, include your Windows version, app version, display scale, steps to reproduce, expected behaviour and what happened. For an incorrect GPU reading, include the GPU model and the source shown under 互动设置. Crop screenshots to remove personal information.

## Where to make a change

| Module | Responsibility |
| --- | --- |
| justcat.py, menu.py | Startup, single-instance lock and tray controls |
| desktop_pet.py | Window placement, input and animation state |
| motion.py, art.py, quill.py | Timing, accessories and handwriting |
| behaviour.py | Trigger thresholds, priorities and cooldowns |
| monitor.py, system_state.py | Windows counters and local signals |
| sprites.py, assets/ | Sprite frames, face direction and recolouring |
| test_justcat.py, verify.py | Regression tests and offscreen smoke checks |

Keep a pull request focused on one behaviour. Add a regression test for a bug fix. Run both test commands in the README and describe any hardware-specific checks. For a new animation, show the start, transition and return to idle in a short recording. Use only artwork you can share under the project terms.

## 中文

反馈问题请注明 Windows 版本、程序版本、显示缩放、复现步骤和实际表现。GPU 数值异常时请附上显卡型号和「互动设置」里的数据源。截图请先遮住私人信息。

每次提交尽量只改一项行为。修复问题时请补充测试，并运行 README 中的单元测试和离屏自检。新增动作请展示起始、过渡和回到待机的过程。
