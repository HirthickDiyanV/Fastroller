/*  This file is part of Fastroller.
 *
 *  Fastroller is free software: you can redistribute it and/or modify
 *  it under the terms of the GNU General Public License as published by
 *  the Free Software Foundation, either version 3 of the License, or
 *  (at your option) any later version.
 */

package uk.digitalsquid.droidpad;

import java.io.BufferedReader;
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.io.InputStreamReader;
import java.lang.reflect.Method;
import java.net.InetSocketAddress;
import java.net.ServerSocket;
import java.net.Socket;
import java.util.List;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Context;
import android.content.DialogInterface;
import android.content.SharedPreferences;
import android.content.pm.PackageManager;
import android.graphics.ImageFormat;
import android.graphics.Rect;
import android.graphics.SurfaceTexture;
import android.graphics.YuvImage;
import android.hardware.Camera;
import android.net.wifi.WifiManager;
import android.os.Build;
import android.os.PowerManager;
import android.preference.PreferenceManager;
import android.util.Log;
import android.view.SurfaceHolder;

/**
 * Dedicated low-latency MJPEG webcam streamer on TCP port 3147.
 * Completely independent from controller (3141) and mic (3145) — can run simultaneously with Mic!
 * Wire format per frame: "FCAM" (4B) + uint32 BE seq (4B) + uint32 BE jpegLen (4B) + JPEG bytes.
 * Control lines from PC: "RES <w> <h>", "CAM front|back", "TORCH on|off", "QUAL <50-95>".
 */
@SuppressWarnings("deprecation")
public final class CamStreamer {
	private static final String TAG = "FastrollerCam";
	public static final int DEFAULT_PORT = 3147;
	public static final int SNAP_DROP_PORT = 3149;
	public static final int SNAP_LISTEN_PORT = 3151;
	public static final int REQ_CAMERA = 4701;
	private static final String PREF_CAM_PERM_ASKED = "cam_perm_asked";
	private static final String PREF_LAST_PC_IP = "last_pc_snap_ip";

	private static final CamStreamer INSTANCE = new CamStreamer();
	public static CamStreamer get() { return INSTANCE; }

	private final Object lock = new Object();
	private final Object camLock = new Object();
	private volatile boolean running = false;
	private volatile boolean useFront = true;
	private volatile boolean torchOn = false;
	private volatile int previewDisplayDeg = 90;
	private volatile int currentScreenDeg = 0;
	private volatile int reqW = 1280;
	private volatile int reqH = 720;
	private volatile int actualW = 0;
	private volatile int actualH = 0;
	private volatile int jpegQuality = 72;
	private volatile String clientIp = "";
	private volatile String lastPcIp = "";
	private volatile Context appCtxRef = null;
	private ServerSocket snapServerSocket = null;
	private volatile boolean snapServerRunning = false;
	private volatile String statusText = "Camera off";
	private volatile int fpsOut = 0;

	private volatile SurfaceHolder previewHolder = null;
	private volatile SurfaceTexture previewTexture = null;
	private volatile int physDeg = 0; // 0=portrait, 90=top RIGHT, 180=upside down, 270=top LEFT
	private volatile int lastSentRot = -1;
	private volatile int lastSentFront = -1;
	private Camera camera = null;
	private int activeCameraId = -1;
	private ServerSocket serverSocket = null;
	private Socket activeClient = null;
	private Socket pendingClient = null;
	private Thread acceptThread = null;
	private Thread workerThread = null;
	private PowerManager.WakeLock cpuLock = null;
	private WifiManager.WifiLock wifiLock = null;

	private volatile byte[] latestJpeg = null;
	private volatile int latestSeq = 0;
	private volatile byte[] pendingSnapJpeg = null;
	private volatile int snapSeq = 0;
	private volatile boolean autoSnapPending = false;
	private volatile boolean autoStopAfterSnap = false;
	private volatile int framesSinceOpen = 0;
	private final Object frameCond = new Object();
	private final Object encCond = new Object();
	private byte[] encPendingData = null;
	private int encPendingW = 0;
	private int encPendingH = 0;
	private Camera encPendingCam = null;
	private Thread encThread = null;
	private volatile boolean encRunning = false;
	private int encodeSeq = 0;
	private long lastFrameEncodeMs = 0;
	private int fpsCounter = 0;
	private long fpsTimerMs = 0;
	private final ByteArrayOutputStream jpegOut = new ByteArrayOutputStream(96 * 1024);

	private CamStreamer() {}

	public boolean isRunning() { return running; }
	public boolean isFrontCamera() { return useFront; }
	public boolean isTorchOn() { return torchOn; }
	public int getReqWidth() { return reqW; }
	public int getReqHeight() { return reqH; }
	public int getActualWidth() { return actualW; }
	public int getActualHeight() { return actualH; }
	public int getPreviewDisplayOrientation() { return previewDisplayDeg; }
	public int getFps() { return fpsOut; }
	public String getClientIp() { return clientIp; }
	public String getStatusText() { return statusText; }

	public void setPreviewHolder(SurfaceHolder holder) {
		this.previewHolder = holder;
		if (running && holder != null) {
			synchronized (camLock) {
				if (camera != null) {
					try {
						camera.stopPreview();
						camera.setPreviewDisplay(holder);
						camera.startPreview();
					} catch (Throwable t) {
						Log.w(TAG, "Attach preview failed", t);
					}
				}
			}
		}
	}

	public void setPreviewTexture(SurfaceTexture tex) {
		this.previewTexture = tex;
		if (running && tex != null) {
			synchronized (camLock) {
				if (camera != null) {
					try {
						camera.stopPreview();
						camera.setPreviewTexture(tex);
						camera.startPreview();
					} catch (Throwable t) {
						Log.w(TAG, "Attach texture preview failed", t);
					}
				}
			}
		}
	}

	public void setPhysicalOrientation(int snappedDeg) {
		int norm = ((snappedDeg % 360) + 360) % 360;
		if (physDeg == norm) return;
		physDeg = norm;
		synchronized (frameCond) { frameCond.notifyAll(); }
	}

	/** Compute the exact CW rotation (0/90/180/270) PC needs so the raw sensor JPEG is always upright. */
	private int computePcAutoRotation() {
		try {
			int cid = activeCameraId >= 0 ? activeCameraId : pickCameraId(useFront);
			if (cid < 0) return 0;
			Camera.CameraInfo info = new Camera.CameraInfo();
			Camera.getCameraInfo(cid, info);
			int orient = ((physDeg + 45) / 90) * 90;
			if (info.facing == Camera.CameraInfo.CAMERA_FACING_FRONT) {
				return (info.orientation - orient + 360) % 360;
			}
			return (info.orientation + orient) % 360;
		} catch (Throwable ignored) {
			return 0;
		}
	}

	/** Compute camera displayOrientation for the current screen rotation (handles locked AND unlocked!). */
	private int computeDisplayDegForScreen(int cid, int screenDeg) {
		try {
			Camera.CameraInfo info = new Camera.CameraInfo();
			Camera.getCameraInfo(cid, info);
			if (info.facing == Camera.CameraInfo.CAMERA_FACING_FRONT) {
				int r = (info.orientation + screenDeg) % 360;
				return (360 - r) % 360;
			}
			return (info.orientation - screenDeg + 360) % 360;
		} catch (Throwable ignored) {
			return 90;
		}
	}

	public void syncDisplayRotation(int screenDeg) {
		currentScreenDeg = ((screenDeg % 360) + 360) % 360;
		int cid = activeCameraId >= 0 ? activeCameraId : pickCameraId(useFront);
		if (cid < 0) return;
		int dispDeg = computeDisplayDegForScreen(cid, currentScreenDeg);
		if (dispDeg == previewDisplayDeg) return;
		previewDisplayDeg = dispDeg;
		synchronized (camLock) {
			if (camera != null) {
				try {
					camera.setDisplayOrientation(dispDeg);
				} catch (Throwable ignored) { }
			}
		}
	}

	/** Compute portrait-locked camera displayOrientation (keeps TextureView buffer upright in portrait hold). */
	private int computePortraitDisplayDeg(int cid) {
		return computeDisplayDegForScreen(cid, 0);
	}

	private static Activity hostActivity(Activity act) {
		if (act == null) return null;
		return act.getParent() != null ? act.getParent() : act;
	}

	public static boolean hasPermission(Context ctx) {
		if (ctx == null) return false;
		if (Build.VERSION.SDK_INT < 23) return true;
		try {
			Method m = Context.class.getMethod("checkSelfPermission", String.class);
			Object res = m.invoke(ctx, "android.permission.CAMERA");
			return (res instanceof Integer) && ((Integer) res).intValue() == PackageManager.PERMISSION_GRANTED;
		} catch (Throwable ignored) {
			return true;
		}
	}

	private static boolean shouldShowRationale(Activity act) {
		Activity host = hostActivity(act);
		if (host == null || Build.VERSION.SDK_INT < 23) return false;
		try {
			Method m = Activity.class.getMethod("shouldShowRequestPermissionRationale", String.class);
			Object res = m.invoke(host, "android.permission.CAMERA");
			return (res instanceof Boolean) && ((Boolean) res).booleanValue();
		} catch (Throwable ignored) {
			return false;
		}
	}

	public static void requestPermission(Activity act) {
		Activity host = hostActivity(act);
		if (host == null || Build.VERSION.SDK_INT < 23) return;
		try {
			PreferenceManager.getDefaultSharedPreferences(host).edit()
					.putBoolean(PREF_CAM_PERM_ASKED, true).commit();
			Method m = Activity.class.getMethod("requestPermissions", String[].class, int.class);
			m.invoke(host, new String[] { "android.permission.CAMERA" }, REQ_CAMERA);
		} catch (Throwable t) {
			Log.w(TAG, "requestPermissions unavailable", t);
		}
	}

	public static void showPermissionDialog(final Activity act, final boolean canRetry) {
		final Activity host = hostActivity(act);
		if (host == null || host.isFinishing()) return;
		try {
			AlertDialog.Builder b = new AlertDialog.Builder(host);
			b.setTitle("Camera Permission Required");
			b.setMessage(canRetry
					? "Fastroller needs Camera access to stream video to your PC webcam. Allow it now or open App Settings."
					: "Camera permission is turned off for Fastroller. Open Settings -> Permissions -> Camera -> Allow.");
			b.setPositiveButton("Open Settings", new DialogInterface.OnClickListener() {
				@Override
				public void onClick(DialogInterface dialog, int which) {
					dialog.dismiss();
					MicStreamer.openAppSettings(host);
				}
			});
			if (canRetry) {
				b.setNeutralButton("Allow Camera", new DialogInterface.OnClickListener() {
					@Override
					public void onClick(DialogInterface dialog, int which) {
						dialog.dismiss();
						requestPermission(host);
					}
				});
			}
			b.setNegativeButton("Cancel", null);
			b.show();
		} catch (Throwable ignored) { }
	}

	public static void promptPermissionOrSettings(Activity act) {
		Activity host = hostActivity(act);
		if (host == null || Build.VERSION.SDK_INT < 23) return;
		SharedPreferences prefs = PreferenceManager.getDefaultSharedPreferences(host);
		if (!prefs.getBoolean(PREF_CAM_PERM_ASKED, false)) {
			requestPermission(host);
		} else {
			showPermissionDialog(host, shouldShowRationale(host));
		}
	}

	public static boolean handlePermissionResult(Activity act, int requestCode, int[] grantResults, Runnable onGranted) {
		if (requestCode != REQ_CAMERA) return false;
		if (grantResults != null && grantResults.length > 0
				&& grantResults[0] == PackageManager.PERMISSION_GRANTED) {
			get().start(act);
			if (onGranted != null) onGranted.run();
		} else {
			showPermissionDialog(act, shouldShowRationale(act));
		}
		return true;
	}

	public void setResolution(int w, int h) {
		if (w < 320 || h < 240) return;
		reqW = w;
		reqH = h;
		if (running) {
			reopenCamera();
		}
	}

	public void setFrontCamera(boolean front) {
		if (useFront == front && running) return;
		useFront = front;
		torchOn = false;
		if (running) {
			reopenCamera();
		}
	}

	public void setTorch(boolean on) {
		torchOn = on;
		synchronized (camLock) {
			applyTorchLocked();
		}
	}

	public void setPreviewDisplayOrientation(int deg) {
		int norm = ((deg % 360) + 360) % 360;
		if (previewDisplayDeg == norm) return;
		previewDisplayDeg = norm;
		synchronized (camLock) {
			if (camera != null) {
				try {
					camera.stopPreview();
					camera.setDisplayOrientation(norm);
					SurfaceHolder holder = previewHolder;
					if (holder != null) camera.setPreviewDisplay(holder);
					camera.startPreview();
				} catch (Throwable ignored) { }
			}
		}
	}

	public void setQuality(int q) {
		jpegQuality = Math.max(45, Math.min(95, q));
	}

	/**
	 * Instant zero-lag photo snap from the already-live camera frame buffer (0-15 ms, no preview freeze!).
	 * Sends over TCP port 3147 as "FSNP" -> PC clipboard & Pictures folder.
	 */
	public boolean requestPhotoSnap() {
		if (!running) {
			statusText = "Start Camera first to snap a photo";
			return false;
		}
		byte[] jpg = latestJpeg;
		if (jpg != null && jpg.length > 0) {
			synchronized (frameCond) {
				pendingSnapJpeg = jpg;
				snapSeq++;
				frameCond.notifyAll();
			}
			statusText = "Photo sent to PC!";
			return true;
		}
		statusText = "Waiting for camera frame...";
		return false;
	}

	private void acquireWakeLocks(Context ctx) {
		if (ctx == null) return;
		Context appCtx = ctx.getApplicationContext();
		try {
			if (cpuLock == null) {
				PowerManager pm = (PowerManager) appCtx.getSystemService(Context.POWER_SERVICE);
				if (pm != null) {
					cpuLock = pm.newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "Fastroller:Cam");
					cpuLock.setReferenceCounted(false);
				}
			}
			if (cpuLock != null && !cpuLock.isHeld()) cpuLock.acquire();
		} catch (Throwable ignored) { }
		try {
			if (wifiLock == null) {
				WifiManager wm = (WifiManager) appCtx.getSystemService(Context.WIFI_SERVICE);
				if (wm != null) {
					int mode = Build.VERSION.SDK_INT >= 29
							? WifiManager.WIFI_MODE_FULL_LOW_LATENCY
							: (Build.VERSION.SDK_INT >= Build.VERSION_CODES.HONEYCOMB_MR1
									? WifiManager.WIFI_MODE_FULL_HIGH_PERF
									: WifiManager.WIFI_MODE_FULL);
					wifiLock = wm.createWifiLock(mode, "Fastroller:CamWifi");
					wifiLock.setReferenceCounted(false);
				}
			}
			if (wifiLock != null && !wifiLock.isHeld()) wifiLock.acquire();
		} catch (Throwable ignored) { }
	}

	private void releaseWakeLocks() {
		try { if (cpuLock != null && cpuLock.isHeld()) cpuLock.release(); } catch (Throwable ignored) { }
		try { if (wifiLock != null && wifiLock.isHeld()) wifiLock.release(); } catch (Throwable ignored) { }
	}

	/**
	 * Lightweight socket-only snap listener on port 3151 (ZERO camera hardware open, ZERO privacy dot,
	 * ZERO foreground service/notification!). Runs while Fastroller is open on ANY tab so PC can
	 * trigger one-shot photo snaps without manually starting the webcam.
	 */
	public void ensureSnapListener(Context ctx) {
		if (ctx != null) {
			appCtxRef = ctx.getApplicationContext();
			if (lastPcIp.length() == 0) {
				try {
					lastPcIp = PreferenceManager.getDefaultSharedPreferences(appCtxRef)
							.getString(PREF_LAST_PC_IP, "");
				} catch (Throwable ignored) { }
			}
		}
		if (snapServerRunning) return;
		synchronized (lock) {
			if (snapServerRunning) return;
			snapServerRunning = true;
		}
		Thread st = new Thread(new Runnable() {
			@Override
			public void run() {
				ServerSocket ss = null;
				try {
					ss = new ServerSocket();
					ss.setReuseAddress(true);
					ss.bind(new InetSocketAddress(SNAP_LISTEN_PORT));
					snapServerSocket = ss;
					while (snapServerRunning) {
						Socket c;
						try { c = ss.accept(); } catch (IOException e) { break; }
						handleSnapClient(c);
					}
				} catch (Throwable t) {
					Log.w(TAG, "Snap listener unavailable: " + t.getMessage());
				} finally {
					snapServerRunning = false;
					snapServerSocket = null;
					closeQuiet(ss);
				}
			}
		}, "FastrollerSnapListen");
		st.setDaemon(true);
		st.start();
	}

	private void rememberPcIp(String ip) {
		if (ip == null || ip.length() == 0) return;
		if ("127.0.0.1".equals(ip) || "::1".equals(ip) || "localhost".equalsIgnoreCase(ip)) return;
		lastPcIp = ip;
		if (appCtxRef != null) {
			try {
				PreferenceManager.getDefaultSharedPreferences(appCtxRef).edit()
						.putString(PREF_LAST_PC_IP, ip).commit();
			} catch (Throwable ignored) { }
		}
	}

	private void handleSnapClient(final Socket client) {
		Thread t = new Thread(new Runnable() {
			@Override
			public void run() {
				try {
					client.setSoTimeout(3000);
					client.setTcpNoDelay(true);
					if (client.getInetAddress() != null) {
						rememberPcIp(client.getInetAddress().getHostAddress());
					}
					BufferedReader br = new BufferedReader(new InputStreamReader(client.getInputStream(), "UTF-8"));
					String line;
					int w = reqW, h = reqH;
					boolean front = useFront;
					boolean doSnap = false;
					while ((line = br.readLine()) != null) {
						String cmd = line.trim();
						if (cmd.length() == 0) continue;
						String[] parts = cmd.split("\\s+");
						if ("RES".equalsIgnoreCase(parts[0]) && parts.length >= 3) {
							w = Integer.parseInt(parts[1]);
							h = Integer.parseInt(parts[2]);
						} else if ("CAM".equalsIgnoreCase(parts[0]) && parts.length >= 2) {
							front = "front".equalsIgnoreCase(parts[1]);
						} else if ("SNAP_ONCE".equalsIgnoreCase(parts[0]) || "SNAP".equalsIgnoreCase(parts[0])) {
							doSnap = true;
							break;
						}
					}
					if (!doSnap) return;
					byte[] jpg = null;
					int rot = 0;
					boolean isFront = useFront;
					if (running && latestJpeg != null && latestJpeg.length > 0) {
						jpg = latestJpeg;
						rot = computePcAutoRotation();
						isFront = useFront;
					} else {
						reqW = w;
						reqH = h;
						useFront = front;
						isFront = front;
						jpg = captureOneShotJpeg(w, h, front);
						rot = computePcAutoRotation();
					}
					if (jpg != null && jpg.length > 0) {
						DataOutputStream out = new DataOutputStream(client.getOutputStream());
						writeFrotAndFsnp(out, rot, isFront, 1, jpg);
						statusText = "Photo sent to PC (" + (jpg.length / 1024) + " KB)!";
					}
				} catch (Throwable e) {
					Log.w(TAG, "Snap client error: " + e.getMessage());
				} finally {
					closeQuiet(client);
				}
			}
		}, "FastrollerSnapCli");
		t.setDaemon(true);
		t.start();
	}

	private void writeFrotAndFsnp(DataOutputStream out, int rot, boolean isFront, int seq, byte[] jpg) throws IOException {
		out.writeByte('F'); out.writeByte('R'); out.writeByte('O'); out.writeByte('T');
		out.writeInt(rot);
		out.writeInt(isFront ? 1 : 0);
		out.writeByte('F'); out.writeByte('S'); out.writeByte('N'); out.writeByte('P');
		out.writeInt(seq);
		out.writeInt(jpg.length);
		out.write(jpg, 0, jpg.length);
		out.flush();
	}

	/** Briefly open camera off-screen (3 frames for exposure), return JPEG, and release camera immediately. */
	private byte[] captureOneShotJpeg(int targetW, int targetH, boolean wantFront) {
		if (appCtxRef != null && !hasPermission(appCtxRef)) {
			statusText = "Camera permission required";
			return null;
		}
		final Object done = new Object();
		final byte[][] holder = new byte[1][];
		final int[] count = new int[1];
		final boolean[] finished = new boolean[1];
		Camera tmpCam = null;
		SurfaceTexture tmpTex = null;
		synchronized (camLock) {
			if (camera != null && latestJpeg != null) {
				return latestJpeg;
			}
			try {
				int cid = pickCameraId(wantFront);
				if (cid < 0) return null;
				activeCameraId = cid;
				tmpCam = Camera.open(cid);
				Camera.Parameters p = tmpCam.getParameters();
				p.setPreviewFormat(ImageFormat.NV21);
				Camera.Size chosen = pickBestSize(p.getSupportedPreviewSizes(), targetW, targetH);
				final int w = chosen != null ? chosen.width : 640;
				final int h = chosen != null ? chosen.height : 480;
				if (chosen != null) p.setPreviewSize(w, h);
				tmpCam.setParameters(p);
				if (Build.VERSION.SDK_INT >= 11) {
					tmpTex = new SurfaceTexture(10);
					tmpCam.setPreviewTexture(tmpTex);
				}
				final Rect rect = new Rect(0, 0, w, h);
				final Camera fCam = tmpCam;
				fCam.setPreviewCallback(new Camera.PreviewCallback() {
					@Override
					public void onPreviewFrame(byte[] data, Camera c) {
						if (finished[0] || data == null) return;
						count[0]++;
						if (count[0] < 3) return;
						finished[0] = true;
						try {
							ByteArrayOutputStream bos = new ByteArrayOutputStream(64 * 1024);
							new YuvImage(data, ImageFormat.NV21, w, h, null).compressToJpeg(rect, 80, bos);
							holder[0] = bos.toByteArray();
						} catch (Throwable ignored) { }
						synchronized (done) { done.notifyAll(); }
					}
				});
				tmpCam.startPreview();
			} catch (Throwable t) {
				Log.w(TAG, "One-shot camera open failed: " + t.getMessage());
				if (tmpCam != null) try { tmpCam.release(); } catch (Throwable ignored) { }
				if (tmpTex != null && Build.VERSION.SDK_INT >= 11) try { tmpTex.release(); } catch (Throwable ignored) { }
				return null;
			}
			// Wait up to 2.5 s for frame #3
			synchronized (done) {
				long end = System.currentTimeMillis() + 2500;
				while (!finished[0] && System.currentTimeMillis() < end) {
					try { done.wait(250); } catch (InterruptedException ignored) { }
				}
			}
			try { tmpCam.setPreviewCallback(null); } catch (Throwable ignored) { }
			try { tmpCam.stopPreview(); } catch (Throwable ignored) { }
			try { tmpCam.release(); } catch (Throwable ignored) { }
			if (tmpTex != null && Build.VERSION.SDK_INT >= 11) try { tmpTex.release(); } catch (Throwable ignored) { }
		}
		return holder[0];
	}

	/** Push an instant one-shot snap directly to PC port 3149 (USB ADB reverse or last Wi-Fi PC IP). */
	private boolean pushSnapToPc(byte[] jpg, int rot, boolean isFront) {
		String[] targets = lastPcIp.length() > 0
				? new String[] { "127.0.0.1", lastPcIp }
				: new String[] { "127.0.0.1" };
		for (String host : targets) {
			Socket s = null;
			try {
				s = new Socket();
				s.connect(new InetSocketAddress(host, SNAP_DROP_PORT), 1200);
				s.setTcpNoDelay(true);
				DataOutputStream out = new DataOutputStream(s.getOutputStream());
				writeFrotAndFsnp(out, rot, isFront, ++encodeSeq, jpg);
				return true;
			} catch (Throwable ignored) {
			} finally {
				closeQuiet(s);
			}
		}
		return false;
	}

	/**
	 * One-tap photo snap even when Webcam is OFF:
	 * - If webcam is already running, snaps immediately from live buffer (0-15 ms).
	 * - If stopped, captures one shot off-screen and pushes straight to PC port 3149 (USB reverse or last Wi-Fi PC IP),
	 *   then releases the camera immediately!
	 */
	public boolean startAndSnap(final Context ctx) {
		if (ctx != null) appCtxRef = ctx.getApplicationContext();
		if (running) {
			autoStopAfterSnap = false;
			if (activeClient != null) {
				return requestPhotoSnap();
			}
			final byte[] jpg = latestJpeg;
			if (jpg != null && jpg.length > 0) {
				final int rot = computePcAutoRotation();
				final boolean isF = useFront;
				new Thread(new Runnable() {
					@Override public void run() {
						statusText = pushSnapToPc(jpg, rot, isF)
								? "Photo sent to PC (" + (jpg.length / 1024) + " KB)!"
								: "Open Fastroller PC to receive snap";
					}
				}, "FastrollerSnapPush").start();
				return true;
			}
		}
		if (!hasPermission(ctx)) {
			statusText = "Camera permission required";
			return false;
		}
		statusText = "Snapping photo...";
		new Thread(new Runnable() {
			@Override public void run() {
				byte[] jpg = captureOneShotJpeg(reqW, reqH, useFront);
				if (jpg == null || jpg.length == 0) {
					statusText = "Could not capture photo";
					return;
				}
				int rot = computePcAutoRotation();
				boolean ok = pushSnapToPc(jpg, rot, useFront);
				statusText = ok
						? "Photo sent to PC (" + (jpg.length / 1024) + " KB)!"
						: "Open Fastroller PC to receive snap";
			}
		}, "FastrollerQuickSnap").start();
		return true;
	}

	public boolean start(Context ctx) {
		if (running) {
			// User manually tapped Start Webcam during a quick-snap -> keep streaming!
			autoStopAfterSnap = false;
			return true;
		}
		if (!hasPermission(ctx)) {
			statusText = "Camera permission required";
			return false;
		}
		synchronized (lock) {
			if (running) return true;
			running = true;
			clientIp = "";
			fpsOut = 0;
			latestJpeg = null;
			framesSinceOpen = 0;
			statusText = autoSnapPending ? "Snapping photo..." : "Opening camera...";
		}
		acquireWakeLocks(ctx);
		startEncoderThread();
		Thread wt = new Thread(new Runnable() {
			@Override
			public void run() {
				runLoop();
			}
		}, "FastrollerCamLoop");
		wt.setDaemon(true);
		workerThread = wt;
		wt.start();
		return true;
	}

	private void startEncoderThread() {
		encRunning = true;
		Thread et = new Thread(new Runnable() {
			@Override
			public void run() {
				while (encRunning) {
					byte[] data = null;
					int w = 0, h = 0;
					Camera origCam = null;
					synchronized (encCond) {
						while (encRunning && encPendingData == null) {
							try { encCond.wait(250); } catch (InterruptedException ignored) { }
						}
						if (!encRunning) break;
						data = encPendingData;
						w = encPendingW;
						h = encPendingH;
						origCam = encPendingCam;
						encPendingData = null;
						encPendingCam = null;
					}
					if (data == null || w <= 0 || h <= 0) continue;
					try {
						long now = System.currentTimeMillis();
						Rect rect = new Rect(0, 0, w, h);
						jpegOut.reset();
						YuvImage yuv = new YuvImage(data, ImageFormat.NV21, w, h, null);
						yuv.compressToJpeg(rect, jpegQuality, jpegOut);
						byte[] jpg = jpegOut.toByteArray();
						int fc = ++framesSinceOpen;
						synchronized (frameCond) {
							latestJpeg = jpg;
							latestSeq = ++encodeSeq;
							if (autoSnapPending && fc >= 3) {
								autoSnapPending = false;
								pendingSnapJpeg = jpg;
								snapSeq++;
							}
							frameCond.notifyAll();
						}
						fpsCounter++;
						if (now - fpsTimerMs >= 1000) {
							fpsOut = fpsCounter;
							fpsCounter = 0;
							fpsTimerMs = now;
						}
					} catch (Throwable t) {
						Log.w(TAG, "JPEG encode error", t);
					} finally {
						synchronized (camLock) {
							if (camera != null && camera == origCam) {
								try { camera.addCallbackBuffer(data); } catch (Throwable ignored) { }
							}
						}
					}
				}
			}
		}, "FastrollerCamEnc");
		et.setDaemon(true);
		encThread = et;
		et.start();
	}

	private void stopEncoderThread() {
		encRunning = false;
		synchronized (encCond) {
			encPendingData = null;
			encPendingCam = null;
			encCond.notifyAll();
		}
		encThread = null;
	}

	public void stop() {
		Socket c1, c2;
		ServerSocket ss;
		synchronized (lock) {
			running = false;
			autoSnapPending = false;
			autoStopAfterSnap = false;
			c1 = activeClient; activeClient = null;
			c2 = pendingClient; pendingClient = null;
			ss = serverSocket; serverSocket = null;
			clientIp = "";
			fpsOut = 0;
			statusText = "Camera off";
			lock.notifyAll();
		}
		synchronized (frameCond) { frameCond.notifyAll(); }
		stopEncoderThread();
		closeQuiet(c1);
		closeQuiet(c2);
		closeQuiet(ss);
		closeCamera();
		Thread t = workerThread;
		workerThread = null;
		if (t != null && t != Thread.currentThread()) {
			try { t.join(400); } catch (InterruptedException ignored) { }
		}
		acceptThread = null;
		releaseWakeLocks();
	}

	private int pickCameraId(boolean wantFront) {
		int target = wantFront ? Camera.CameraInfo.CAMERA_FACING_FRONT : Camera.CameraInfo.CAMERA_FACING_BACK;
		int count = Camera.getNumberOfCameras();
		if (count <= 0) return -1;
		Camera.CameraInfo info = new Camera.CameraInfo();
		for (int i = 0; i < count; i++) {
			Camera.getCameraInfo(i, info);
			if (info.facing == target) return i;
		}
		return 0;
	}

	private void applyTorchLocked() {
		if (camera == null || useFront) return;
		try {
			Camera.Parameters p = camera.getParameters();
			List<String> modes = p.getSupportedFlashModes();
			if (modes != null) {
				String want = torchOn ? Camera.Parameters.FLASH_MODE_TORCH : Camera.Parameters.FLASH_MODE_OFF;
				if (modes.contains(want)) {
					p.setFlashMode(want);
					camera.setParameters(p);
				}
			}
		} catch (Throwable ignored) { }
	}

	private Camera.Size pickBestSize(List<Camera.Size> sizes, int targetW, int targetH) {
		if (sizes == null || sizes.isEmpty()) return null;
		Camera.Size best = sizes.get(0);
		int bestScore = Integer.MAX_VALUE;
		for (Camera.Size s : sizes) {
			int score = Math.abs(s.width - targetW) * 2 + Math.abs(s.height - targetH) * 2;
			if (score < bestScore) {
				bestScore = score;
				best = s;
			}
		}
		return best;
	}

	private boolean openCamera() {
		synchronized (camLock) {
			closeCameraLocked();
			try {
				int cid = pickCameraId(useFront);
				if (cid < 0) {
					statusText = "No camera found";
					return false;
				}
				camera = Camera.open(cid);
				activeCameraId = cid;
				Camera.Parameters p = camera.getParameters();
				p.setPreviewFormat(ImageFormat.NV21);
				Camera.Size chosen = pickBestSize(p.getSupportedPreviewSizes(), reqW, reqH);
				if (chosen != null) {
					p.setPreviewSize(chosen.width, chosen.height);
					actualW = chosen.width;
					actualH = chosen.height;
				}
				List<String> focusModes = p.getSupportedFocusModes();
				if (focusModes != null && focusModes.contains(Camera.Parameters.FOCUS_MODE_CONTINUOUS_VIDEO)) {
					p.setFocusMode(Camera.Parameters.FOCUS_MODE_CONTINUOUS_VIDEO);
				}
				// Pick highest supported FPS range (prefers locked 30fps or up to 60fps instead of dim-room 15fps!)
				try {
					List<int[]> fpsRanges = p.getSupportedPreviewFpsRange();
					if (fpsRanges != null && !fpsRanges.isEmpty()) {
						int bestLo = 0, bestHi = 0;
						for (int[] r : fpsRanges) {
							if (r[1] <= 60500 && (r[1] > bestHi || (r[1] == bestHi && r[0] > bestLo))) {
								bestLo = r[0];
								bestHi = r[1];
							}
						}
						if (bestHi > 0) p.setPreviewFpsRange(bestLo, bestHi);
					}
				} catch (Throwable ignored) { }
				camera.setParameters(p);
				int dispDeg = computeDisplayDegForScreen(cid, currentScreenDeg);
				previewDisplayDeg = dispDeg;
				try { camera.setDisplayOrientation(dispDeg); } catch (Throwable ignored) { }
				SurfaceTexture tex = previewTexture;
				SurfaceHolder holder = previewHolder;
				if (tex != null && Build.VERSION.SDK_INT >= 11) {
					try { camera.setPreviewTexture(tex); } catch (Throwable ignored) { }
				} else if (holder != null) {
					try { camera.setPreviewDisplay(holder); } catch (Throwable ignored) { }
				}
				applyTorchLocked();

				final int w = actualW;
				final int h = actualH;
				// Pre-allocate 3 reusable NV21 buffers (eliminates 1.4-3.1 MB/frame GC stalls!)
				int bits = ImageFormat.getBitsPerPixel(ImageFormat.NV21);
				int bufSize = (w * h * (bits > 0 ? bits : 12)) / 8;
				camera.setPreviewCallbackWithBuffer(null);
				for (int bi = 0; bi < 3; bi++) {
					camera.addCallbackBuffer(new byte[bufSize]);
				}
				camera.setPreviewCallbackWithBuffer(new Camera.PreviewCallback() {
					@Override
					public void onPreviewFrame(byte[] data, Camera cam) {
						if (!running || data == null || w <= 0 || h <= 0) {
							if (data != null && cam != null) {
								try { cam.addCallbackBuffer(data); } catch (Throwable ignored) { }
							}
							return;
						}
						long now = System.currentTimeMillis();
						// Cap encode rate at ~60 fps (actual FPS tracks camera sensor max smoothly!)
						if (now - lastFrameEncodeMs < 16) {
							try { cam.addCallbackBuffer(data); } catch (Throwable ignored) { }
							return;
						}
						lastFrameEncodeMs = now;
						byte[] dropped = null;
						synchronized (encCond) {
							dropped = encPendingData;
							encPendingData = data;
							encPendingW = w;
							encPendingH = h;
							encPendingCam = cam;
							encCond.notifyAll();
						}
						// Recycle stale unencoded buffer immediately (keeps latency at 1 frame max!)
						if (dropped != null) {
							try { cam.addCallbackBuffer(dropped); } catch (Throwable ignored) { }
						}
					}
				});
				camera.startPreview();
				statusText = "Ready (" + actualW + "x" + actualH + ") — port " + DEFAULT_PORT;
				return true;
			} catch (Throwable t) {
				Log.e(TAG, "Camera open failed", t);
				statusText = "Camera busy or unavailable";
				closeCameraLocked();
				return false;
			}
		}
	}

	private void reopenCamera() {
		if (!running) return;
		new Thread(new Runnable() {
			@Override
			public void run() {
				openCamera();
			}
		}, "FastrollerCamReopen").start();
	}

	private void closeCamera() {
		synchronized (camLock) {
			closeCameraLocked();
		}
	}

	private void closeCameraLocked() {
		if (camera != null) {
			try { camera.setPreviewCallback(null); } catch (Throwable ignored) { }
			try { camera.stopPreview(); } catch (Throwable ignored) { }
			try { camera.release(); } catch (Throwable ignored) { }
			camera = null;
			activeCameraId = -1;
		}
	}

	private void runLoop() {
		if (!openCamera()) {
			synchronized (lock) { running = false; }
			releaseWakeLocks();
			return;
		}
		ServerSocket ss = null;
		try {
			ss = new ServerSocket();
			ss.setReuseAddress(true);
			ss.bind(new InetSocketAddress(DEFAULT_PORT));
			ss.setSoTimeout(1000);
		} catch (IOException e) {
			Log.e(TAG, "Failed to bind cam port " + DEFAULT_PORT, e);
			synchronized (lock) {
				running = false;
				statusText = "Port " + DEFAULT_PORT + " busy";
			}
			closeCamera();
			releaseWakeLocks();
			closeQuiet(ss);
			return;
		}
		synchronized (lock) {
			if (!running) {
				closeCamera();
				closeQuiet(ss);
				return;
			}
			serverSocket = ss;
			statusText = "Waiting for PC (" + actualW + "x" + actualH + ") on port " + DEFAULT_PORT;
		}

		final ServerSocket listenSock = ss;
		Thread at = new Thread(new Runnable() {
			@Override
			public void run() {
				while (running) {
					Socket inc;
					try { inc = listenSock.accept(); } catch (IOException e) { continue; }
					Socket oldP = null, oldA = null;
					synchronized (lock) {
						if (!running) {
							oldP = inc;
						} else {
							oldP = pendingClient;
							pendingClient = inc;
							if (activeClient != null) {
								oldA = activeClient;
								activeClient = null;
							}
							lock.notifyAll();
						}
					}
					synchronized (frameCond) { frameCond.notifyAll(); }
					closeQuiet(oldP);
					closeQuiet(oldA);
				}
			}
		}, "FastrollerCamAccept");
		at.setDaemon(true);
		acceptThread = at;
		at.start();

		while (running) {
			Socket client;
			synchronized (lock) {
				while (running && pendingClient == null) {
					try { lock.wait(400); } catch (InterruptedException ignored) { }
				}
				if (!running) break;
				client = pendingClient;
				pendingClient = null;
				activeClient = client;
			}
			streamToClient(client);
			synchronized (lock) {
				if (activeClient == client) activeClient = null;
				clientIp = "";
				if (running && pendingClient == null) {
					statusText = "Waiting for PC (" + actualW + "x" + actualH + ") on port " + DEFAULT_PORT;
				}
			}
			closeQuiet(client);
		}
		closeCamera();
		closeQuiet(ss);
		releaseWakeLocks();
	}

	private void streamToClient(final Socket client) {
		Thread cmdThread = null;
		try {
			client.setTcpNoDelay(true);
			client.setSendBufferSize(256 * 1024);
			final BufferedReader br = new BufferedReader(new InputStreamReader(client.getInputStream(), "UTF-8"));
			cmdThread = new Thread(new Runnable() {
				@Override
				public void run() {
					try {
						String line;
						while (running && activeClient == client && (line = br.readLine()) != null) {
							handleCmd(line.trim());
						}
					} catch (IOException ignored) { }
				}
			}, "FastrollerCamCmd");
			cmdThread.setDaemon(true);
			cmdThread.start();

			DataOutputStream out = new DataOutputStream(client.getOutputStream());
			String ip = client.getInetAddress() != null ? client.getInetAddress().getHostAddress() : "PC";
			clientIp = ip;
			rememberPcIp(ip);
			statusText = "Streaming " + actualW + "x" + actualH + " to " + ip;

			int lastSent = 0;
			int lastSnapSent = 0;
			lastSentRot = -1;
			lastSentFront = -1;
			while (running && activeClient == client) {
				int curRot = computePcAutoRotation();
				int curFront = useFront ? 1 : 0;
				if (curRot != lastSentRot || curFront != lastSentFront) {
					out.writeByte('F');
					out.writeByte('R');
					out.writeByte('O');
					out.writeByte('T');
					out.writeInt(curRot);
					out.writeInt(curFront);
					out.flush();
					lastSentRot = curRot;
					lastSentFront = curFront;
				}
				byte[] jpg = null;
				byte[] snap = null;
				int seq = 0;
				int sSeq = 0;
				synchronized (frameCond) {
					while (running && activeClient == client
							&& (latestJpeg == null || latestSeq == lastSent)
							&& (pendingSnapJpeg == null || snapSeq == lastSnapSent)) {
						try { frameCond.wait(300); } catch (InterruptedException ignored) { }
					}
					if (!running || activeClient != client) break;
					if (pendingSnapJpeg != null && snapSeq != lastSnapSent) {
						snap = pendingSnapJpeg;
						sSeq = snapSeq;
						pendingSnapJpeg = null;
					} else if (latestJpeg != null && latestSeq != lastSent) {
						jpg = latestJpeg;
						seq = latestSeq;
					}
				}
				if (snap != null && snap.length > 0) {
					out.writeByte('F');
					out.writeByte('S');
					out.writeByte('N');
					out.writeByte('P');
					out.writeInt(sSeq);
					out.writeInt(snap.length);
					out.write(snap, 0, snap.length);
					out.flush();
					lastSnapSent = sSeq;
					statusText = "Photo sent to PC (" + (snap.length / 1024) + " KB)!";
					if (autoStopAfterSnap) {
						autoStopAfterSnap = false;
						new Thread(new Runnable() {
							@Override public void run() { stop(); }
						}, "FastrollerCamAutoStop").start();
						return;
					}
					continue;
				}
				if (jpg == null || jpg.length == 0) continue;
				out.writeByte('F');
				out.writeByte('C');
				out.writeByte('A');
				out.writeByte('M');
				out.writeInt(seq);
				out.writeInt(jpg.length);
				out.write(jpg, 0, jpg.length);
				out.flush();
				lastSent = seq;
				statusText = "Streaming " + actualW + "x" + actualH + " · " + fpsOut + " fps -> " + ip;
			}
		} catch (IOException e) {
			Log.i(TAG, "Cam client disconnected: " + e.getMessage());
		} catch (Throwable t) {
			Log.e(TAG, "Cam stream error", t);
		}
	}

	private void handleCmd(String cmd) {
		if (cmd == null || cmd.length() == 0) return;
		try {
			String[] parts = cmd.split("\\s+");
			if ("RES".equalsIgnoreCase(parts[0]) && parts.length >= 3) {
				setResolution(Integer.parseInt(parts[1]), Integer.parseInt(parts[2]));
			} else if ("CAM".equalsIgnoreCase(parts[0]) && parts.length >= 2) {
				setFrontCamera("front".equalsIgnoreCase(parts[1]));
			} else if ("TORCH".equalsIgnoreCase(parts[0]) && parts.length >= 2) {
				setTorch("on".equalsIgnoreCase(parts[1]));
			} else if ("QUAL".equalsIgnoreCase(parts[0]) && parts.length >= 2) {
				setQuality(Integer.parseInt(parts[1]));
			} else if ("SNAP".equalsIgnoreCase(parts[0])) {
				requestPhotoSnap();
			}
		} catch (Throwable ignored) { }
	}

	private static void closeQuiet(java.io.Closeable c) {
		if (c != null) try { c.close(); } catch (Throwable ignored) { }
	}
	private static void closeQuiet(Socket s) {
		if (s != null) try { s.close(); } catch (Throwable ignored) { }
	}
	private static void closeQuiet(ServerSocket s) {
		if (s != null) try { s.close(); } catch (Throwable ignored) { }
	}
}
