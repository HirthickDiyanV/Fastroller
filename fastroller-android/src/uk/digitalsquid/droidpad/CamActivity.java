/*  This file is part of Fastroller.
 *
 *  Fastroller is free software: you can redistribute it and/or modify
 *  it under the terms of the GNU General Public License as published by
 *  the Free Software Foundation, either version 3 of the License, or
 *  (at your option) any later version.
 */

package uk.digitalsquid.droidpad;

import android.app.Activity;
import android.graphics.Typeface;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.util.TypedValue;
import android.view.SurfaceHolder;
import android.view.SurfaceView;
import android.view.View;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;

/**
 * Standalone Phone Webcam tab (TCP port 3147 -> PC Fastroller Webcam / Unity Capture).
 * Can run simultaneously with the Phone Microphone (port 3145)!
 */
@SuppressWarnings("deprecation")
public class CamActivity extends Activity {

	private boolean isLight = false;
	private TextView lblStatus;
	private Button btnToggle;
	private Button btnFlip;
	private Button btnTorch;
	private Button btnMic;
	private Button btn480;
	private Button btn720;
	private Button btn1080;
	private SurfaceView previewView;
	private final Handler uiHandler = new Handler();

	private final Runnable pollTask = new Runnable() {
		@Override
		public void run() {
			refreshUi();
			uiHandler.postDelayed(this, 200);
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
		int pad = Math.round(14 * d);
		int bg = AppTheme.bg(isLight);
		int cardBg = AppTheme.card(isLight);
		int fg = AppTheme.text(isLight);
		int muted = AppTheme.textMuted(isLight);
		int accent = AppTheme.accent(isLight);
		int onAccent = AppTheme.onAccent(isLight);

		ScrollView scroll = new ScrollView(this);
		scroll.setBackgroundColor(bg);
		LinearLayout root = new LinearLayout(this);
		root.setOrientation(LinearLayout.VERTICAL);
		root.setPadding(pad, pad, pad, pad);
		scroll.addView(root);

		LinearLayout card = new LinearLayout(this);
		card.setOrientation(LinearLayout.VERTICAL);
		card.setBackgroundColor(cardBg);
		card.setPadding(pad, pad, pad, pad);
		root.addView(card, new LinearLayout.LayoutParams(
				LinearLayout.LayoutParams.FILL_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT));

		TextView title = new TextView(this);
		title.setText("Phone Webcam");
		title.setTextColor(fg);
		title.setTextSize(TypedValue.COMPLEX_UNIT_SP, 19);
		title.setTypeface(null, Typeface.BOLD);
		card.addView(title);

		lblStatus = new TextView(this);
		lblStatus.setTextColor(fg);
		lblStatus.setTextSize(TypedValue.COMPLEX_UNIT_SP, 13);
		lblStatus.setTypeface(null, Typeface.BOLD);
		lblStatus.setPadding(0, Math.round(4 * d), 0, Math.round(10 * d));
		card.addView(lblStatus);

		previewView = new SurfaceView(this);
		SurfaceHolder sh = previewView.getHolder();
		sh.setType(SurfaceHolder.SURFACE_TYPE_PUSH_BUFFERS);
		sh.addCallback(new SurfaceHolder.Callback() {
			@Override
			public void surfaceCreated(SurfaceHolder holder) {
				CamStreamer.get().setPreviewHolder(holder);
			}
			@Override
			public void surfaceChanged(SurfaceHolder holder, int format, int width, int height) {
				CamStreamer.get().setPreviewHolder(holder);
			}
			@Override
			public void surfaceDestroyed(SurfaceHolder holder) {
				CamStreamer.get().setPreviewHolder(null);
			}
		});
		LinearLayout.LayoutParams pLp = new LinearLayout.LayoutParams(
				LinearLayout.LayoutParams.FILL_PARENT, Math.round(210 * d));
		pLp.bottomMargin = Math.round(12 * d);
		card.addView(previewView, pLp);

		// Primary action row: Start/Stop Camera + Mic toggle side by side
		LinearLayout row1 = new LinearLayout(this);
		row1.setOrientation(LinearLayout.HORIZONTAL);
		btnToggle = new Button(this);
		btnToggle.setBackgroundColor(accent);
		btnToggle.setTextColor(onAccent);
		btnToggle.setTypeface(null, Typeface.BOLD);
		btnToggle.setOnClickListener(new View.OnClickListener() {
			@Override
			public void onClick(View v) {
				CamStreamer cam = CamStreamer.get();
				if (cam.isRunning()) {
					cam.stop();
				} else if (!CamStreamer.hasPermission(CamActivity.this)) {
					CamStreamer.promptPermissionOrSettings(CamActivity.this);
				} else {
					cam.start(CamActivity.this);
				}
				refreshUi();
			}
		});
		LinearLayout.LayoutParams lpL = new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1.3f);
		lpL.rightMargin = Math.round(6 * d);
		row1.addView(btnToggle, lpL);

		btnMic = new Button(this);
		btnMic.setTypeface(null, Typeface.BOLD);
		btnMic.setOnClickListener(new View.OnClickListener() {
			@Override
			public void onClick(View v) {
				MicStreamer mic = MicStreamer.get();
				if (mic.isRunning()) {
					mic.stop();
				} else if (!MicStreamer.hasPermission(CamActivity.this)) {
					MicStreamer.promptPermissionOrSettings(CamActivity.this);
				} else {
					mic.start(CamActivity.this);
				}
				refreshUi();
			}
		});
		row1.addView(btnMic, new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f));
		card.addView(row1);

		// Flip camera & Torch row
		LinearLayout row2 = new LinearLayout(this);
		row2.setOrientation(LinearLayout.HORIZONTAL);
		LinearLayout.LayoutParams r2Lp = new LinearLayout.LayoutParams(
				LinearLayout.LayoutParams.FILL_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT);
		r2Lp.topMargin = Math.round(8 * d);
		btnFlip = new Button(this);
		btnFlip.setTypeface(null, Typeface.BOLD);
		btnFlip.setOnClickListener(new View.OnClickListener() {
			@Override
			public void onClick(View v) {
				CamStreamer cam = CamStreamer.get();
				cam.setFrontCamera(!cam.isFrontCamera());
				refreshUi();
			}
		});
		LinearLayout.LayoutParams lpF = new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f);
		lpF.rightMargin = Math.round(6 * d);
		row2.addView(btnFlip, lpF);

		btnTorch = new Button(this);
		btnTorch.setTypeface(null, Typeface.BOLD);
		btnTorch.setOnClickListener(new View.OnClickListener() {
			@Override
			public void onClick(View v) {
				CamStreamer cam = CamStreamer.get();
				cam.setTorch(!cam.isTorchOn());
				refreshUi();
			}
		});
		row2.addView(btnTorch, new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f));
		card.addView(row2, r2Lp);

		// Resolution selector row (480p / 720p default / 1080p)
		TextView rLbl = new TextView(this);
		rLbl.setText("Resolution");
		rLbl.setTextColor(muted);
		rLbl.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12);
		rLbl.setPadding(0, Math.round(12 * d), 0, Math.round(4 * d));
		card.addView(rLbl);

		LinearLayout resRow = new LinearLayout(this);
		resRow.setOrientation(LinearLayout.HORIZONTAL);
		btn480 = makeResBtn("480p", 640, 480, d);
		btn720 = makeResBtn("720p", 1280, 720, d);
		btn1080 = makeResBtn("1080p", 1920, 1080, d);
		resRow.addView(btn480, resLp(d, true));
		resRow.addView(btn720, resLp(d, true));
		resRow.addView(btn1080, resLp(d, false));
		card.addView(resRow);

		TextView tip = new TextView(this);
		tip.setText("Streams over USB (ADB) or Wi-Fi (port 3147) to Fastroller Webcam on PC. Runs smoothly alongside the Mic (port 3145)!");
		tip.setTextColor(muted);
		tip.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12);
		tip.setPadding(0, Math.round(12 * d), 0, 0);
		card.addView(tip);

		setContentView(scroll);
		EdgeToEdgeHelper.apply(this, bg, isLight);
		refreshUi();
	}

	private LinearLayout.LayoutParams resLp(float d, boolean marginRight) {
		LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f);
		if (marginRight) lp.rightMargin = Math.round(6 * d);
		return lp;
	}

	private Button makeResBtn(String label, final int w, final int h, float d) {
		Button b = new Button(this);
		b.setText(label);
		b.setTypeface(null, Typeface.BOLD);
		b.setOnClickListener(new View.OnClickListener() {
			@Override
			public void onClick(View v) {
				CamStreamer.get().setResolution(w, h);
				refreshUi();
			}
		});
		return b;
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
		super.onPause();
	}

	public void onRequestPermissionsResult(int requestCode, String[] permissions, int[] grantResults) {
		if (!CamStreamer.handlePermissionResult(this, requestCode, grantResults, new Runnable() {
			@Override public void run() { refreshUi(); }
		})) {
			MicStreamer.handlePermissionResult(this, requestCode, grantResults, new Runnable() {
				@Override public void run() { refreshUi(); }
			});
		}
	}

	private void refreshUi() {
		CamStreamer cam = CamStreamer.get();
		MicStreamer mic = MicStreamer.get();
		boolean cr = cam.isRunning();
		lblStatus.setText(cam.getStatusText());
		btnToggle.setText(cr ? "Stop Webcam" : "Start Webcam");
		btnFlip.setText(cam.isFrontCamera() ? "Camera: Front" : "Camera: Back");
		btnTorch.setText(cam.isTorchOn() ? "Torch: ON" : "Torch: OFF");
		btnTorch.setEnabled(!cam.isFrontCamera());
		btnMic.setText(mic.isRunning() ? "Mic: ON" : "Mic: OFF");
		int rh = cam.getReqHeight();
		int acc = AppTheme.accent(isLight);
		int onAcc = AppTheme.onAccent(isLight);
		int dim = AppTheme.bg(isLight);
		int fg = AppTheme.text(isLight);
		styleResBtn(btn480, rh == 480, acc, onAcc, dim, fg);
		styleResBtn(btn720, rh == 720, acc, onAcc, dim, fg);
		styleResBtn(btn1080, rh == 1080, acc, onAcc, dim, fg);
	}

	private void styleResBtn(Button b, boolean sel, int acc, int onAcc, int dim, int fg) {
		b.setBackgroundColor(sel ? acc : dim);
		b.setTextColor(sel ? onAcc : fg);
	}
}
