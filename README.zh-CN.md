# Chat Split · 反向分支

[English](README.md) · 简体中文

**聊到一半换了话题，忘了新开聊天？** 选中换题时的那条发言，再点目标工作区。Chat Split 会把这条发言和之后双方的可见文字复制到新聊天，原聊天完整保留。

> **Windows · 4.1.0-alpha.5 · 中文界面**
>
> 本版依赖 Codex 内部会话格式，仅允许在 Codex CLI **`0.179.0-alpha.5.1`** 下写入。安装前请先核对版本。

## 从哪一轮开始保留？

假设你刚整理完周会记录，顺手在同一个聊天里讨论起了读书笔记工具。聊了三轮，才发现这部分应该放进另一个项目。

| 轮次 | 你的发言 | 原聊天 | 新聊天 |
| --- | --- | :---: | :---: |
| 1 | 帮我整理本周的例会记录。 | ✓ | |
| 2 | 把行动项按负责人分组。 | ✓ | |
| **3** | **换个话题，帮我设计一个离线读书笔记工具。** | ✓ | ✓ |
| 4 | 第一版只做书摘和搜索。 | ✓ | ✓ |
| 5 | 搜索要支持中文。 | ✓ | ✓ |

选第 3 轮，再选「读书笔记」。新聊天里可以向上翻阅这三轮的提问和回答，也可以直接问「中文搜索该怎么测试？」。前两轮的周会记录留在原聊天里。

| 第一步 · 选中换题时的发言 | 第二步 · 查看文字量估算，选择工作区 |
| --- | --- |
| [![在起点列表选中第 3 轮](docs/step-1.png)](docs/step-1.png) | [![选择读书笔记工作区，保留 3 轮](docs/step-2.png)](docs/step-2.png) |

截图使用虚构对话和示例目录。**点击目标工作区就会创建分支。** 点击之前，可以用「上一步」重选起点，或按 `Esc` 取消。

## 先用虚构对话体验

准备好 Windows、带 Tk 的 Python 3.14，以及能在 PowerShell 中直接运行的 `codex.exe`。有 Git 可以按下面的命令下载项目。也可以从 GitHub 下载 ZIP，解压后进入项目根目录，直接执行最后两条检查命令。

```powershell
git clone https://github.com/p1ne-s0ng/chat-split.git
cd chat-split
python -c "import sys, tkinter; print(sys.version, tkinter.TkVersion)"
codex --version
```

确认 CLI 版本符合要求后，双击 `Demo.cmd`，或在 PowerShell 中运行 `.\Demo.cmd`。

演示会建立独立的临时配置，用本机模拟服务生成十轮虚构问答。选 **USER-005**，再选项目 **B**。程序会重开分支，检查下一次请求是否只包含第 5 至 10 轮的双方文字、顺序是否正确，以及创建分支时是否调用了模型。

演示时请只选测试项目。测试数据保留在系统临时目录的 `split-test-*` 文件夹内。

## 用自己的聊天

以下命令均在项目根目录执行。初次使用建议选择一个已有工作区和一段不含敏感信息的对话。

### 手动选择

```powershell
python -I -B plugins/reverse-branch/branch.py --manual
```

依次选择本地未归档聊天、起始发言和目标工作区。每一步都可以在搜索框里输入关键词筛选。手动方式无需安装或启用 Hook。

### 在聊天里输入指令（可选）

```powershell
codex plugin marketplace add .
codex plugin add reverse-branch@split-local
```

先查看 [Hook 配置](plugins/reverse-branch/hooks/hooks.json)和[入口代码](plugins/reverse-branch/branch.py)。如果需要这个入口，在「设置 → Hooks」或 CLI 的 `/hooks` 中审核并信任 `UserPromptSubmit`。插件更新后可能需要重新审核。

在原聊天单独发送 **`::split`** 或 **`：：split`**。Hook 接管这条指令后，Codex 可能显示「已阻止此消息」。如果窗口已经打开，就可以继续选起点。无法定位当前聊天时，窗口会先请你选择来源。Hook 未启用或未获信任时，指令可能作为普通文本发送给模型。

如需卸载插件并移除本地市场登记，可执行以下命令。若仍在使用该市场，请跳过第二条。

```powershell
codex plugin remove reverse-branch@split-local
codex plugin marketplace remove split-local
```

## 隐私和使用边界

- **输入权限**　启用 Hook 后，每次提交的文字都会交给它检查。Chat Split 直接放行普通消息，不记录这些输入。想完全取消这项检查，可以禁用 Hook，改用手动入口。
- **上下文用量**　分支在本机创建。续聊时，所选文字会作为历史发给配置的模型，占用上下文，过长时可能被压缩。界面粗略按每四个 ASCII 字符或每个其他字符约一个 token 计算，不含工具调用，不能用来推算账单。
- **附件和权限**　图片、文件仅保留占位符。工具输出、项目文件、原会话权限和运行中的任务不会随分支迁移。跨项目操作前，请确认所选文字中没有不宜带入新项目的信息。
- **本地存储**　插件新建明文会话文件，通过 Codex App Server 登记并核验。桌面端项目映射可用时，插件会只读查询映射，不改写设置数据库或原聊天。

## 常见问题

| 遇到的情况 | 处理方法 |
| --- | --- |
| 新建的工作区没有出现在列表里 | 「＋ 新建工作区」只创建文件夹。先在 Codex 侧边栏添加该目录，再回到选择窗口点「刷新」。取消分支会保留已建文件夹。 |
| 一个项目显示好几行 | 多目录项目每个工作目录各占一行，点击前请核对路径。 |
| 侧边栏找不到新聊天 | 先检查最近聊天和目标工作区。即使后台已经核验，桌面端仍可能需要手动将聊天归入项目。请先查找，再决定是否重试。 |
| 提示 CLI 版本未经验证 | 本版会在写入前停止。反馈时请附上 CLI 版本和去除私人信息后的报错。 |

## 开发与验证

运行 `python -B tests/test_split.py` 进行隔离环境中的端到端测试。其他脚本分别验证[项目映射与历史读取](tests/test_features.py)、[界面点击](tests/test_ui.py)、[窗口启动](tests/test_entry.py)和[原生历史接口](tests/test_native.py)。最后一项分别检查聊天列表能否显示历史，以及模型能否读到这些历史。

下一步优先改善侧边栏归属和 CLI 版本兼容性。跨 Agent 迁移仍在探索中，当前版本仅支持本地 Codex 聊天。

[Codex 插件](https://developers.openai.com/plugins/build/plugins) · [Hooks](https://learn.chatgpt.com/docs/hooks) · [App Server](https://learn.chatgpt.com/docs/app-server)

## 许可证

Chat Split 采用 [MIT 许可证](LICENSE)。版权所有 © 2026 p1ne-s0ng。
