# AnastoSense Android Wrapper (`android_app/`)

Minimal native Java Android `WebView` wrapper around the AnastoSense FastAPI + React web application (`com.anastosense.app`).

> **Important Scope & Security Notes:**
> - **Backend Required:** This APK does not embed Python or local ML runtime. It requires the laptop-hosted FastAPI backend (`START_MOBILE_DEMO.bat`, port `8000`) to be running and reachable over the local Wi-Fi network (or `http://10.0.2.2:8000` inside an Android Studio emulator).
> - **Debug-Only HTTP Cleartext Limitation:** For local Medathon Wi-Fi demonstration without self-signed TLS setup, `app/src/debug/AndroidManifest.xml` and `app/src/debug/res/xml/network_security_config.xml` permit cleartext HTTP (`cleartextTrafficPermitted="true"`) strictly in `debug` builds. The main/release manifest (`app/src/main/AndroidManifest.xml`) does **not** permit cleartext HTTP; any future production/public deployment must serve over HTTPS.
> - **Clinical Governance:** Research prototype · Not for clinical use. Fictional and synthetic data only.

## Rebuild Debug APK (Windows PowerShell)
```powershell
cd android_app
$env:JAVA_HOME = "C:\Program Files\Android\Android Studio\jbr"
$env:ANDROID_HOME = "$env:LOCALAPPDATA\Android\Sdk"
.\gradlew.bat assembleDebug
```
Output APK: `android_app\app\build\outputs\apk\debug\app-debug.apk` (also copied to project root as `AnastoSense.apk`).

## Narrow Windows Firewall Rule (Private Wi-Fi Only)
If a physical phone on the same Wi-Fi network cannot reach `http://<LAPTOP_IP>:8000/health`, run in an elevated PowerShell window:
```powershell
New-NetFirewallRule -DisplayName "AnastoSense Demo Port 8000 (Private)" -Direction Inbound -Protocol TCP -LocalPort 8000 -Action Allow -Profile Private
```
