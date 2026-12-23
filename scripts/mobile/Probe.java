package org.formalocal.study;
import android.app.Activity;
import android.os.Bundle;
import android.webkit.*;
import android.view.WindowManager;
public class Probe extends Activity {
    public void onCreate(Bundle state) {
        super.onCreate(state);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        WebView web = new WebView(this);
        setContentView(web);
        web.getSettings().setJavaScriptEnabled(true);
        web.setWebChromeClient(new WebChromeClient(){
            public boolean onConsoleMessage(ConsoleMessage message) {
                android.util.Log.i("FormaProbe",message.message());
                return true;
            }
        });
        web.loadUrl("http://127.0.0.1:18739/index.html");
    }
}
