/*  This file is part of Fastroller.
 *
 *  Fastroller is free software: you can redistribute it and/or modify
 *  it under the terms of the GNU General Public License as published by
 *  the Free Software Foundation, either version 3 of the License, or
 *  (at your option) any later version.
 */

package uk.digitalsquid.droidpad;

import android.app.Activity;
import android.app.Dialog;
import android.content.DialogInterface;
import android.graphics.Color;
import android.graphics.Typeface;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.OrientationEventListener;
import android.view.SurfaceHolder;
import android.view.SurfaceView;
import android.view.View;
import android.view.Window;
import android.view.WindowManager;
import android.widget.Button;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import android.widget.Toast;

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
	private FrameLayout previewBox;
	private int previewBoxH = 0;
	private int lastAspectW = 0;
	private int lastAspectH = 0;
	private int lastAspectDispDeg = -1;
	private int lastAspectBoxW = 0;
	private Dialog frontFlashDialog = null;
	private OrientationEventListener orientListener = null;
	private int lastPhysDeg = 0;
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
		title.setText("Camera (Webcam & Photo)");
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

		// Properly aspect-ratio-fitted preview box (never stretches/squishes the camera sensor!)
		previewBoxH = Math.round(260 * d);
		previewBox = new FrameLayout(this);
		previewBox.setBackgroundColor(Color.BLACK);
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
		FrameLayout.LayoutParams initPvLp = new FrameLayout.LayoutParams(
				Math.round(previewBoxH * 9f / 16f), previewBoxH, Gravity.CENTER);
		previewBox.addView(previewView, initPvLp);

		LinearLayout.LayoutParams pLp = new LinearLayout.LayoutParams(
				LinearLayout.LayoutParams.FILL_PARENT, previewBoxH);
		pLp.bottomMargin = Math.round(12 * d);
		card.addView(previewBox, pLp);

		// Track physical phone tilt so preview stays upright even when auto-rotate is off!
		orientListener = new OrientationEventListener(this) {
			@Override
			public void onOrientationChanged(int orientation) {
				if (orientation == OrientationEventListener.ORIENTATION_UNKNOWN) return;
				int snapped;
				if (orientation >= 315 || orientation < 45) snapped = 0;        // portrait upright
				else if (orientation >= 45 && orientation < 135) snapped = 90;  // top edge pointing RIGHT
				else if (orientation >= 135 && orientation < 225) snapped = 180; // upside down
				else snapped = 270;                                             // top edge pointing LEFT
				if (snapped != lastPhysDeg) {
					lastPhysDeg = snapped;
					int dispDeg;
					if (snapped == 0) dispDeg = 90;
					else if (snapped == 270) dispDeg = 0;
					else if (snapped == 90) dispDeg = 180;
					else dispDeg = 270;
					CamStreamer.get().setPreviewDisplayOrientation(dispDeg);
				}
			}
		};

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
					cam.setTorch(false);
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

		// Prominent Snap Photo -> PC Clipboard & Pictures Folder button
		Button btnSnap = new Button(this);
		btnSnap.setText("Snap Photo to PC  (Clipboard + Folder)");
		btnSnap.setBackgroundColor(AppTheme.bg(isLight));
		btnSnap.setTextColor(fg);
		btnSnap.setTypeface(null, Typeface.BOLD);
		btnSnap.setOnClickListener(new View.OnClickListener() {
			@Override
			public void onClick(View v) {
				CamStreamer cam = CamStreamer.get();
				if (!cam.isRunning()) {
					Toast.makeText(CamActivity.this, "Tap Start Webcam first, then Snap Photo!", Toast.LENGTH_SHORT).show();
					return;
				}
				if (cam.requestPhotoSnap()) {
					Toast.makeText(CamActivity.this, "Snapping photo to PC...", Toast.LENGTH_SHORT).show();
				}
				refreshUi();
			}
		});
		LinearLayout.LayoutParams snapLp = new LinearLayout.LayoutParams(
				LinearLayout.LayoutParams.FILL_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT);
		snapLp.topMargin = Math.round(8 * d);
		card.addView(btnSnap, snapLp);

		// Flip camera & Torch row (Torch uses LED on Back cam, bright white screen ring-light on Front cam!)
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
		tip.setText("Use as a PC virtual webcam or tap Snap Photo to send full-res shots straight to your PC clipboard (Ctrl+V) and Pictures folder. Back Torch uses LED; Front Flash lights your screen white.");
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

	private void updatePreviewAspect(int actualW, int actualH, int dispDeg) {
		if (actualW <= 0 || actualH <= 0 || previewBoxH <= 0) return;
		int boxW = previewBox.getWidth();
		if (boxW <= 0) {
			float d = getResources().getDisplayMetrics().density;
			boxW = getResources().getDisplayMetrics().widthPixels - Math.round(56 * d);
		}
		if (boxW <= 0) return;
		if (actualW == lastAspectW && actualH == lastAspectH && dispDeg == lastAspectDispDeg && boxW == lastAspectBoxW) return;
		lastAspectW = actualW;
		lastAspectH = actualH;
		lastAspectDispDeg = dispDeg;
		lastAspectBoxW = boxW;
		// Match effective display orientation: 90/270 = portrait (min x max), 0/180 = landscape (max x min).
		boolean isPortrait = (dispDeg == 90 || dispDeg == 270);
		int imgW = isPortrait ? Math.min(actualW, actualH) : Math.max(actualW, actualH);
		int imgH = isPortrait ? Math.max(actualW, actualH) : Math.min(actualW, actualH);
		float scale = Math.min(boxW / (float) imgW, previewBoxH / (float) imgH);
		int targetW = Math.max(80, Math.round(imgW * scale));
		int targetH = Math.max(80, Math.round(imgH * scale));
		FrameLayout.LayoutParams lp = new FrameLayout.LayoutParams(targetW, targetH, Gravity.CENTER);
		previewView.setLayoutParams(lp);
	}

	private void showFrontFlash(boolean show) {
		if (show) {
			if (frontFlashDialog != null && frontFlashDialog.isShowing()) return;
			Activity host = getParent() != null ? getParent() : this;
			if (host.isFinishing()) return;
			try {
				Dialog dlg = new Dialog(host, android.R.style.Theme_Black_NoTitleBar_Fullscreen);
				dlg.requestWindowFeature(Window.FEATURE_NO_TITLE);
				FrameLayout overlay = new FrameLayout(host);
				overlay.setBackgroundColor(Color.WHITE);

				float d = getResources().getDisplayMetrics().density;
				LinearLayout bottom = new LinearLayout(host);
				bottom.setOrientation(LinearLayout.VERTICAL);
				bottom.setGravity(Gravity.CENTER_HORIZONTAL);
				bottom.setPadding(0, 0, 0, Math.round(36 * d));

				TextView hint = new TextView(host);
				hint.setText("Front Flash ON — streaming keeps running");
				hint.setTextColor(Color.parseColor("#3f3f46"));
				hint.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12);
				hint.setPadding(0, 0, 0, Math.round(10 * d));
				bottom.addView(hint);

				Button offBtn = new Button(host);
				offBtn.setText("Turn Off Flash");
				offBtn.setTextColor(Color.WHITE);
				offBtn.setBackgroundColor(Color.parseColor("#18181b"));
				offBtn.setTypeface(null, Typeface.BOLD);
				offBtn.setPadding(Math.round(28 * d), Math.round(12 * d), Math.round(28 * d), Math.round(12 * d));
				offBtn.setOnClickListener(new View.OnClickListener() {
					@Override
					public void onClick(View v) {
						CamStreamer.get().setTorch(false);
						showFrontFlash(false);
						refreshUi();
					}
				});
				bottom.addView(offBtn);

				overlay.addView(bottom, new FrameLayout.LayoutParams(
						FrameLayout.LayoutParams.WRAP_CONTENT, FrameLayout.LayoutParams.WRAP_CONTENT,
						Gravity.BOTTOM | Gravity.CENTER_HORIZONTAL));
				dlg.setContentView(overlay);
				dlg.setCancelable(true);
				dlg.setOnCancelListener(new DialogInterface.OnCancelListener() {
					@Override
					public void onCancel(DialogInterface dialog) {
						CamStreamer.get().setTorch(false);
						refreshUi();
					}
				});
				Window w = dlg.getWindow();
				if (w != null) {
					w.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON
							| WindowManager.LayoutParams.FLAG_LAYOUT_IN_SCREEN);
					WindowManager.LayoutParams lp = w.getAttributes();
					lp.screenBrightness = 1.0f;
					w.setAttributes(lp);
				}
				dlg.show();
				frontFlashDialog = dlg;
			} catch (Throwable ignored) { }
		} else {
			if (frontFlashDialog != null) {
				try {
					if (frontFlashDialog.isShowing()) frontFlashDialog.dismiss();
				} catch (Throwable ignored) { }
				frontFlashDialog = null;
			}
		}
	}

	@Override
	protected void onResume() {
		super.onResume();
		if (orientListener != null && orientListener.canDetectOrientation()) {
			orientListener.enable();
		}
		uiHandler.removeCallbacks(pollTask);
		uiHandler.post(pollTask);
	}

	@Override
	protected void onPause() {
		if (orientListener != null) orientListener.disable();
		uiHandler.removeCallbacks(pollTask);
		showFrontFlash(false);
		super.onPause();
	}

	@Override
	protected void onDestroy() {
		showFrontFlash(false);
		super.onDestroy();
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
		boolean front = cam.isFrontCamera();
		boolean torch = cam.isTorchOn();

		lblStatus.setText(cam.getStatusText());
		btnToggle.setText(cr ? "Stop Webcam" : "Start Webcam");
		btnFlip.setText(front ? "Camera: Front" : "Camera: Back");
		btnTorch.setText(torch ? (front ? "Flash: ON" : "Torch: ON") : (front ? "Flash: OFF" : "Torch: OFF"));
		btnTorch.setEnabled(true);
		btnMic.setText(mic.isRunning() ? "Mic: ON" : "Mic: OFF");

		updatePreviewAspect(cam.getActualWidth(), cam.getActualHeight(), cam.getPreviewDisplayOrientation());
		showFrontFlash(cr && front && torch);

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
