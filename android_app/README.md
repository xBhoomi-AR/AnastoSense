# AnastoSense Android Online Wrapper (`com.anastosense.app`)

Lightweight native Android WebView wrapper that opens the live cloud-hosted AnastoSense HTTPS workspace directly without requiring a local laptop server, IP entry, or USB cable.

## Behaviour
- Loads `https://anastosense.onrender.com/` over HTTPS directly on launch (`android:usesCleartextTraffic="false"`).
- Displays a branded loading state while waking the Render cloud service on cold start.
- Shows a clean **Unable to Connect** screen with a **Retry** button if Wi-Fi or mobile data is unavailable.
- Preserves mobile navigation, Android back-button history, responsive forms, and external link handoff to the system browser.

## Rebuild Command (Windows PowerShell)
```powershell
$env:JAVA_HOME = "C:\Program Files\Android\Android Studio\jbr"
cd android_app
.\gradlew.bat assembleDebug
```
Output APK: `android_app/app/build/outputs/apk/debug/app-debug.apk` (also copied to root `AnastoSense.apk`).
