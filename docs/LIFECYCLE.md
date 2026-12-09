# StudyTutor — lifecycle

## macOS
- App opens the local Open WebUI in WKWebView, not Chrome/Safari.
- The tray shows service state and the sum of RSS of the two dedicated service accounts (not independent GPU memory).
- The close button and Cmd+Q stop both jobs by default. Background mode is optional. Idle stop is opt-in and applies only to hidden windows; background imports can be interrupted.
- The small root-owned launchd controller starts at boot, but model/web services do not unless the administrator enables autostart. The controller socket permits only fixed start/stop/status requests. No arbitrary commands, paths, or model access are delegated.
- The install migration moves the two worker plists outside LaunchDaemons. Existing model and WebUI data are retained. The local browser session is separate from the embedded WKWebView session; sign in again if required.
- The embedded browser rejects navigation to non-local origins. System settings and OS authentication are unchanged.

## Windows
- The public shortcut opens a WebView2 window as the ordinary user, using Task Scheduler start/stop rights on two fixed LocalService tasks. Users do not receive write permission on these tasks.
- Worker tasks have no automatic startup trigger. Optional per-user sign-in startup is managed by the tray. A job object terminates descendant model processes when the service exits.
- Tray system RAM is total system usage, not StudyTutor-only RSS. WebView2 Runtime is required; no Docker or virtualization is needed.
- Embedded browser data is stored in the user's local app data. A new login may be needed. Background idle stop is optional.

## Verification
- CI exercises real launchd start/stop and child cleanup using isolated fixture service accounts, plus Windows task lifecycle. Physical microphone, embedded login, close and RAM behavior require manual acceptance tests on target hardware.

## Controller upgrade recovery (0.8.7)
The installer verifies the previous controller is unloaded before replacing it. It cleans only fixed Unix socket endpoints, rejecting regular files and symlinks. The new socket resides in /var/run. Registration retries include launchd diagnostics; worker definitions and models are kept if registration fails. CI exercises upgrading a live controller and recovering abandoned socket pathnames.

## Download quarantine (0.8.8)
Downloaded ZIP resources can carry `com.apple.quarantine` into the installed launch daemon plist and controller. After administrator authorization, the installer verifies the packaged and installed controller code signatures and plist syntax, and removes only that attribute from the two fixed installed controller files. It does not change Gatekeeper settings or the original downloaded app. CI explicitly tests quarantined source resources and installed files. Ad-hoc code signing checks integrity, not developer identity; Developer ID signing/notarization is not yet configured.
