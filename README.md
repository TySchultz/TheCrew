# ![TheCrew](assets/thecrew-banner.webp)

A Codex skill that brings two independent, read-only reviewers into your current coding session. **Fable** runs in Claude Code and **Neon** runs in the Antigravity CLI. The current Codex thread is the **Lead** and handles implementation, tests and decisions.

> $thecrew Trace why offline edits arrive out of order. Keep the server contract unchanged and check the fix against the tests.

Both partners get the same goal. They explore the codebase, compare findings and challenge each other on one local Markdown board. Either can investigate architecture, tests, implementation or anything else relevant. The Lead can keep working, ask follow-up questions and close both sessions when the work ends.

## Before you start

- Use a local Codex environment that can run long-lived shell processes. The helper uses Python 3.9+ and POSIX file locking. Development and live testing were on macOS. Native Windows is unsupported.
- Install and sign in to [Claude Code](https://code.claude.com/docs/en/quickstart) and [Antigravity CLI](https://antigravity.google/docs/cli/) with your own accounts. Both commands must be on the PATH available to Codex. The helper uses only the Python standard library. You supply your own CLI authentication.
- Check model access and usage limits. Running two sessions consumes usage on both accounts. Only use a project you are authorized to share with both providers.

```sh
python3 --version
claude --version
agy --version
```

The live check used Claude Code 2.1.331 and AGY 1.6.0. Older versions may lack the required streaming or permission flags. If you see an unknown flag, update the affected CLI and keep the read-only settings intact.

## Install

Choose **Code → Download ZIP** on GitHub and extract it, or clone the repository. From its top-level folder, copy the complete [skill folder](skills/thecrew) to your [personal Codex skills directory](https://developers.openai.com/codex/skills/).

```sh
dest="$HOME/.agents/skills/thecrew"
if [ -e "$dest" ] || [ -L "$dest" ]; then
  echo "TheCrew already exists. Review the installed copy before replacing it."
else
  mkdir -p "$HOME/.agents/skills" && cp -R skills/thecrew "$dest" && cp LICENSE "$dest/"
fi
```

Open a new Codex thread in the project you want to work on. Type `$thecrew` followed by your goal. Restart Codex if the skill does not appear. Install one copy per environment.

### Model selection

| Partner | Command | Default model | Optional environment variable |
| --- | --- | --- | --- |
| Fable | `claude` | `fable` | `THECREW_CLAUDE_MODEL` |
| Neon | `agy` | `gemini-4-neon-xhigh` | `THECREW_AGY_MODEL` |

If a default is unavailable, set the corresponding variable to a model ID supported by your account in the environment that launches the helper. The partner names stay the same. You can also ask the Lead to set the variable for a single run.

## How the board works

- The Lead shares a link to the local board. Both partners can find and read project files without requesting paths. Optional watched files trigger another review after 30 quiet seconds.
- Each partner sees the other's opening and can ask a follow-up. The helper limits automatic replies to prevent loops. Idle checks run locally.
- Hosts with background notifications alert the Lead when either partner posts. Other hosts check for posts between work steps.
- The Lead records the outcome, stops both sessions and verifies the board is marked closed. If the Lead is interrupted, use the following command from the same project root while the helper is running. Replace the example board path with the one printed at startup.

```sh
python3 "$HOME/.agents/skills/thecrew/scripts/board.py" stop "/path/to/board.md" "Review ended."
```

## Privacy

The helper limits Claude Code to read and search tools. For AGY it enables the sandbox and denies file writes, shell commands, MCP calls and URL reads or execution. The Lead is still able to edit and run tests. Use a trusted checkout and keep sensitive material out of the review workspace. Read-only access still lets the providers process filenames, code, prompts and discussion. Your CLI settings, sessions and provider retention policies still apply.

Boards live under `${CODEX_HOME:-$HOME/.codex}/boards/thecrew/`. Each private run folder contains `board.md`, including the absolute project path and discussion. During a session, `paths.txt` lists relative filenames so a reviewer without native search can find files. When Git is available in a checkout, the list uses tracked and non-ignored untracked paths. If Git cannot list files, the helper walks the project, skipping hidden directories and common generated folders. This fallback cannot apply Git ignore rules. The list is a discovery aid and does not restrict file access.

Normal shutdown removes the filename list. The board stays available locally. Keep boards, logs, CLI histories and prompt captures out of public commits. A forced termination can leave temporary files behind.

## Offline tests

Run from the repository root. The tests use temporary directories and simulated CLI responses. They need no accounts or network.

```sh
python3 -B -m unittest discover -s tests -v
```

## License

TheCrew is available under the [MIT License](LICENSE).
