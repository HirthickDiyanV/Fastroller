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
import android.graphics.Matrix;
import android.graphics.SurfaceTexture;
import android.graphics.Typeface;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.OrientationEventListener;
import android.view.Surface;
import android.view.TextureView;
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
 * Standalone Camera & Photo tab (TCP port 3147 -> PC Fastroller Webcam / Instant Photo Snap).
 * - Snap Photo button right above the preview (no scrolling needed!).
 * - Full un-cropped preview that resizes cleanly to the exact camera aspect ratio (0% black bars, 0% crop, 0% stretch).
 * - Orientation formula works whether Android screen rotation is LOCKED or UNLOCKED.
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
	private TextureView previewView;
	private FrameLayout previewBox;
	private int lastTxW = 0, lastTxH = 0, lastTxBoxW = 0, lastTxUiRot = -1, lastScreenDeg = -1;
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

	private int getCurrentScreenDeg() {
		try {
			int r = getWindowManager().getDefaultDisplay().getRotation();
			if (r == Surface.ROTATION_90) return 90;
			if (r == Surface.ROTATION_180) return 180;
			if (r == Surface.ROTATION_270) return 270;
		} catch (Throwable ignored) { }
		return 0;
	}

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
		title.setText("Camera & Photo");
		title.setTextColor(fg);
		title.setTextSize(TypedValue.COMPLEX_UNIT_SP, 19);
		title.setTypeface(null, Typeface.BOLD);
		card.addView(title);

		lblStatus = new TextView(this);
		lblStatus.setTextColor(fg);
		lblStatus.setTextSize(TypedValue.COMPLEX_UNIT_SP, 13);
		lblStatus.setTypeface(null, Typeface.BOLD);
		lblStatus.setPadding(0, Math.round(3 * d), 0, Math.round(8 * d));
		card.addView(lblStatus);

		// Snap Photo button RIGHT ABOVE the preview so users never have to scroll to snap!
		Button btnSnap = new Button(this);
		btnSnap.setText("Snap Photo to PC  (Instant)");
		btnSnap.setBackgroundColor(accent);
		btnSnap.setTextColor(onAccent);
		btnSnap.setTypeface(null, Typeface.BOLD);
		btnSnap.setOnClickListener(new View.OnClickListener() {
			@Override
			public void onClick(View v) {
				CamStreamer cam = CamStreamer.get();
				if (!cam.isRunning()) {
					if (!CamStreamer.hasPermission(CamActivity.this)) {
						CamStreamer.promptPermissionOrSettings(CamActivity.this);
					} else {
						cam.start(CamActivity.this);
						Toast.makeText(CamActivity.this, "Starting camera — tap Snap Photo again!", Toast.LENGTH_SHORT).show();
					}
					refreshUi();
					return;
				}
				if (cam.requestPhotoSnap()) {
					Toast.makeText(CamActivity.this, "Snapped!", Toast.LENGTH_SHORT).show();
				}
				refreshUi();
			}
		});
		LinearLayout.LayoutParams snapLp = new LinearLayout.LayoutParams(
				LinearLayout.LayoutParams.FILL_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT);
		snapLp.bottomMargin = Math.round(10 * d);
		card.addView(btnSnap, snapLp);

		// Full-width, un-cropped preview box (height adapts dynamically to exact camera aspect ratio — 0% bars, 0% crop!)
		int initH = Math.round(240 * d);
		previewBox = new FrameLayout(this);
		previewBox.setBackgroundColor(Color.BLACK);
		previewBox.setClipChildren(true);
		previewBox.setClipToPadding(true);

		previewView = new TextureView(this);
		previewView.setSurfaceTextureListener(new TextureView.SurfaceTextureListener() {
			@Override
			public void onSurfaceTextureAvailable(SurfaceTexture surface, int width, int height) {
				CamStreamer.get().syncDisplayRotation(getCurrentScreenDeg());
				CamStreamer.get().setPreviewTexture(surface);
				updatePreviewLayoutAndTransform(true);
			}
			@Override
			public void onSurfaceTextureSizeChanged(SurfaceTexture surface, int width, int height) {
				updatePreviewLayoutAndTransform(true);
			}
			@Override
			public boolean onSurfaceTextureDestroyed(SurfaceTexture surface) {
				CamStreamer.get().setPreviewTexture(null);
				return true;
			}
			@Override
			public void onSurfaceTextureUpdated(SurfaceTexture surface) { }
		});
		previewBox.addView(previewView, new FrameLayout.LayoutParams(
				FrameLayout.LayoutParams.FILL_PARENT, FrameLayout.LayoutParams.FILL_PARENT));

		LinearLayout.LayoutParams pLp = new LinearLayout.LayoutParams(
				LinearLayout.LayoutParams.FILL_PARENT, initH);
		pLp.bottomMargin = Math.round(12 * d);
		card.addView(previewBox, pLp);

		// Track physical phone tilt so BOTH phone preview AND PC output stay upright (locked OR unlocked!)
		orientListener = new OrientationEventListener(this) {
			@Override
			public void onOrientationChanged(int orientation) {
				if (orientation == OrientationEventListener.ORIENTATION_UNKNOWN) return;
				int snapped;
				if (orientation >= 315 || orientation < 45) snapped = 0;         // portrait upright
				else if (orientation >= 45 && orientation < 135) snapped = 90;   // top edge pointing RIGHT
				else if (orientation >= 135 && orientation < 225) snapped = 180; // upside down
				else snapped = 270;                                              // top edge pointing LEFT
				if (snapped != lastPhysDeg) {
					lastPhysDeg = snapped;
					CamStreamer.get().setPhysicalOrientation(snapped);
					updatePreviewLayoutAndTransform(true);
				}
			}
		};

		// Controls BELOW the preview (scrolls cleanly when portrait preview grows tall!)
		LinearLayout row1 = new LinearLayout(this);
		row1.setOrientation(LinearLayout.HORIZONTAL);
		btnToggle = new Button(this);
		btnToggle.setBackgroundColor(AppTheme.bg(isLight));
		btnToggle.setTextColor(fg);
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
				updatePreviewLayoutAndTransform(true);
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
		tip.setText("Tap Snap Photo above to send an instant frame to your PC clipboard (Ctrl+V) and Pictures folder. Scroll down anytime for Webcam, Mic, Camera Flip, Flash, and Resolution.");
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

	/**
	 * Exact un-cropped full-width preview math (works when screen rotation is LOCKED or UNLOCKED!):
	 * - Camera.setDisplayOrientation(computeDisplayDegForScreen(cid, screenDeg)) maps the real world
	 *   1:1 onto the physical screen in ALL 4 orientations (true mirror — turn phone sideways or upside
	 *   down and your head always stays upright toward the ceiling!).
	 * - Zero black side bars (previewBox matches exact camera frame aspect ratio at 100% card width!).
	 * - Zero cropping (100% of camera resolution visible!) and zero stretching!
	 */
	private void updatePreviewLayoutAndTransform(boolean force) {
		if (previewView == null || previewBox == null) return;
		int screenDeg = getCurrentScreenDeg();
		if (screenDeg != lastScreenDeg) {
			lastScreenDeg = screenDeg;
			CamStreamer.get().syncDisplayRotation(screenDeg);
		}
		int boxW = previewBox.getWidth();
		if (boxW <= 0) return;

		CamStreamer cam = CamStreamer.get();
		int aw = cam.getActualWidth();
		int ah = cam.getActualHeight();
		if (aw <= 0 || ah <= 0) {
			aw = 1280;
			ah = 720;
		}
		// Base TextureView buffer aspect ratio after Camera.setDisplayOrientation(screenDeg)
		boolean windowPortrait = (screenDeg == 0 || screenDeg == 180);
		float dispW = windowPortrait ? Math.min(aw, ah) : Math.max(aw, ah);
		float dispH = windowPortrait ? Math.max(aw, ah) : Math.min(aw, ah);

		// Exact height for 100% full width, 0% crop, 0% black bars!
		int targetH = Math.max(120, Math.round(boxW * (dispH / dispW)));

		if (!force && aw == lastTxW && ah == lastTxH && boxW == lastTxBoxW && screenDeg == lastTxUiRot) {
			return;
		}
		lastTxW = aw; lastTxH = ah; lastTxBoxW = boxW; lastTxUiRot = screenDeg;

		// Update previewBox height cleanly only when it actually changes
		LinearLayout.LayoutParams boxLp = (LinearLayout.LayoutParams) previewBox.getLayoutParams();
		if (boxLp != null && Math.abs(boxLp.height - targetH) > 2) {
			boxLp.height = targetH;
			previewBox.setLayoutParams(boxLp);
		}

		// Identity transform: previewBox aspect ratio matches dispW:dispH identically!
		previewView.setTransform(new Matrix());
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
		int screenDeg = getCurrentScreenDeg();
		lastScreenDeg = screenDeg;
		CamStreamer.get().syncDisplayRotation(screenDeg);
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

		updatePreviewLayoutAndTransform(false);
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
