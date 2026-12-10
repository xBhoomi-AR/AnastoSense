package com.anastosense.app;

import android.annotation.SuppressLint;
import android.app.Activity;
import android.app.AlertDialog;
import android.content.Intent;
import android.content.SharedPreferences;
import android.net.Uri;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.view.KeyEvent;
import android.view.View;
import android.view.inputmethod.EditorInfo;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Button;
import android.widget.EditText;
import android.widget.ScrollView;
import android.widget.TextView;

import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.net.HttpURLConnection;
import java.net.URL;
import java.util.Locale;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class MainActivity extends Activity {

    private static final String PREFS_NAME = "anastosense_prefs";
    private static final String KEY_SERVER_URL = "last_server_url";

    private WebView webView;
    private ScrollView connectPanel;
    private EditText serverUrlInput;
    private TextView statusText;
    private Button connectBtn;
    private Button retryBtn;
    private Button serverMenuBtn;

    private final ExecutorService executor = Executors.newSingleThreadExecutor();
    private final Handler mainHandler = new Handler(Looper.getMainLooper());
    private Uri activeServerUri;
    private boolean checkingConnection = false;

    @SuppressLint("SetJavaScriptEnabled")
    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        setContentView(R.layout.activity_main);

        webView = findViewById(R.id.webView);
        connectPanel = findViewById(R.id.connectPanel);
        serverUrlInput = findViewById(R.id.serverUrlInput);
        statusText = findViewById(R.id.statusText);
        connectBtn = findViewById(R.id.connectBtn);
        retryBtn = findViewById(R.id.retryBtn);
        serverMenuBtn = findViewById(R.id.serverMenuBtn);
        Button presetWifiBtn = findViewById(R.id.presetWifiBtn);
        Button presetEmulatorBtn = findViewById(R.id.presetEmulatorBtn);

        configureWebView();

        SharedPreferences prefs = getSharedPreferences(PREFS_NAME, MODE_PRIVATE);
        String savedUrl = prefs.getString(KEY_SERVER_URL, "");
        String initialUrl = (savedUrl != null && !savedUrl.isEmpty())
                ? savedUrl
                : BuildConfig.DEFAULT_SERVER_URL;
        serverUrlInput.setText(initialUrl);

        connectBtn.setOnClickListener(v -> attemptConnect(serverUrlInput.getText().toString()));
        retryBtn.setOnClickListener(v -> attemptConnect(serverUrlInput.getText().toString()));
        presetWifiBtn.setOnClickListener(v -> serverUrlInput.setText(BuildConfig.DEFAULT_SERVER_URL));
        presetEmulatorBtn.setOnClickListener(v -> serverUrlInput.setText("http://10.0.2.2:8000"));
        serverMenuBtn.setOnClickListener(v -> showServerDialog());

        serverUrlInput.setOnEditorActionListener((v, actionId, event) -> {
            if (actionId == EditorInfo.IME_ACTION_GO
                    || (event != null && event.getKeyCode() == KeyEvent.KEYCODE_ENTER)) {
                attemptConnect(serverUrlInput.getText().toString());
                return true;
            }
            return false;
        });

        // Auto-reconnect on subsequent launches if a working server was previously saved
        if (savedUrl != null && !savedUrl.isEmpty()) {
            attemptConnect(savedUrl);
        }
    }

    @SuppressLint("SetJavaScriptEnabled")
    private void configureWebView() {
        WebSettings settings = webView.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setUseWideViewPort(true);
        settings.setLoadWithOverviewMode(true);
        settings.setBuiltInZoomControls(false);
        settings.setSupportZoom(false);
        settings.setAllowFileAccess(false);
        settings.setAllowContentAccess(false);

        webView.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                Uri target = request.getUrl();
                if (isSameServerOrigin(target)) {
                    return false;
                }
                openExternalBrowser(target);
                return true;
            }

            @Override
            public void onReceivedError(WebView view, WebResourceRequest request, WebResourceError error) {
                if (request.isForMainFrame()) {
                    String desc = error != null && error.getDescription() != null
                            ? error.getDescription().toString()
                            : "Unable to reach server";
                    showConnectionScreen("Connection lost: " + desc, true);
                }
            }
        });
    }

    private String normalizeUrl(String raw) {
        String trimmed = raw == null ? "" : raw.trim();
        if (trimmed.isEmpty()) {
            return "";
        }
        if (!trimmed.toLowerCase(Locale.US).startsWith("http://")
                && !trimmed.toLowerCase(Locale.US).startsWith("https://")) {
            trimmed = "https://" + trimmed;
        }
        while (trimmed.endsWith("/")) {
            trimmed = trimmed.substring(0, trimmed.length() - 1);
        }
        return trimmed;
    }

    private void attemptConnect(String rawInput) {
        if (checkingConnection) {
            return;
        }
        String normalized = normalizeUrl(rawInput);
        if (normalized.isEmpty()) {
            showStatus("Please enter the AnastoSense server URL (for example http://10.141.116.218:8000).");
            return;
        }

        Uri parsed = Uri.parse(normalized);
        if (parsed.getHost() == null || parsed.getHost().isEmpty()) {
            showStatus("Invalid server URL. Expected format: http://<laptop-ip>:8000");
            return;
        }

        checkingConnection = true;
        connectBtn.setEnabled(false);
        retryBtn.setVisibility(View.GONE);
        showStatus("Checking server health at " + normalized + "/health ...");

        executor.execute(() -> {
            String failure = null;
            HttpURLConnection conn = null;
            try {
                URL healthUrl = new URL(normalized + "/health");
                conn = (HttpURLConnection) healthUrl.openConnection();
                conn.setConnectTimeout(5000);
                conn.setReadTimeout(5000);
                conn.setRequestMethod("GET");
                int code = conn.getResponseCode();
                if (code != 200) {
                    failure = "Server responded with HTTP " + code + ". Ensure AnastoSense FastAPI is running.";
                } else {
                    StringBuilder body = new StringBuilder();
                    try (BufferedReader reader = new BufferedReader(new InputStreamReader(conn.getInputStream()))) {
                        String line;
                        while ((line = reader.readLine()) != null) {
                            body.append(line);
                        }
                    }
                    if (!body.toString().contains("anastosense")) {
                        failure = "Endpoint responded, but it does not look like AnastoSense.";
                    }
                }
            } catch (Exception ex) {
                failure = "Cannot reach " + normalized
                        + " (" + ex.getClass().getSimpleName() + "). "
                        + "Ensure START_MOBILE_DEMO.bat is running and both devices share the same Wi-Fi network.";
            } finally {
                if (conn != null) {
                    conn.disconnect();
                }
            }

            final String errorMsg = failure;
            mainHandler.post(() -> {
                checkingConnection = false;
                connectBtn.setEnabled(true);
                if (errorMsg == null) {
                    activeServerUri = Uri.parse(normalized);
                    getSharedPreferences(PREFS_NAME, MODE_PRIVATE)
                            .edit()
                            .putString(KEY_SERVER_URL, normalized)
                            .apply();
                    showWebApp(normalized + "/");
                } else {
                    showConnectionScreen(errorMsg, true);
                }
            });
        });
    }

    private void showWebApp(String url) {
        statusText.setVisibility(View.GONE);
        connectPanel.setVisibility(View.GONE);
        webView.setVisibility(View.VISIBLE);
        serverMenuBtn.setVisibility(View.VISIBLE);
        webView.loadUrl(url);
    }

    private void showConnectionScreen(String message, boolean showRetry) {
        webView.setVisibility(View.GONE);
        serverMenuBtn.setVisibility(View.GONE);
        connectPanel.setVisibility(View.VISIBLE);
        retryBtn.setVisibility(showRetry ? View.VISIBLE : View.GONE);
        showStatus(message);
    }

    private void showStatus(String msg) {
        statusText.setText(msg);
        statusText.setVisibility(View.VISIBLE);
    }

    private void showServerDialog() {
        String current = activeServerUri != null ? activeServerUri.toString() : serverUrlInput.getText().toString();
        new AlertDialog.Builder(this)
                .setTitle("AnastoSense Server")
                .setMessage("Connected server:\n" + current)
                .setPositiveButton("Reconnect", (d, w) -> attemptConnect(current))
                .setNeutralButton("Change Server", (d, w) -> showConnectionScreen("Enter a different server URL or tap Retry.", true))
                .setNegativeButton("Cancel", null)
                .show();
    }

    private boolean isSameServerOrigin(Uri target) {
        if (activeServerUri == null || target == null) {
            return false;
        }
        String s1 = activeServerUri.getScheme();
        String s2 = target.getScheme();
        String h1 = activeServerUri.getHost();
        String h2 = target.getHost();
        if (s1 == null || s2 == null || h1 == null || h2 == null) {
            return false;
        }
        int p1 = effectivePort(activeServerUri);
        int p2 = effectivePort(target);
        return s1.equalsIgnoreCase(s2) && h1.equalsIgnoreCase(h2) && p1 == p2;
    }

    private int effectivePort(Uri uri) {
        int port = uri.getPort();
        if (port != -1) {
            return port;
        }
        return "https".equalsIgnoreCase(uri.getScheme()) ? 443 : 80;
    }

    private void openExternalBrowser(Uri uri) {
        try {
            startActivity(new Intent(Intent.ACTION_VIEW, uri));
        } catch (Exception ignored) {
        }
    }

    @Override
    public void onBackPressed() {
        if (webView.getVisibility() == View.VISIBLE) {
            if (webView.canGoBack()) {
                webView.goBack();
                return;
            }
            new AlertDialog.Builder(this)
                    .setTitle("AnastoSense")
                    .setMessage("Return to server setup or exit app?")
                    .setPositiveButton("Exit", (d, w) -> finish())
                    .setNeutralButton("Change Server", (d, w) -> showConnectionScreen("Server connection paused.", true))
                    .setNegativeButton("Stay", null)
                    .show();
            return;
        }
        super.onBackPressed();
    }

    @Override
    protected void onDestroy() {
        executor.shutdownNow();
        super.onDestroy();
    }
}
