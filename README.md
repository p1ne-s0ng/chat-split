# Chat Split

English · [简体中文](README.zh-CN.md)

**Start a new Codex chat at the moment you changed topics.** Pick one of your messages and a destination workspace. The new chat includes that message and the visible conversation that followed. The original stays intact.

> **Windows · 4.1.0-alpha.5 · Chinese interface**
>
> This build writes sessions only with Codex CLI **`0.179.0-alpha.5.1`**. It relies on an internal session format. Check your version before installing.

## What gets copied?

Imagine you finish writing meeting notes and start designing a reading app in the same chat. Three turns later you realize the app belongs in a different project.

| Turn | Your message | Original | New chat |
| --- | --- | :---: | :---: |
| 1 | Organize this week's meeting notes. | ✓ | |
| 2 | Group action items by owner. | ✓ | |
| **3** | **Help me design an offline reading app.** | ✓ | ✓ |
| 4 | Start with highlights and search. | ✓ | ✓ |
| 5 | Search needs to support Chinese. | ✓ | ✓ |

Choose turn 3 and the reading project. The new chat includes the replies too. You can scroll back or ask *“How should we test Chinese search?”* without bringing the meeting notes along.

| 1 · Pick the first message to keep | 2 · Check the estimate and pick a workspace |
| --- | --- |
| [![Turn 3 selected in the Chinese message picker](docs/step-1.png)](docs/step-1.png) | [![Reading project selected, with three turns retained](docs/step-2.png)](docs/step-2.png) |

Screenshots use fictional conversations and folders. **Clicking a destination immediately creates the branch.** Use `上一步` to go back or `Esc` to cancel before that click.

## Try it with sample data

Use PowerShell on Windows with Git, Python 3.14 including Tk, and `codex.exe` on your PATH. You can also download and extract the repository ZIP instead of cloning.

```powershell
git clone https://github.com/p1ne-s0ng/chat-split.git
cd chat-split
python -c "import sys, tkinter; print(sys.version, tkinter.TkVersion)"
codex --version
```

If the CLI version matches the one above, run `.\Demo.cmd`. The demo uses a temporary Codex profile, a local mock model and ten fictional exchanges. Select **USER-005** and **B**. The test reopens the branch and checks that the next request contains both sides of turns 5–10 in order. It also checks that splitting sent no model request.

Use only the demo projects. Test data stays in a `split-test-*` folder under the system temp directory.

## Use your own chat

Run commands from the repository root. Start with an existing workspace and a non-sensitive conversation.

### Manual picker

```powershell
python -I -B plugins/reverse-branch/branch.py --manual
```

Select a local, unarchived chat, then the starting message and destination. Type in the search box to filter each list. This path works without installing a hook.

### Optional in-chat command

```powershell
codex plugin marketplace add .
codex plugin add reverse-branch@split-local
```

Review the [hook configuration](plugins/reverse-branch/hooks/hooks.json) and [entry point](plugins/reverse-branch/branch.py). In **Settings → Hooks** or CLI `/hooks`, review and trust the `UserPromptSubmit` hook if you want this shortcut. Updates may require another review.

Send **`::split`** or **`：：split`** on its own. A blocked submission is expected when the hook intercepts the command. The picker opens on the current chat when it can identify it. Otherwise it asks you to choose a source. If the hook is disabled or untrusted, the command may reach the model as ordinary text.

To uninstall the plugin and its local marketplace registration, run the following commands. Skip the second command if you still use that marketplace.

```powershell
codex plugin remove reverse-branch@split-local
codex plugin marketplace remove split-local
```

## Privacy and limits

- **Prompt access.** An enabled hook receives every submission. Ordinary prompts pass through without being logged by Chat Split. Disable the hook to avoid this check entirely.
- **Context.** Splitting runs locally. Continuing the chat can send copied text to your configured model and consume context. Long histories may be compacted. The estimate counts roughly four ASCII characters or one other character per token and excludes tool traffic.
- **Files.** Attachments become placeholders. Files, tool output, permissions and running tasks stay behind. Check the selected text for sensitive information before switching projects.
- **Storage.** Chat Split writes a new plaintext session file and uses Codex App Server to register and verify it. It reads desktop project mappings when available. It does not edit the desktop settings database or rewrite the source chat.

## Troubleshooting

| Symptom | What to do |
| --- | --- |
| A new folder is missing from the picker | `＋ 新建工作区` creates a folder. Add it in the Codex sidebar, return to the picker and click `刷新` (Refresh). Cancelling leaves the folder in place. |
| One project appears on several rows | Each root directory has its own row. Check the path before clicking. |
| The branch is missing from the sidebar | Check recent chats and the destination first. Desktop membership may need manual assignment even after backend verification. Avoid creating a duplicate. |
| The CLI version is rejected | This release stops before writing on unverified versions. Include the CLI version and redacted error when reporting an issue. |

## Development

Run `python -B tests/test_split.py` for the isolated end-to-end test. Additional checks cover [project mapping and history](tests/test_features.py), [picker clicks](tests/test_ui.py), [window startup](tests/test_entry.py) and [native history APIs](tests/test_native.py). The last probe checks whether the same history is both visible and available to the model.

Next priorities are reliable sidebar placement and wider CLI compatibility. Cross-agent transfer is exploratory. This build supports local Codex chats only.

[Codex plugins](https://developers.openai.com/plugins/build/plugins) · [Hooks](https://learn.chatgpt.com/docs/hooks) · [App Server](https://learn.chatgpt.com/docs/app-server)

## License

Chat Split is available under the [MIT License](LICENSE). Copyright © 2026 p1ne-s0ng.
