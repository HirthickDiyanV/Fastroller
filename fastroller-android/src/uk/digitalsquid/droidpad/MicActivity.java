/*  This file is part of Fastroller.
 *
 *  Fastroller is free software: you can redistribute it and/or modify
 *  it under the terms of the GNU General Public License as published by
 *  the Free Software Foundation, either version 3 of the License, or
 *  (at your option) any later version.
 */

package uk.digitalsquid.droidpad;

import android.app.Activity;
import android.content.SharedPreferences;
import android.graphics.Typeface;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.preference.PreferenceManager;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.View;
import android.widget.Button;
import android.widget.CheckBox;
import android.widget.CompoundButton;
import android.widget.LinearLayout;
import android.widget.ProgressBar;
import android.widget.SeekBar;
import android.widget.TextView;

/**
 * Standalone Mic tab activity (streams low-latency PCM over port 3145 to PC VB-CABLE / Fastroller Controller Mic).
 */
public class MicActivity extends Activity {

	private boolean isLight = false;
	private TextView lblStatus;
	private TextView lblGain;
	private Button btnToggle;
	private Button btnMute;
	private ProgressBar vuBar;
	private SeekBar seekGain;
	private CheckBox chkKeepOn;
	private final Handler uiHandler = new Handler();

	private final Runnable pollTask = new Runnable() {
		@Override
		public void run() {
			refreshUi();
			uiHandler.postDelayed(this, 60);
		}
	};

	@Override
	protected void onCreate(Bundle savedInstanceState) {
		isLight = AppTheme.isWhite(this);
		if (Build.VERSION.SDK_INT >= 11) {
			setTheme(isLight ? android.R.style.Theme_Holo_Light : android.R.style.Theme_Holo);
		}
		super.onCreate(savedInstanceState);

		float d = getResources().getDisplayMetrics().density;
		int pad = Math.round(16 * d);
		int cardBg = AppTheme.card(isLight);
		int fg = AppTheme.text(isLight);
		int muted = AppTheme.textMuted(isLight);
		int accent = AppTheme.accent(isLight);
		int onAccent = AppTheme.onAccent(isLight);

		LinearLayout root = new LinearLayout(this);
		root.setOrientation(LinearLayout.VERTICAL);
		root.setBackgroundColor(AppTheme.bg(isLight));
		root.setPadding(pad, pad, pad, pad);

		LinearLayout card = new LinearLayout(this);
		card.setOrientation(LinearLayout.VERTICAL);
		card.setBackgroundColor(cardBg);
		card.setPadding(pad, pad, pad, pad);
		root.addView(card, new LinearLayout.LayoutParams(
				LinearLayout.LayoutParams.FILL_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT));

		TextView title = new TextView(this);
		title.setText("Phone Microphone (VB-CABLE)");
		title.setTextColor(fg);
		title.setTextSize(TypedValue.COMPLEX_UNIT_SP, 19);
		title.setTypeface(null, Typeface.BOLD);
		card.addView(title);

		TextView sub = new TextView(this);
		sub.setText("Routes over USB (ADB) or Wi-Fi (port 3145) to VB-CABLE on PC. Select 'CABLE Output (VB-Audio Virtual Cable)' as your mic in Discord/Zoom/games.");
		sub.setTextColor(muted);
		sub.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12.5f);
		sub.setPadding(0, Math.round(4 * d), 0, Math.round(12 * d));
		card.addView(sub);

		lblStatus = new TextView(this);
		lblStatus.setTextColor(accent);
		lblStatus.setTextSize(TypedValue.COMPLEX_UNIT_SP, 14);
		lblStatus.setTypeface(null, Typeface.BOLD);
		lblStatus.setPadding(0, 0, 0, Math.round(10 * d));
		card.addView(lblStatus);

		vuBar = new ProgressBar(this, null, android.R.attr.progressBarStyleHorizontal);
		vuBar.setMax(100);
		vuBar.setProgress(0);
		LinearLayout.LayoutParams vuLp = new LinearLayout.LayoutParams(
				LinearLayout.LayoutParams.FILL_PARENT, Math.round(18 * d));
		vuLp.bottomMargin = Math.round(14 * d);
		card.addView(vuBar, vuLp);

		LinearLayout btnRow = new LinearLayout(this);
		btnRow.setOrientation(LinearLayout.HORIZONTAL);
		btnToggle = new Button(this);
		btnToggle.setTextSize(TypedValue.COMPLEX_UNIT_SP, 15);
		btnToggle.setTypeface(null, Typeface.BOLD);
		btnToggle.setBackgroundColor(accent);
		btnToggle.setTextColor(onAccent);
		btnToggle.setOnClickListener(new View.OnClickListener() {
			@Override
			public void onClick(View v) {
				MicStreamer mic = MicStreamer.get();
				if (mic.isRunning()) {
					mic.stop();
				} else {
					if (!MicStreamer.hasPermission(MicActivity.this)) {
						MicStreamer.promptPermissionOrSettings(MicActivity.this);
					} else {
						mic.start(MicActivity.this);
					}
				}
				refreshUi();
			}
		});
		LinearLayout.LayoutParams lp1 = new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f);
		lp1.rightMargin = Math.round(8 * d);
		btnRow.addView(btnToggle, lp1);

		btnMute = new Button(this);
		btnMute.setTextSize(TypedValue.COMPLEX_UNIT_SP, 15);
		btnMute.setTypeface(null, Typeface.BOLD);
		btnMute.setOnClickListener(new View.OnClickListener() {
			@Override
			public void onClick(View v) {
				MicStreamer mic = MicStreamer.get();
				mic.setMuted(!mic.isMuted());
				refreshUi();
			}
		});
		btnRow.addView(btnMute, new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f));
		card.addView(btnRow);

		lblGain = new TextView(this);
		lblGain.setTextColor(fg);
		lblGain.setTextSize(TypedValue.COMPLEX_UNIT_SP, 13);
		lblGain.setPadding(0, Math.round(16 * d), 0, Math.round(4 * d));
		card.addView(lblGain);

		seekGain = new SeekBar(this);
		seekGain.setMax(200);
		seekGain.setProgress(Math.round(MicStreamer.get().getGain() * 100f));
		seekGain.setOnSeekBarChangeListener(new SeekBar.OnSeekBarChangeListener() {
			@Override
			public void onProgressChanged(SeekBar sb, int progress, boolean fromUser) {
				float g = Math.max(0.1f, progress / 100f);
				MicStreamer.get().setGain(g);
				lblGain.setText("Mic Gain: " + Math.round(g * 100f) + "%");
			}
			@Override public void onStartTrackingTouch(SeekBar sb) {}
			@Override public void onStopTrackingTouch(SeekBar sb) {}
		});
		card.addView(seekGain);

		final SharedPreferences prefs = PreferenceManager.getDefaultSharedPreferences(this);
		chkKeepOn = new CheckBox(this);
		chkKeepOn.setText("Keep screen on while Mic is running");
		chkKeepOn.setTextColor(fg);
		chkKeepOn.setTextSize(TypedValue.COMPLEX_UNIT_SP, 13);
		chkKeepOn.setChecked(prefs.getBoolean(MicStreamer.PREF_MIC_KEEP_SCREEN_ON, true));
		chkKeepOn.setPadding(0, Math.round(10 * d), 0, 0);
		chkKeepOn.setOnCheckedChangeListener(new CompoundButton.OnCheckedChangeListener() {
			@Override
			public void onCheckedChanged(CompoundButton buttonView, boolean isChecked) {
				prefs.edit().putBoolean(MicStreamer.PREF_MIC_KEEP_SCREEN_ON, isChecked).commit();
				refreshUi();
			}
		});
		card.addView(chkKeepOn);

		TextView tip = new TextView(this);
		tip.setText("Tip: Even if you lock your screen, Fastroller holds a CPU + low-latency Wi-Fi wake lock so mic streaming stays alive. You can also toggle MIC from the top-right corner of any Controller layout.");
		tip.setTextColor(muted);
		tip.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12);
		tip.setGravity(Gravity.LEFT);
		tip.setPadding(0, Math.round(16 * d), 0, 0);
		root.addView(tip);

		setContentView(root);
		EdgeToEdgeHelper.apply(this, AppTheme.bg(isLight), isLight);
		lblGain.setText("Mic Gain: " + Math.round(MicStreamer.get().getGain() * 100f) + "%");
		refreshUi();
	}

	@Override
	protected void onResume() {
		super.onResume();
		uiHandler.removeCallbacks(pollTask);
		uiHandler.post(pollTask);
	}

	@Override
	protected void onPause() {
		uiHandler.removeCallbacks(pollTask);
		if (!MicStreamer.get().isRunning()) {
			MicStreamer.setKeepScreenOn(this, false);
		}
		super.onPause();
	}

	public void onRequestPermissionsResult(int requestCode, String[] permissions, int[] grantResults) {
		MicStreamer.handlePermissionResult(this, requestCode, grantResults, new Runnable() {
			@Override
			public void run() {
				refreshUi();
			}
		});
	}

	private void refreshUi() {
		MicStreamer mic = MicStreamer.get();
		boolean running = mic.isRunning();
		boolean muted = mic.isMuted();
		lblStatus.setText(mic.getStatusText());
		btnToggle.setText(running ? "Stop Mic" : "Start Mic");
		btnMute.setText(muted ? "Unmute" : "Mute");
		btnMute.setEnabled(running);
		vuBar.setProgress(running ? Math.round(mic.getLevel() * 100f) : 0);
		boolean keepOn = running && (chkKeepOn == null || chkKeepOn.isChecked());
		MicStreamer.setKeepScreenOn(this, keepOn);
	}
}
