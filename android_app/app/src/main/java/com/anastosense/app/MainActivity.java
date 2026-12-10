package com.anastosense.app;

import android.annotation.SuppressLint;
import android.app.Activity;
import android.content.Context;
import android.content.Intent;
import android.net.ConnectivityManager;
import android.net.Network;
import android.net.NetworkCapabilities;
import android.net.Uri;
import android.net.http.SslError;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.view.View;
import android.webkit.SslErrorHandler;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.TextView;

import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.net.HttpURLConnection;
import java.net.URL;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class MainActivity extends Activity {

    private static final String PRODUCTION_URL = BuildConfig.PRODUCTION_URL;
    private static final Uri PRODUCTION_URI = Uri.parse(PRODUCTION_URL);

    private WebView webView;
    private LinearLayout loadingPanel;
    private LinearLayout errorPanel;
    private TextView loadingStatusText;
    private TextView errorMessageText;

    private final ExecutorService executor = Executors.newSingleThreadExecutor();
    private final Handler mainHandler = new Handler(Looper.getMainLooper());
    private final Runnable coldStartMessageRunnable = new Runnable() {
        @Override
        public void run() {
            if (connecting && loadingPanel.getVisibility() == View.VISIBLE) {
                loadingStatusText.setText(R.string.waking_status);
            }
        }
    };

    private boolean connecting = false;
    private boolean pageLoadedOnce = false;

    @SuppressLint("SetJavaScriptEnabled")
    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        setContentView(R.layout.activity_main);

        webView = findViewById(R.id.webView);
        loadingPanel = findViewById(R.id.loadingPanel);
        errorPanel = findViewById(R.id.errorPanel);
        loadingStatusText = findViewById(R.id.loadingStatusText);
        errorMessageText = findViewById(R.id.errorMessageText);
        Button retryBtn = findViewById(R.id.retryBtn);

        configureWebView();
        retryBtn.setOnClickListener(v -> connectAndLoad());

        connectAndLoad();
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

        webView.setWebChromeClient(new WebChromeClient() {
            @Override
            public void onProgressChanged(WebView view, int newProgress) {
                if (newProgress >= 85 && loadingPanel.getVisibility() == View.VISIBLE && pageLoadedOnce) {
                    showWebView();
                }
            }
        });

        webView.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                Uri target = request.getUrl();
                if (isSameProductionOrigin(target)) {
                    return false;
                }
                openExternalBrowser(target);
                return true;
            }

            @Override
            public void onPageFinished(WebView view, String url) {
                if (errorPanel.getVisibility() != View.VISIBLE) {
                    pageLoadedOnce = true;
                    showWebView();
                }
            }

            @Override
            public void onReceivedError(WebView view, WebResourceRequest request, WebResourceError error) {
                if (request != null && request.isForMainFrame()) {
                    String detail = (error != null && error.getDescription() != null)
                            ? error.getDescription().toString()
                            : "Unable to reach AnastoSense over HTTPS.";
                    showErrorScreen("Could not load AnastoSense (" + detail + "). Please check your internet connection and tap Retry.");
                }
            }

            @Override
            public void onReceivedSslError(WebView view, SslErrorHandler handler, SslError error) {
                handler.cancel();
                showErrorScreen("Secure HTTPS verification failed. Connection stopped for safety.");
            }
        });
    }

    private void connectAndLoad() {
        if (connecting) {
            return;
        }
        if (!hasNetworkConnectivity()) {
            showErrorScreen("No active Wi-Fi or mobile data connection detected. Turn on internet access and tap Retry.");
            return;
        }

        connecting = true;
        showLoadingScreen(getString(R.string.connecting_status));
        mainHandler.removeCallbacks(coldStartMessageRunnable);
        mainHandler.postDelayed(coldStartMessageRunnable, 4000);

        executor.execute(() -> {
            String failure = null;
            int attempts = 0;
            while (attempts < 2) {
                attempts++;
                HttpURLConnection conn = null;
                try {
                    URL healthUrl = new URL(PRODUCTION_URL + "/health");
                    conn = (HttpURLConnection) healthUrl.openConnection();
                    conn.setConnectTimeout(20000);
                    conn.setReadTimeout(35000);
                    conn.setRequestMethod("GET");
                    int code = conn.getResponseCode();
                    if (code == 200) {
                        StringBuilder body = new StringBuilder();
                        try (BufferedReader reader = new BufferedReader(new InputStreamReader(conn.getInputStream()))) {
                            String line;
                            while ((line = reader.readLine()) != null) {
                                body.append(line);
                            }
                        }
                        if (body.toString().contains("anastosense")) {
                            failure = null;
                            break;
                        }
                        failure = "Cloud endpoint responded unexpectedly. Tap Retry in a moment.";
                    } else if (code >= 500 && attempts == 1) {
                        // Allow one quick retry during Render cold start wake-up
                        failure = "Service responded with HTTP " + code + ".";
                        try {
                            Thread.sleep(2500);
                        } catch (InterruptedException ignored) {
                            break;
                        }
                        continue;
                    } else {
                        failure = "AnastoSense service returned HTTP " + code + ". Please tap Retry shortly.";
                    }
                    break;
                } catch (Exception ex) {
                    if (attempts == 1) {
                        failure = "Unable to reach AnastoSense (" + ex.getClass().getSimpleName() + ").";
                        try {
                            Thread.sleep(2000);
                        } catch (InterruptedException ignored) {
                            break;
                        }
                        continue;
                    }
                    failure = "Unable to reach AnastoSense cloud service right now (" + ex.getClass().getSimpleName()
                            + "). Check Wi-Fi or mobile data and tap Retry.";
                } finally {
                    if (conn != null) {
                        conn.disconnect();
                    }
                }
            }

            final String finalFailure = failure;
            mainHandler.post(() -> {
                connecting = false;
                mainHandler.removeCallbacks(coldStartMessageRunnable);
                if (finalFailure == null) {
                    webView.loadUrl(PRODUCTION_URL + "/");
                } else {
                    showErrorScreen(finalFailure);
                }
            });
        });
    }

    private boolean hasNetworkConnectivity() {
        ConnectivityManager cm = (ConnectivityManager) getSystemService(Context.CONNECTIVITY_SERVICE);
        if (cm == null) {
            return true;
        }
        Network active = cm.getActiveNetwork();
        if (active == null) {
            return false;
        }
        NetworkCapabilities caps = cm.getNetworkCapabilities(active);
        return caps != null && caps.hasCapability(NetworkCapabilities.NET_CAPABILITY_INTERNET);
    }

    private void showLoadingScreen(String message) {
        errorPanel.setVisibility(View.GONE);
        webView.setVisibility(View.GONE);
        loadingStatusText.setText(message);
        loadingPanel.setVisibility(View.VISIBLE);
    }

    private void showWebView() {
        loadingPanel.setVisibility(View.GONE);
        errorPanel.setVisibility(View.GONE);
        webView.setVisibility(View.VISIBLE);
    }

    private void showErrorScreen(String message) {
        loadingPanel.setVisibility(View.GONE);
        webView.setVisibility(View.GONE);
        errorMessageText.setText(message);
        errorPanel.setVisibility(View.VISIBLE);
    }

    private boolean isSameProductionOrigin(Uri target) {
        if (target == null || target.getScheme() == null || target.getHost() == null) {
            return false;
        }
        return "https".equalsIgnoreCase(target.getScheme())
                && PRODUCTION_URI.getHost() != null
                && PRODUCTION_URI.getHost().equalsIgnoreCase(target.getHost());
    }

    private void openExternalBrowser(Uri uri) {
        try {
            startActivity(new Intent(Intent.ACTION_VIEW, uri));
        } catch (Exception ignored) {
        }
    }

    @Override
    public void onBackPressed() {
        if (webView.getVisibility() == View.VISIBLE && webView.canGoBack()) {
            webView.goBack();
            return;
        }
        super.onBackPressed();
    }

    @Override
    protected void onDestroy() {
        mainHandler.removeCallbacksAndMessages(null);
        executor.shutdownNow();
        super.onDestroy();
    }
}
