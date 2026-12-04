# StudyTutor — Open WebUI Edition (0.5.0)

[Русский](README.md) · [English](README.en.md) · [Download for Apple Silicon](https://github.com/danilfg/mac-m1-8gb-school/releases)

A local school and coding assistant for MacBook Air M1 / 8 GB. Uses original Open WebUI and a separate moderated gateway. Models, OCR and document retrieval run locally; only explicitly requested search topics are sent to the search provider.

**Experimental prerelease.** Not a certified parental-control product. The complete model installation, inference and access restrictions must be verified on the child's Mac before use.

## Cross-platform edition 0.5.0

| Platform | Release asset | Recommended RAM |
|---|---|---|
| macOS Apple Silicon | `StudyTutor-macOS-arm64.zip` | 8 GB+ |
| macOS Intel x64 | `StudyTutor-macOS-x64.zip` | 16 GB+ |
| Windows x64 | `StudyTutor-Windows-x64.exe` | 16 GB+ |
| Linux x64 (Ubuntu 24.04 or compatible) | `StudyTutor-Linux-x64.tar.gz` | 16 GB+ |

[Releases](https://github.com/danilfg/mac-m1-8gb-school/releases) · [Universal build](https://github.com/danilfg/mac-m1-8gb-school/actions/workflows/release-universal.yml)

Release 0.5.0 is published after successful build checks. Apple Silicon retains the native non-Docker setup. Other platforms use CPU inference in Docker (no CUDA/Vulkan yet); 8 GB is experimental. Windows ARM is not supported yet.

1. Install and start [Docker Desktop](https://docs.docker.com/get-docker/) (Windows / Intel Mac), or Docker Engine with Compose (Linux). Windows requires Linux containers, usually WSL 2.
2. Download the matching 0.5.0 release asset once published; verify its SHA256. Run the EXE, extracted Mac app or Linux binary. Builds are not commercially signed or notarized.
3. Choose language and model (2B for low memory, 4B for 16+ GB). Allow 30/32 GiB free disk space, plus 1 GiB for optional VS Code. Docker storage must have sufficient space.
4. Enter a local parent email and password of at least 12 characters. Click Install / update. The wizard builds the gateway, downloads Open WebUI and weights, starts services and verifies the administrator login. Bootstrap credentials are cleared from container configuration after verification. Thonny / VS Code selections show links for separate installation.
5. Create a separate non-admin student account and verify restrictions. Only the parent should have Docker access. Do not expose ports or grant the child Docker group membership.
6. Subsequent app launches open the chat if services are running. Use `--setup` to reopen the wizard. A student can use a shortcut to http://127.0.0.1:8080/ while the parent's Docker service is running.

For diagnostics use `docker ps` and `docker logs --tail 100 studytutor-gateway-1` or `studytutor-webui-1`. With a repository checkout use `docker compose -f portable/compose.yml ps`. Do not delete volumes if you want to retain chats and weights.

## Install — native Apple Silicon app

1. Download StudyTutor-macOS-arm64.zip from Releases and extract it. Verify the SHA256 checksum if desired.
2. Open StudyTutor.app from the parent's macOS administrator account.
3. Select English in the language picker (Russian is the default).
4. Select the lightweight 2B model or the higher-quality 4B model, plus optional Thonny / VS Code.
5. Check available disk space and click Install. The Terminal shows downloads and prompts for administrator credentials; do not run the whole installer as root.
6. Once installed, sign in to Open WebUI using the local parent credentials created during setup.

![Native English installer](docs/screenshots-v04/02-installer-en.png)

![Native Russian installer](docs/screenshots-v04/01-installer-ru.png)

Screenshots are captured from the actual native app on a macOS CI runner with a synthetic disk-space value. This release is ad-hoc signed, **not Apple-notarized**. If Gatekeeper blocks it, review the archive and use System Settings → Privacy & Security → Open Anyway for this trusted application only. Do not disable Gatekeeper globally.

The wizard requires macOS 13+; Homebrew/dependencies may require newer versions. Internet is required to download packages and weights. Free space recommended: 20 GiB (2B) or 22 GiB (4B), add 1 GiB for VS Code. This is installation headroom, not the exact final size.

Alternative Terminal installation:

```bash
git clone https://github.com/danilfg/mac-m1-8gb-school.git
cd mac-m1-8gb-school
bash Install.command
```

## 0.5.1 — native installation progress

The Apple Silicon wizard shows five installation stages, actual downloaded model bytes and a percentage when curl reports a total. Other dependencies use an activity indicator. Terminal remains available for system sudo requests, Homebrew confirmations and diagnostics. Local parent credentials use dialogs and invalid entries are retried instead of aborting setup. A retry reuses downloaded weights and installed packages. The new screenshot is published by the release workflow after CI succeeds.

## After installation

The application is installed in Applications as ИИ-репетитор.app. Double-click to open the original Open WebUI at http://127.0.0.1:8080/. Both background services start at boot. To reopen the native setup wizard as parent:

```bash
open -a '/Applications/ИИ-репетитор.app' --args --setup
```

Open WebUI uses the chosen default locale; existing browser profiles may retain their language. Change it in Settings → Interface → Language. The tutor can answer in English or Russian. Some dependency messages and gateway errors may still be in Russian or English.

## Parent configuration

Create a separate standard macOS user account and a separate Open WebUI user (not administrator). In Open WebUI, confirm the only model provider is the local moderated gateway http://127.0.0.1:8765/v1. Disable tools, external connections, direct model access, API keys, code execution and other unmoderated access paths. Test using the child's account. Remove the bootstrap credential file after successfully signing in:

```bash
sudo rm -f '/Library/Application Support/StudyTutor/webui-data/bootstrap.json'
sudo launchctl kickstart -k system/tech.studytutor.webui
```

Create folders for Mathematics, English, Python, History, etc. Attach PDFs, text files and code through Open WebUI. Photos sent as JPEG/PNG data URLs are processed by local OCR; handwritten equations and diagrams may not be recognized correctly. Large files may exceed the context limit.

Run Python in Thonny or VS Code; the model does not execute code. To install the local coding extension, run once under the child's user account:

```bash
bash '/Library/Application Support/StudyTutor/Install-VSCode.command'
```

Select code in VS Code and use the extension commands for explanation, checking and hints.

## Web search and safety

Use a separate short message such as /search Python for loop or /поиск дроби. Only the search topic is sent to the search provider. Search results are restricted to the configured educational domains, then moderated. Built-in Open WebUI web search and tools are disabled by default.

Screen Time does **not** guarantee blocking requests made by the separate Python service or IDEs. Match the gateway allowlist in tutor.py to your approved sites, use appropriate network filtering and test Safari, Python, VS Code and the tutor separately. Keep the ports loopback-only. Do not forward them to the Internet. Qwen3Guard is an additional safety measure, not a guarantee of child-safe responses. Do not disable moderation to troubleshoot errors.

## Diagnostics

```bash
curl -fsS http://127.0.0.1:8765/health
curl -fsS http://127.0.0.1:8080/health
sudo launchctl print system/tech.studytutor.local
sudo launchctl print system/tech.studytutor.webui
sudo du -sh '/Library/Application Support/StudyTutor'
```

Check the actual model, moderation, upload behavior, permissions, memory and swap on the Mac before allowing independent use. The screenshot workflow uses a demo model gateway; it does not demonstrate real inference.

For more details, disk-space estimates, updating and complete removal, see the [Russian manual](README.md).
