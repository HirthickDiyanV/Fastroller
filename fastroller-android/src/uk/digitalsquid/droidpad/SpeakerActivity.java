package uk.digitalsquid.droidpad;

import android.app.Activity;
import android.os.Bundle;
import android.widget.*;

public final class SpeakerActivity extends Activity {
    private PcSpeaker speaker;

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        boolean light = AppTheme.isWhite(this);
        int fg = AppTheme.text(light);
        int pad = Math.round(20*getResources().getDisplayMetrics().density);
        ScrollView scroll = new ScrollView(this);
        scroll.setBackgroundColor(AppTheme.bg(light));
        LinearLayout card = new LinearLayout(this);
        card.setPadding(pad,pad,pad,pad);
        card.setOrientation(LinearLayout.VERTICAL);
        card.setFocusableInTouchMode(true);
        scroll.addView(card);
        TextView title = new TextView(this);
        title.setText("PC Speaker");
        title.setTextSize(24);
        title.setTextColor(fg);
        card.addView(title);
        TextView help = new TextView(this);
        help.setText("Start sharing in PC Speaker on Windows. Tap below to paste the link, or scan its QR code to listen in your browser.");
        help.setTextColor(fg);
        help.setPadding(0,pad,0,pad);
        card.addView(help);
        speaker = new PcSpeaker(card,fg,AppTheme.accent(light),AppTheme.onAccent(light));
        setContentView(scroll);
        EdgeToEdgeHelper.apply(this, AppTheme.bg(light), light);
        card.requestFocus();
    }

    @Override protected void onDestroy(){
        if(speaker!=null) speaker.stop();
        super.onDestroy();
    }
}