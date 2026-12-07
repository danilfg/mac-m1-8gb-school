# StudyTutor — Open WebUI Edition (0.7.0)

[Русский](README.md) · [English](README.en.md) · [Download for Apple Silicon](https://github.com/danilfg/mac-m1-8gb-school/releases)

A local school and coding assistant for MacBook Air M1 / 8 GB. Uses original Open WebUI and a separate moderated gateway. Models, OCR and document retrieval run locally; only explicitly requested search topics are sent to the search provider.

**Experimental prerelease.** Not a certified parental-control product. The complete model installation, inference and access restrictions must be verified on the child's Mac before use.

## Native installation — 0.7.0 preview

| Platform | Installer | Status |
|---|---|---|
| macOS Apple Silicon | `StudyTutor-v0.7.0-macOS-arm64.zip` | Native build |
| Windows 10/11 x64 | `StudyTutor-v0.7.0-Windows-x64.exe` | Native build; CI integration test passed |
| Intel Mac | — | Not supported yet: Open WebUI / PyTorch dependency conflict |
| Linux | — | Native installer not ready |
| Windows ARM64 | — | Planned; native build not ready |

[Releases](https://github.com/danilfg/mac-m1-8gb-school/releases) · [Native build](https://github.com/danilfg/mac-m1-8gb-school/actions/workflows/release-universal.yml)

[Published 0.7.0 release for both platforms](https://github.com/danilfg/mac-m1-8gb-school/releases/tag/v0.7.0). Each version has one shared release with versioned installer filenames. Platforms publish assets independently into that release; Windows failures do not block macOS. Full installation and real inference on physical devices remain unverified.

No Docker, WSL or BIOS virtualization changes are required. The old container-based 0.5.0 edition is unsupported; previous releases remain historical archives. Preserve existing data before migration; container data migration is not automatic.

### Windows

1. Open the EXE once version 0.7.0 is published. Approve Windows administrator access. The executable is not commercially signed; verify its SHA256 and origin.
2. Select language and model. Choose 2B on 8 GB RAM; 4B recommends 16 GB, and the wizard warns if memory is insufficient. Allow 20/22 GiB free disk space plus 1 GiB for optional VS Code.
3. Enter a local parent email and a separate password of at least 12 characters. Click Install. The wizard downloads required dependencies and models, displays progress and verifies services. Optional IDEs use winget where possible or open the official website.
4. Once ready, open the desktop shortcut and create a separate non-admin student. Verify restrictions. Scheduled tasks start the local services at boot under a restricted service account.
5. Retry failed installations without deleting cached weights or installed packages. No manual commands are needed for the normal installation path.

Intel Mac and Linux will not be released until native installation is verified.

## Install — native Apple Silicon app

1. Download StudyTutor-v0.7.0-macOS-arm64.zip from Releases and extract it. Verify the SHA256 checksum if desired.
2. Open StudyTutor.app from the parent's macOS administrator account.
3. Select English in the language picker (Russian is the default).
4. Select the lightweight 2B model or the higher-quality 4B model, plus optional Thonny / VS Code.
5. Check available disk space and click Install. Progress is shown in the wizard. Terminal may request system credentials or Homebrew confirmation; no manual commands are required for normal setup.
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

## 0.7.0 — native installation progress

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

## 0.7.0 — обновление / Updating

macOS: повторная установка проверяет существующие компоненты после системного пароля. Обычный режим проверяет обновления, расширенный позволяет сохранить установленные модели и инструменты. На Mac кнопка «Обновить» доступна в нативном приложении системному администратору. Windows: запустите StudyTutor.exe из каталога установки с правами администратора. Обновляющий установщик проверяет релиз нужной платформы и SHA256SUMS.txt. Open WebUI остаётся на совместимой закреплённой версии. История и учебники не удаляются. Проверка на физическом устройстве требуется.

## Component mirrors (0.7.0)

GGUF models are pinned by SHA256 in components.json. The Component packages workflow mirrors them in GHCR. On first publication, make each package public in GitHub package settings if required. The installer uses anonymous OCI HTTP access, not Docker, and falls back to the same locked upstream artifact. Other dependencies retain their existing installation paths until tested and licensed bundles are available.

Pinned Windows x64 uv and llama.cpp archives are mirrored in GHCR as well. Other native runtime dependencies are not yet mirrored.

The large MiniLM weights are mirrored; small configuration files still come from a pinned Hugging Face revision. A daily audit reports new upstream versions without automatically promoting them.

Official macOS ARM64/x64 llama.cpp and ARM64 uv archives are also mirrored. A macOS Actions job validates execution before switching the macOS installer away from Homebrew.

## 0.8.0 — neural photo understanding

Local PP-OCRv5 via RapidOCR/ONNX Runtime and Qwen3.5 Vision projectors, downloaded from GHCR. OCR and vision run sequentially; derived text is moderated. Text moderation does not guarantee image safety. Tesseract is retained as a fallback. Physical 8 GB device validation is required.
