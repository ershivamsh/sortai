# SortAI Android wrapper

A tiny native Android app that opens the SortAI web client in a WebView. It is
not a standalone app: the backend must be running on the same network.

## Build

Requirements: JDK 17+ (JDK 21 used here), Gradle 9.x, Android SDK with
platform 36 and build-tools 36.0.0.

```powershell
cd mobile
gradle assembleDebug
```

The APK is written to `app/build/outputs/apk/debug/app-debug.apk`. A copy for
handing out lives at `../dist/SortAI-debug.apk`.

There are no AndroidX or third-party runtime dependencies, so the build only
needs the Android Gradle Plugin.

## Behaviour

- Package `ai.sortai.prototype`; minSdk 24, targetSdk 36.
- Default server `http://10.21.135.127:8014/`, stored in SharedPreferences.
- Cleartext HTTP is allowed because the demo server is local.
- DOM storage and JavaScript are enabled; the web client is a normal ES-module
  app.
- The file input in the scan screen opens the Android image chooser. The photo
  is uploaded to the server exactly like a browser upload.
- The hardware/gesture Back button walks WebView history first, then exits.
- The small gear button at the bottom right opens the server-address dialog.
  A failed first load shows the same dialog automatically.
- A native "Starting SortAI" frame is drawn before the WebView is created, so
  slow cold starts do not look frozen.

## Limits

- Debug-signed, not suitable for the Play Store.
- The phone must reach this computer over Wi-Fi; Windows Firewall must allow
  inbound TCP 8014, and client isolation on the network must be off.
- The server has to stay running.
- In-app camera capture is not guaranteed; the wrapper uses the system image
  picker for `<input type="file">`.
- Web Speech (voice guidance) may be missing inside a WebView depending on the
  installed WebView provider.
