# Chat Split 4.1 Alpha 5 · 反向分支

Windows 实验版。选一条用户发言，把从这里开始的双方可见文字带入新的工作区聊天，保留原聊天。需要 Windows、Python 3.14（含 Tk）和 Codex CLI。当前写入仅允许隔离测试已覆盖的 CLI 0.179.0-alpha.5.1。后续版本需重新验证并更新兼容列表。

## 入口

- 手动使用时，无须启用 Hook。在可以找到 codex.exe 的终端中进入项目根目录，运行 python -I -B plugins/reverse-branch/branch.py --manual。手动方式读取本地聊天列表标题或预览，仅在选择后读取该聊天历史。
- 可选插件来源为 Chat Split Lab，插件为 reverse-branch@split-local。使用 Codex CLI 在项目根运行 codex plugin marketplace add . 和 codex plugin add reverse-branch@split-local。要启用指令，请在设置的 Hooks 页或 CLI /hooks 中审核 UserPromptSubmit。要完全避免普通消息触发程序，请禁用这个钩子，手动入口仍可用。插件卡片本身没有直接启动窗口的按钮。
- 钩子接触每次提交的文字。非匹配消息直接放行，不记录内容。仅单独发送 ::split 或 ：：split 时启动独立选择窗口。提交会被拦截，选择窗口无自动关闭倒计时，用户可按 Esc 取消。若宿主终止子进程，请改用手动入口。未启用或未信任时不要发指令，以免作为普通消息发送。

## 选择和创建

已有工作区按桌面端映射匹配。插件只读当前配置的桌面项目和编号映射，不写设置数据库。多目录项目每个目录显示一行，未映射的后台项目不显示。没有桌面设置库的 CLI 环境只列已有后台项目，重复项无法确定时停止。

选择「＋ 新建工作区」并命名后，只新建文件夹。请在 Codex 侧边栏添加该文件夹，回到选择窗口点击「刷新」，再点目标项目。取消会保留文件夹。分支完成后仅验证后台归属和消息，桌面端可能仍需手动归入项目。

文字估算按 ASCII 每四字符约一个 token、其余每字符约一个计算。只比较可见文字，不含系统提示、工具、压缩、缓存、附件或实际分词差异，不代表实际费用。创建分支不主动请求模型。续聊会将所选文字作为历史提交给模型，超长内容可能压缩。文件和图片仅占位，工具输出、原会话权限和任务状态不复制。跨项目转入前注意隐私。

## 可靠性和验证

本机测试中，thread/inject_items 和 thread/resume(history) 能提供模型历史，重开后 thread/turns/list 未返回对应轮次。为保留翻阅能力，目前仍需生成新会话内部记录。完整写入临时文件并刷盘后在同目录重命名，再通过 App Server 核验项目、路径与消息。没有改写原会话或直接编辑数据库。登记后若核验失败，先检查目标项目，避免重复创建。桌面端刷新、外部进程寿命和界面展示仍需实机验收。

双击 Demo.cmd 在隔离环境试用，使用虚构消息和本机回环模拟服务。不要输入私人资料或选用真实资料目录。分别以 python -B tests/文件名 运行 test_native.py（官方接口探测）、test_ui.py（点击）、test_entry.py（独立窗口）、test_split.py（冷启动和模型输入）、test_features.py（手动、全角、多目录、新建与兼容检查）。测试配置存放在系统临时目录 split-test-*。

参考 [插件](https://developers.openai.com/plugins/build/plugins)、[Hooks](https://learn.chatgpt.com/docs/hooks)、[App Server](https://learn.chatgpt.com/docs/app-server)。

4.1 Alpha 2 先分页读取轮次，失败后按消息重新读取。自动定位失败时展示来源选择。Hook 等到窗口显示才返回打开提示。
