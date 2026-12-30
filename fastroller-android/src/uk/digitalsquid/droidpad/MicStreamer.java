/*  This file is part of Fastroller.
 *
 *  Fastroller is free software: you can redistribute it and/or modify
 *  it under the terms of the GNU General Public License as published by
 *  the Free Software Foundation, either version 3 of the License, or
 *  (at your option) any later version.
 */

package uk.digitalsquid.droidpad;

import java.io.IOException;
import java.io.OutputStream;
import java.lang.reflect.Method;
import java.net.ServerSocket;
import java.net.Socket;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Context;
import android.content.DialogInterface;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.PackageManager;
import android.media.AudioFormat;
import android.media.AudioRecord;
import android.media.MediaRecorder;
import android.net.Uri;
import android.net.wifi.WifiManager;
import android.os.Build;
import android.os.PowerManager;
import android.os.Process;
import android.preference.PreferenceManager;
import android.provider.Settings;
import android.util.Log;
import android.view.Window;
import android.view.WindowManager;

/**
 * Dedicated low-latency microphone streamer on TCP port 3145.
 * Completely independent from controller port 3141 (zero impact on steering/input latency).
 * Wire format: 12-byte header ("FMIC" + uint32 BE sampleRate + uint32 BE channels=1)
 * followed by raw 16-bit signed LE mono PCM (~10 ms chunks).
 */
public final class MicStreamer {
	private static final String TAG = "FastrollerMic";
	public static final int DEFAULT_PORT = 3145;
	public static final int REQ_RECORD_AUDIO = 4601;

	private static final MicStreamer INSTANCE = new MicStreamer();
	public static MicStreamer get() { return INSTANCE; }

	private final Object lock = new Object();
	private volatile boolean running = false;
	private volatile boolean muted = false;
	private volatile float gain = 1.0f;
	private volatile float level = 0.0f;
	private volatile int sampleRate = 0;
	private volatile String clientIp = "";
	private volatile String statusText = "Mic off";

	private ServerSocket serverSocket = null;
	private Socket activeClient = null;
	private Socket pendingClient = null;
	private Thread acceptThread = null;
	private Thread workerThread = null;
	private PowerManager.WakeLock cpuLock = null;
	private WifiManager.WifiLock wifiLock = null;

	private static final String PREF_MIC_PERM_ASKED = "mic_perm_asked";
	public static final String PREF_MIC_KEEP_SCREEN_ON = "mic_keep_screen_on";

	private MicStreamer() {}

	public boolean isRunning() { return running; }
	public boolean isMuted() { return muted; }
	public float getGain() { return gain; }
	public float getLevel() { return muted ? 0f : level; }
	public int getSampleRate() { return sampleRate; }
	public boolean isClientConnected() { return clientIp.length() > 0; }
	public String getClientIp() { return clientIp; }
	public String getStatusText() { return statusText; }

	public void setMuted(boolean m) {
		this.muted = m;
		if (m) level = 0f;
	}

	public void setGain(float g) {
		if (g < 0f) g = 0f;
		if (g > 2.5f) g = 2.5f;
		this.gain = g;
	}

	public static boolean hasPermission(Context ctx) {
		if (ctx == null) return false;
		if (Build.VERSION.SDK_INT < 23) return true;
		try {
			Method m = Context.class.getMethod("checkSelfPermission", String.class);
			Object res = m.invoke(ctx, "android.permission.RECORD_AUDIO");
			return (res instanceof Integer) && ((Integer) res).intValue() == PackageManager.PERMISSION_GRANTED;
		} catch (Throwable ignored) {
			return true;
		}
	}

	private static Activity hostActivity(Activity act) {
		if (act == null) return null;
		return act.getParent() != null ? act.getParent() : act;
	}

	public static boolean shouldShowRationale(Activity act) {
		Activity host = hostActivity(act);
		if (host == null || Build.VERSION.SDK_INT < 23) return false;
		try {
			Method m = Activity.class.getMethod("shouldShowRequestPermissionRationale", String.class);
			Object res = m.invoke(host, "android.permission.RECORD_AUDIO");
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
					.putBoolean(PREF_MIC_PERM_ASKED, true).commit();
			Method m = Activity.class.getMethod("requestPermissions", String[].class, int.class);
			m.invoke(host, new String[] { "android.permission.RECORD_AUDIO" }, REQ_RECORD_AUDIO);
		} catch (Throwable t) {
			Log.w(TAG, "requestPermissions unavailable", t);
		}
	}

	public static void openAppSettings(Context ctx) {
		if (ctx == null) return;
		try {
			Intent i = new Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS);
			i.setData(Uri.fromParts("package", ctx.getPackageName(), null));
			i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
			ctx.startActivity(i);
		} catch (Throwable t) {
			Log.w(TAG, "Could not open app settings", t);
		}
	}

	public static void showPermissionDialog(final Activity act, final boolean canRetry) {
		final Activity host = hostActivity(act);
		if (host == null || host.isFinishing()) return;
		try {
			AlertDialog.Builder b = new AlertDialog.Builder(host);
			b.setTitle("Microphone Permission Required");
			b.setMessage(canRetry
					? "Fastroller needs Microphone access to stream your phone's mic to your PC. Allow it now or open App Settings."
					: "Microphone permission is turned off for Fastroller. Open Settings -> Permissions -> Microphone -> Allow.");
			b.setPositiveButton("Open Settings", new DialogInterface.OnClickListener() {
				@Override
				public void onClick(DialogInterface dialog, int which) {
					dialog.dismiss();
					openAppSettings(host);
				}
			});
			if (canRetry) {
				b.setNeutralButton("Allow Mic", new DialogInterface.OnClickListener() {
					@Override
					public void onClick(DialogInterface dialog, int which) {
						dialog.dismiss();
						requestPermission(host);
					}
				});
			}
			b.setNegativeButton("Cancel", null);
			b.show();
		} catch (Throwable t) {
			Log.w(TAG, "Could not show permission dialog", t);
		}
	}

	/**
	 * Shows the system prompt on first ask; if already denied before (or permanently denied),
	 * shows an alert dialog with a direct "Open Settings" button.
	 */
	public static void promptPermissionOrSettings(Activity act) {
		Activity host = hostActivity(act);
		if (host == null || Build.VERSION.SDK_INT < 23) return;
		SharedPreferences prefs = PreferenceManager.getDefaultSharedPreferences(host);
		boolean asked = prefs.getBoolean(PREF_MIC_PERM_ASKED, false);
		if (!asked) {
			requestPermission(host);
		} else {
			showPermissionDialog(host, shouldShowRationale(host));
		}
	}

	public static boolean handlePermissionResult(Activity act, int requestCode, int[] grantResults, Runnable onGranted) {
		if (requestCode != REQ_RECORD_AUDIO) return false;
		if (grantResults != null && grantResults.length > 0
				&& grantResults[0] == PackageManager.PERMISSION_GRANTED) {
			get().start(act);
			if (onGranted != null) onGranted.run();
		} else {
			showPermissionDialog(act, shouldShowRationale(act));
		}
		return true;
	}

	public static void setKeepScreenOn(Activity act, boolean keepOn) {
		Activity host = hostActivity(act);
		if (host == null) return;
		try {
			Window win = host.getWindow();
			if (win == null) return;
			if (keepOn) {
				win.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
			} else {
				win.clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
			}
		} catch (Throwable ignored) { }
	}

	private void acquireWakeLocks(Context ctx) {
		if (ctx == null) return;
		Context appCtx = ctx.getApplicationContext();
		try {
			if (cpuLock == null) {
				PowerManager pm = (PowerManager) appCtx.getSystemService(Context.POWER_SERVICE);
				if (pm != null) {
					cpuLock = pm.newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "Fastroller:Mic");
					cpuLock.setReferenceCounted(false);
				}
			}
			if (cpuLock != null && !cpuLock.isHeld()) cpuLock.acquire();
		} catch (Throwable t) {
			Log.w(TAG, "Mic CPU WakeLock unavailable", t);
		}
		try {
			if (wifiLock == null) {
				WifiManager wm = (WifiManager) appCtx.getSystemService(Context.WIFI_SERVICE);
				if (wm != null) {
					int mode = Build.VERSION.SDK_INT >= 29
							? WifiManager.WIFI_MODE_FULL_LOW_LATENCY
							: (Build.VERSION.SDK_INT >= Build.VERSION_CODES.HONEYCOMB_MR1
									? WifiManager.WIFI_MODE_FULL_HIGH_PERF
									: WifiManager.WIFI_MODE_FULL);
					wifiLock = wm.createWifiLock(mode, "Fastroller:MicWifi");
					wifiLock.setReferenceCounted(false);
				}
			}
			if (wifiLock != null && !wifiLock.isHeld()) wifiLock.acquire();
		} catch (Throwable t) {
			Log.w(TAG, "Mic WifiLock unavailable", t);
		}
	}

	private void releaseWakeLocks() {
		try {
			if (cpuLock != null && cpuLock.isHeld()) cpuLock.release();
		} catch (Throwable ignored) { }
		try {
			if (wifiLock != null && wifiLock.isHeld()) wifiLock.release();
		} catch (Throwable ignored) { }
	}

	public boolean start(Context ctx) {
		if (running) return true;
		if (!hasPermission(ctx)) {
			statusText = "Microphone permission required";
			return false;
		}
		synchronized (lock) {
			if (running) return true;
			running = true;
			statusText = "Starting mic on port " + DEFAULT_PORT + "...";
			clientIp = "";
			level = 0f;
		}
		acquireWakeLocks(ctx);
		Thread wt = new Thread(new Runnable() {
			@Override
			public void run() {
				runLoop();
			}
		}, "FastrollerMicLoop");
		wt.setDaemon(true);
		workerThread = wt;
		wt.start();
		return true;
	}

	public void stop() {
		Socket c1;
		Socket c2;
		ServerSocket ss;
		synchronized (lock) {
			running = false;
			c1 = activeClient;
			activeClient = null;
			c2 = pendingClient;
			pendingClient = null;
			ss = serverSocket;
			serverSocket = null;
			clientIp = "";
			level = 0f;
			statusText = "Mic off";
			lock.notifyAll();
		}
		closeQuiet(c1);
		closeQuiet(c2);
		closeQuiet(ss);
		Thread t = workerThread;
		workerThread = null;
		if (t != null && t != Thread.currentThread()) {
			try { t.join(250); } catch (InterruptedException ignored) { }
		}
		acceptThread = null;
		releaseWakeLocks();
	}

	private void runLoop() {
		try {
			Process.setThreadPriority(Process.THREAD_PRIORITY_AUDIO);
		} catch (Throwable ignored) { }

		ServerSocket ss = null;
		try {
			ss = new ServerSocket();
			ss.setReuseAddress(true);
			ss.bind(new java.net.InetSocketAddress(DEFAULT_PORT));
			ss.setSoTimeout(1000);
		} catch (IOException e) {
			Log.e(TAG, "Failed to bind mic port " + DEFAULT_PORT, e);
			synchronized (lock) {
				running = false;
				statusText = "Port " + DEFAULT_PORT + " busy";
			}
			releaseWakeLocks();
			closeQuiet(ss);
			return;
		}
		synchronized (lock) {
			if (!running) {
				closeQuiet(ss);
				return;
			}
			serverSocket = ss;
			statusText = "Waiting for PC on port " + DEFAULT_PORT + "...";
		}

		final ServerSocket listenSock = ss;
		Thread at = new Thread(new Runnable() {
			@Override
			public void run() {
				while (running) {
					Socket incoming;
					try {
						incoming = listenSock.accept();
					} catch (IOException e) {
						continue;
					}
					Socket oldPending = null;
					Socket oldActive = null;
					synchronized (lock) {
						if (!running) {
							oldPending = incoming;
						} else {
							oldPending = pendingClient;
							pendingClient = incoming;
							if (activeClient != null) {
								oldActive = activeClient;
								activeClient = null;
							}
							lock.notifyAll();
						}
					}
					closeQuiet(oldPending);
					closeQuiet(oldActive);
				}
			}
		}, "FastrollerMicAccept");
		at.setDaemon(true);
		acceptThread = at;
		at.start();

		while (running) {
			Socket client = null;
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
				level = 0f;
				if (running && pendingClient == null) {
					statusText = "Waiting for PC on port " + DEFAULT_PORT + "...";
				}
			}
			closeQuiet(client);
		}
		closeQuiet(ss);
	}

	private AudioRecord openRecorder() {
		int[] rates = new int[] { 48000, 44100, 16000 };
		for (int i = 0; i < rates.length; i++) {
			int r = rates[i];
			int minBuf = AudioRecord.getMinBufferSize(r, AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT);
			if (minBuf <= 0) continue;
			int bufSize = Math.max(minBuf * 2, (r / 20) * 2); // >= 50 ms ring
			try {
				AudioRecord ar = new AudioRecord(
						MediaRecorder.AudioSource.MIC,
						r,
						AudioFormat.CHANNEL_IN_MONO,
						AudioFormat.ENCODING_PCM_16BIT,
						bufSize);
				if (ar.getState() == AudioRecord.STATE_INITIALIZED) {
					sampleRate = r;
					return ar;
				}
				ar.release();
			} catch (Throwable t) {
				Log.w(TAG, "AudioRecord failed at " + r + " Hz", t);
			}
		}
		return null;
	}

	private void streamToClient(Socket client) {
		AudioRecord rec = null;
		try {
			client.setTcpNoDelay(true);
			client.setTrafficClass(0x18); // IPTOS_THROUGHPUT | LOWDELAY
			OutputStream out = client.getOutputStream();

			rec = openRecorder();
			if (rec == null) {
				statusText = "Mic unavailable (check permission)";
				Log.e(TAG, "Could not initialize AudioRecord");
				return;
			}

			int sr = sampleRate;
			int chunkSamples = Math.max(160, sr / 100); // ~10 ms
			byte[] pcmBuf = new byte[chunkSamples * 2];

			ByteBuffer hdr = ByteBuffer.allocate(12);
			hdr.order(ByteOrder.BIG_ENDIAN);
			hdr.put((byte) 'F').put((byte) 'M').put((byte) 'I').put((byte) 'C');
			hdr.putInt(sr);
			hdr.putInt(1);
			out.write(hdr.array());
			out.flush();

			rec.startRecording();
			String ip = client.getInetAddress() != null ? client.getInetAddress().getHostAddress() : "PC";
			clientIp = ip;
			statusText = "Streaming " + (sr / 1000) + " kHz to " + ip;

			while (running && activeClient == client) {
				int n = rec.read(pcmBuf, 0, pcmBuf.length);
				if (n <= 0) {
					try { Thread.sleep(2); } catch (InterruptedException ignored) { }
					continue;
				}
				int samples = n / 2;
				int evenBytes = samples * 2;
				if (muted) {
					level = 0f;
					// Send brief keep-alive silence every chunk? Zero-fill avoids socket stall and keeps waveOut smooth
					for (int i = 0; i < evenBytes; i++) pcmBuf[i] = 0;
				} else {
					float g = gain;
					double sumSq = 0.0;
					for (int i = 0; i < evenBytes; i += 2) {
						int lo = pcmBuf[i] & 0xFF;
						int hi = pcmBuf[i + 1];
						int s = (hi << 8) | lo;
						if (g != 1.0f) {
							int v = Math.round(s * g);
							if (v > 32767) v = 32767;
							else if (v < -32768) v = -32768;
							s = v;
							pcmBuf[i] = (byte) (s & 0xFF);
							pcmBuf[i + 1] = (byte) ((s >> 8) & 0xFF);
						}
						double d = s / 32768.0;
						sumSq += d * d;
					}
					float rms = samples > 0 ? (float) Math.sqrt(sumSq / samples) : 0f;
					float boosted = Math.min(1.0f, rms * 3.0f);
					level = level * 0.55f + boosted * 0.45f;
				}
				out.write(pcmBuf, 0, evenBytes);
				out.flush();
			}
		} catch (IOException e) {
			Log.i(TAG, "Mic client disconnected: " + e.getMessage());
		} catch (Throwable t) {
			Log.e(TAG, "Mic stream error", t);
		} finally {
			if (rec != null) {
				try { rec.stop(); } catch (Throwable ignored) { }
				try { rec.release(); } catch (Throwable ignored) { }
			}
		}
	}

	private static void closeQuiet(java.io.Closeable c) {
		if (c != null) {
			try { c.close(); } catch (Throwable ignored) { }
		}
	}
	private static void closeQuiet(Socket s) {
		if (s != null) {
			try { s.close(); } catch (Throwable ignored) { }
		}
	}
	private static void closeQuiet(ServerSocket s) {
		if (s != null) {
			try { s.close(); } catch (Throwable ignored) { }
		}
	}
}
