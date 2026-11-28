# DuckUSB

**English** | [简体中文](README_zh.md)

[![Build APK](https://github.com/TahnDz/DuckUSB-fork/actions/workflows/build.yml/badge.svg)](https://github.com/TahnDz/DuckUSB-fork/actions/workflows/build.yml)

Apps read USB debugging, wireless debugging and Developer Options as OFF while they stay ON. The "USB debugging enabled" notification is hidden.

| | |
|---|---|
| **Xposed** (`:app`) | APK. Enable in LSPosed, tick the `system` scope, reboot. |
| **Zygisk** (`:zygisk`) | Zip for KernelSU / Magisk plus a manager APK. Flash, reboot. |

## How

One hook in `system_server` on the settings provider's `call` and `query`, rewritten per caller uid. Nothing is injected into the fooled apps. Uids below 10000 and the OS file-transfer components read the truth, so adb, MTP and the Settings toggle keep working.

| | |
|---|---|
| `adb_enabled`, `adb_wifi_enabled`, `development_settings_enabled` | `0` |
| `persist.sys.usb.config` | `mtp` in the property area only; the persisted `adb` survives reboot |
| USB debugging notification | swallowed, boot-time one cancelled |

The optional property mask never rewrites `init.svc.adbd`. That lifecycle property remains the
truth, so a running adbd cannot be paired with a false `stopped` value while its sockets are
still observable. Only the settings provider and telemetry properties are masked.

After updating from an earlier build, open the Xposed manager once if you use its root property mask,
then reboot. This replaces its old service.d script and clears the old in-memory lifecycle
mask. For Zygisk, flash the updated zip and reboot. Active ADB sockets and wireless services
remain observable; this fix removes the three lifecycle contradictions in the supplied
Duck Detector report by preserving init's real state. It does not stop the running daemon.

## Build

```
git submodule update --init --recursive
./gradlew :app:assembleRelease            # Xposed APK
./gradlew :zygisk:zygote:assembleRelease  # Zygisk module zip
./gradlew :zygisk:app:assembleRelease     # Zygisk manager APK
```

JDK 21; Zygisk needs NDK 29 and CMake 3.31.6. Unsigned without signing material.

## Releases

Tags `xposed-vX.Y.Z` and `zygisk-vX.Y.Z` publish each variant independently.

This fork is signed with its own key. Switching from an upstream APK requires uninstalling
that APK before installing the fork; subsequent fork releases can update it normally. The
Zygisk module verifies the fork manager's signing certificate.
