package com.projectbabel.press;

import android.app.Activity;
import android.os.Bundle;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;

/** 巴别印刷所 Android 壳：加载打包进 assets 的自包含语言档案查看器。 */
public class MainActivity extends Activity {

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        WebView web = new WebView(this);
        WebSettings settings = web.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setAllowFileAccess(true);
        settings.setBuiltInZoomControls(false);
        web.setWebViewClient(new WebViewClient());
        setContentView(web);
        // 单文件、零外部依赖：所有数据内嵌于 assets/index.html
        web.loadUrl("file:///android_asset/index.html");
    }
}
