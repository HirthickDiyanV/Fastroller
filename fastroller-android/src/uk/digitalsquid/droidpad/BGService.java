/*  This file is part of DroidPad.
 *
 *  DroidPad is free software: you can redistribute it and/or modify
 *  it under the terms of the GNU General Public License as published by
 *  the Free Software Foundation, either version 3 of the License, or
 *  (at your option) any later version.
 *
 *  DroidPad is distributed in the hope that it will be useful,
 *  but WITHOUT ANY WARRANTY; without even the implied warranty of
 *  MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
 *  GNU General Public License for more details.
 *
 *  You should have received a copy of the GNU General Public License
 *  along with DroidPad.  If not, see <http://www.gnu.org/licenses/>.
 */

package uk.digitalsquid.droidpad;

import java.net.InetAddress;
import java.util.UUID;

import org.spongycastle.crypto.tls.TlsPSKIdentity;

import uk.digitalsquid.droidpad.Pairing.DevicePair;
import uk.digitalsquid.droidpad.buttons.Layout;
import uk.digitalsquid.droidpad.buttons.ModeSpec;
import android.annotation.SuppressLint;
import android.app.Service;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.SharedPreferences.Editor;
import android.hardware.Sensor;
import android.hardware.SensorEvent;
import android.hardware.SensorEventListener;
import android.hardware.SensorManager;
import android.net.wifi.WifiInfo;
import android.net.wifi.WifiManager;
import android.net.wifi.WifiManager.MulticastLock;
import android.net.wifi.WifiManager.WifiLock;
import android.os.AsyncTask;
import android.os.Binder;
import android.os.Build;
import android.os.IBinder;
import android.os.Vibrator;
import java.lang.reflect.Method;
import android.preference.PreferenceManager;
import android.view.Display;
import android.view.Surface;
import android.view.WindowManager;
import android.util.Log;
import android.widget.Toast;

/**
 * Backend service that runs the service that communicates with the computer.
 * @author william
 *
 */
public class BGService extends Service implements ConnectionCallbacks, LogTag {
	
	public static final String MODE_SPEC = "uk.digitalsquid.droidpad.BGService.ModeSpec";
	
	public static final String INTENT_STATUSUPDATE = "uk.digitalsquid.droidpad.BGService.Status";
	public static final String INTENT_ALERT = "uk.digitalsquid.droidpad.BGService.Alert";
	public static final String INTENT_EXTRA_STATE = "uk.digitalsquid.droidpad.BGService.Status.State";
	public static final String INTENT_EXTRA_IP = "uk.digitalsquid.droidpad.BGService.Status.Ip";
	public static final String INTENT_EXTRA_ALERT_TYPE = "uk.digitalsquid.droidpad.BGService.Alert.Type";
	public static final int STATE_CONNECTED = 1;
	public static final int STATE_WAITING = 2;
	public static final int STATE_CONNECTION_LOST = 3;
	
	public static final class Calibration {
		public final float x, y;
		public Calibration(float x, float y) {
			this.x = x;
			this.y = y;
		}
		public Calibration(SharedPreferences prefs) {
			// FIXME: Use proper calibration rather than this?
			x = prefs.getFloat("calibX", 0);
			y = prefs.getFloat("calibY", 0);
		}
		
		public void save(SharedPreferences prefs) {
			Editor prefEd = prefs.edit();
			prefEd.putFloat("calibX", x);
			prefEd.putFloat("calibY", y);
			prefEd.commit();
		}
	}
	
	private App app;
	private SharedPreferences prefs;
	private SensorManager sm;
	private Vibrator vibrator;
	private Method vibEffectCreateOneShot;
	private Method vibVibrateEffect;
	private long lastRumbleMs = 0;
	private Display display;
	
	private WifiLock wifiLock;
	private MulticastLock multicastLock;
	/**
	 * If <code>true</code>, {@link WifiLock} and {@link MulticastLock} are
	 * currently locked.
	 */
	private boolean locksLocked;
	private InetAddress wifiAddr;
	private MDNSBroadcaster mdns;
	
	private int state = 0;
	private String connectedPc = "Computer"; // Temp placeholder text
	private int port;
	
	private ModeSpec spec = new ModeSpec();
	private Calibration calibration;
	
	private Connection connection;
	private SecureConnection secureConnection;
	private ConnectionInfo activeConnectionInfo;
	
	private final Vec3 accelerometer = new Vec3();
	/**
	 * Integrated from the gyroscope
	 */
	private final Vec3 rotation = new Vec3();
	private final Vec3 rotationalVelocity = new Vec3();
	/**
	 * Rotation about the world's z axis, rather than the phone's.
	 */
	private float worldRotation;
	private final float[] rotMat = new float[9];
	private final float[] pointerRay = new float[3];
	private volatile boolean pointerRayAvailable = false;
	/**
	 * Data which the user has inputed onscreen.
	 */
	private Layout screenData;
	
	@Override
	public void onCreate() {
		super.onCreate();
		app = (App) getApplication();
		
		// Load preferences
		prefs = PreferenceManager.getDefaultSharedPreferences(this);
		calibration = new Calibration(prefs);
		try {
			port = Integer.valueOf(prefs.getString("portnumber", "3141"));
		} catch (ClassCastException e) {
			Log.e(TAG, "ERROR: Invalid preference", e);
			Toast.makeText(this, "Invalid port number", Toast.LENGTH_LONG).show();
			port = 3141;
		} catch (NumberFormatException e) {
			Log.e(TAG, "ERROR: Invalid preference", e);
			Toast.makeText(this, "Invalid port number", Toast.LENGTH_LONG).show();
			port = 3141;
		}
		
		sm = (SensorManager) getSystemService(Context.SENSOR_SERVICE);
		vibrator = (Vibrator) getSystemService(Context.VIBRATOR_SERVICE);
		if (Build.VERSION.SDK_INT >= 26) {
			try {
				Class<?> veClass = Class.forName("android.os.VibrationEffect");
				vibEffectCreateOneShot = veClass.getMethod("createOneShot", long.class, int.class);
				vibVibrateEffect = Vibrator.class.getMethod("vibrate", veClass);
			} catch (Exception e) {
				Log.w(TAG, "VibrationEffect API unavailable, falling back to basic vibrate", e);
			}
		}
		WindowManager winMgr = (WindowManager) getSystemService(Context.WINDOW_SERVICE);
		if (winMgr != null) display = winMgr.getDefaultDisplay();
		
		// Acquire wifi and multicast locks
		WifiManager wm = (WifiManager) getSystemService(Context.WIFI_SERVICE);
		WifiInfo wifiInfo = wm.getConnectionInfo();
		if(wifiInfo != null) wifiAddr = Buttons.intToInetAddress(wifiInfo.getIpAddress());
		wifiLock = wm.createWifiLock(
				Build.VERSION.SDK_INT >= 29
						? WifiManager.WIFI_MODE_FULL_LOW_LATENCY
						: (Build.VERSION.SDK_INT >= Build.VERSION_CODES.HONEYCOMB_MR1
								? WifiManager.WIFI_MODE_FULL_HIGH_PERF
								: WifiManager.WIFI_MODE_FULL),
				TAG);
		multicastLock = wm.createMulticastLock(TAG);
		locksLocked = false;
			
		// Start mDNS broadcaster
		String deviceName = prefs.getString("devicename", Build.MODEL);
		// In case field is set but blank
		if(deviceName.equals("")) deviceName = Build.MODEL;
		
		if(!prefs.getBoolean("preferinsecureconnection", false))
			deviceName = "secure:" + deviceName;
		mdns = new MDNSBroadcaster(wifiAddr,
				deviceName.substring(0, Math.min(deviceName.length(), 40)),
				port);
		mdns.start();
	}
	
	/**
	 * Call this method when the user has chosen a mode to use. The mode that
	 * then should be displayed will then be returned; most of the time the
	 * mode the user chose will be returned, but in some cases the service
	 * will override the user's choice (for example if a session is running
	 * already).
	 * @param spec
	 * @return
	 */
	public synchronized ModeSpec onModeChosen(ModeSpec spec) {
		boolean closed = true;
		if(connection != null) closed &= connection.attemptClose();
		if(secureConnection != null) closed &= secureConnection.attemptClose();
		if(closed) { // Closed idle connection successfully
			this.spec = createNewConnection(spec);
			return spec;
		} else {
			// Same mode (e.g. Racing -> Fighting -> Xbox -> PS5): hot-swap layout instantly, zero reconnect!
			if (this.spec != null && spec != null && this.spec.getMode() == spec.getMode()) {
				this.spec.setLayout(spec.getLayout());
				this.screenData = spec.getLayout();
				if (activeConnectionInfo != null) {
					activeConnectionInfo.spec = this.spec;
					activeConnectionInfo.notifyInputChanged();
				}
				return this.spec;
			}
			// Different mode (e.g. Joystick <-> Mouse <-> Trackpad <-> Slideshow):
			// force-close active socket and restart cleanly so PC reconnects with the new <MODE>!
			if (connection != null) connection.forceClose();
			if (secureConnection != null) secureConnection.forceClose();
			connection = null;
			secureConnection = null;
			try { Thread.sleep(150); } catch (InterruptedException ignored) { }
			this.spec = createNewConnection(spec);
			return spec;
		}
	}
	
	@SuppressLint("NewApi")
	private synchronized ModeSpec createNewConnection(ModeSpec newSpec) {
		if(!locksLocked) {
			wifiLock.acquire();
			multicastLock.acquire();
			locksLocked = true;
		}
		
		// Load basic preferences (MINIMAL)
		int interval = 10;
		boolean landscape = false;
		try {
			interval = Integer.valueOf(prefs.getString("updateinterval", "10")); // Using string as for some reason Android won't
			landscape = prefs.getBoolean("orientation", false);
			hapticUpshiftPct = Math.max(0, Math.min(100, prefs.getInt("haptic_upshift_pct", 82)));
			hapticCurbPct = Math.max(0, Math.min(100, prefs.getInt("haptic_curb_pct", 51)));
			hapticOfftrackPct = Math.max(0, Math.min(100, prefs.getInt("haptic_offtrack_pct", 73)));
		} catch (ClassCastException e) {
			Log.e(TAG, "ERROR: Invalid preference", e);
			Toast.makeText(this, "Incorrect preferences set, please check", Toast.LENGTH_LONG).show();
		} catch (NumberFormatException e) {
			Log.e(TAG, "ERROR: Invalid preference", e);
			Toast.makeText(this, "Incorrect preferences set, please check", Toast.LENGTH_LONG).show();
		}
		
		newSpec.setLandscape(landscape && !newSpec.getLayout().isActivityHorizontal());
		
		final boolean needsAccel = true;
		final boolean isPointerMode = newSpec.getLayout().getExtraDetail() == Layout.EXTRA_MOUSE_ABSOLUTE || newSpec.getMode() == ModeSpec.LAYOUTS_SLIDE;
		final boolean needsGyro = isPointerMode;
		pointerRayAvailable = false;
        // Gyro steering removed (accelerometer tilt is drift-free); orientation/gyro only used for laser & pointing mouse.
		
		final int sensorDelay = interval <= 15 ? SensorManager.SENSOR_DELAY_FASTEST : SensorManager.SENSOR_DELAY_GAME;
		
		if(needsAccel) {
			Sensor downwardsDirection = null;
			if(Build.VERSION.SDK_INT >= Build.VERSION_CODES.GINGERBREAD)
				downwardsDirection = sm.getDefaultSensor(Sensor.TYPE_GRAVITY);
			if(downwardsDirection == null) // Use accel
				downwardsDirection = sm.getDefaultSensor(Sensor.TYPE_ACCELEROMETER);
			
			if(downwardsDirection != null)
				sm.registerListener(sensorEvents, downwardsDirection, sensorDelay);
			else
				Toast.makeText(this, "Accelerometer not found on this device", Toast.LENGTH_SHORT).show();
		}
        if(isPointerMode) {
        	Sensor rotVec = null;
        	if (Build.VERSION.SDK_INT >= 18) {
        		rotVec = sm.getDefaultSensor(Sensor.TYPE_GAME_ROTATION_VECTOR);
        	}
        	if (rotVec == null && Build.VERSION.SDK_INT >= 9) {
        		rotVec = sm.getDefaultSensor(Sensor.TYPE_ROTATION_VECTOR);
        	}
        	if (rotVec != null) {
        		sm.registerListener(sensorEvents, rotVec, sensorDelay);
        	}
        }
        if(needsGyro) {
        	Sensor gyro = sm.getDefaultSensor(Sensor.TYPE_GYROSCOPE);
        	if(gyro != null)
				sm.registerListener(sensorEvents, gyro, sensorDelay);
        	else
				Toast.makeText(this, "Gyroscope not found on this device", Toast.LENGTH_SHORT).show();
        }
		
		ConnectionInfo connectionInfo = new ConnectionInfo();
		connectionInfo.callbacks = this;
		connectionInfo.port = port;
		connectionInfo.securePort = port + 1; // For the time being using p+1, until I can figure out how to
											  // receive mDNS properties using the C mDNS library in the PC app
		connectionInfo.spec = newSpec;
		connectionInfo.interval = (float)interval / 1000f;
		connectionInfo.reverseX = prefs.getBoolean("reverse-x", false);
		connectionInfo.reverseY = prefs.getBoolean("reverse-y", false);
		connectionInfo.identity = pskAuthenticator;
		connectionInfo.onlyBindLocalInsecure = prefs.getBoolean("onlysecureconnection", false);
		activeConnectionInfo = connectionInfo;
		
		// Set up normal connection
		connection = new Connection();
		if(Build.VERSION.SDK_INT >= Build.VERSION_CODES.HONEYCOMB)
			connection.executeOnExecutor(AsyncTask.THREAD_POOL_EXECUTOR, connectionInfo);
		else
			connection.execute(connectionInfo);
		// Set up secure connection
		secureConnection = new SecureConnection();
		if(Build.VERSION.SDK_INT >= Build.VERSION_CODES.HONEYCOMB)
			secureConnection.executeOnExecutor(AsyncTask.THREAD_POOL_EXECUTOR, connectionInfo);
		else
			secureConnection.execute(connectionInfo);
		
		
		Log.i(TAG, "Starting new connection");
		
		return newSpec;
	}

	@Override
	public synchronized void onConnectionFinished() {
		Log.i(TAG, "Connection finishing");
		// Kill off any remaining threads and release old resources FIRST
		// so a restarted connection keeps its fresh locks and sensor listeners.
		if(connection != null) connection.forceClose();
		if(secureConnection != null) secureConnection.forceClose();
		connection = null; secureConnection = null;
		if (vibrator != null) vibrator.cancel();
		sm.unregisterListener(sensorEvents);
		if(locksLocked) {
			try { wifiLock.release(); } catch (Exception ignored) { }
			try { multicastLock.release(); } catch (Exception ignored) { }
			locksLocked = false;
		}
		if(app.isServiceRequired()) {
			// Launch again with old spec
			Log.i(TAG, "Still required, launching new connection");
			createNewConnection(spec);
		} else {
			Log.i(TAG, "Not required, stopping service");
			this.stopSelf();
		}
	}
	
	public synchronized void disconnectAndStop() {
		if (connection != null) { connection.forceClose(); connection = null; }
		if (secureConnection != null) { secureConnection.forceClose(); secureConnection = null; }
		activeConnectionInfo = null;
		if (locksLocked) {
			try { wifiLock.release(); } catch (Exception ignored) { }
			try { multicastLock.release(); } catch (Exception ignored) { }
			locksLocked = false;
		}
		stopSelf();
	}

	@Override
	public void onDestroy() {
		super.onDestroy();
		app.setServiceRequired(false);
		if(connection != null) connection.forceClose();
		if(secureConnection != null) secureConnection.forceClose();
		if (vibrator != null) vibrator.cancel();
		mdns.stopRunning();
		Log.i(TAG, "Service stopped");
	}
	
	@Override
	public IBinder onBind(Intent arg0) {
		return binder;
	}
	
    public class LocalBinder extends Binder {
        BGService getService() {
            return BGService.this;
        }
    }
    private final IBinder binder = new LocalBinder();
    
    long gyroIntegrationTime;
    boolean gyroAvailable = false;
    
    private SensorEventListener sensorEvents = new SensorEventListener() {
		@Override
		public void onAccuracyChanged(Sensor sensor, int accuracy) {
		}

		@Override
		public void onSensorChanged(SensorEvent event) {
			switch(event.sensor.getType()) {
						case Sensor.TYPE_ACCELEROMETER:
			case Sensor.TYPE_GRAVITY: {
				int rot = (display != null) ? display.getRotation() : Surface.ROTATION_0;
				float ex = event.values[0];
				float ey = event.values[1];
				float ez = event.values[2];
				if (rot == Surface.ROTATION_90) {
					// Landscape (earpiece left): side-to-side steering wheel tilt is raw Y -> ax
					accelerometer.set(ey, -ex, ez);
				} else if (rot == Surface.ROTATION_270) {
					// Reverse landscape (earpiece right)
					accelerometer.set(-ey, ex, ez);
				} else if (rot == Surface.ROTATION_180) {
					accelerometer.set(-ex, -ey, ez);
				} else if (spec.isLandscape()) {
					accelerometer.set(ey, -ex, ez);
				} else {
					accelerometer.set(ex, ey, ez);
				}
				accelerometer.minusLocal(calibration.x, calibration.y, 0);
				break;
			}
			case Sensor.TYPE_GYROSCOPE:
				gyroAvailable = true;
								int grot = (display != null) ? display.getRotation() : Surface.ROTATION_0;
				if (grot == Surface.ROTATION_90) {
					rotationalVelocity.set(event.values[1], -event.values[0], event.values[2]);
				} else if (grot == Surface.ROTATION_270) {
					rotationalVelocity.set(-event.values[1], event.values[0], event.values[2]);
				} else if (grot == Surface.ROTATION_180) {
					rotationalVelocity.set(-event.values[0], -event.values[1], event.values[2]);
				} else if (spec.isLandscape()) {
					rotationalVelocity.set(event.values[1], -event.values[0], event.values[2]);
				} else {
					rotationalVelocity.set(event.values);
				}
				long nowNs = System.nanoTime();
				float timeDiff = (float)(nowNs - gyroIntegrationTime) / 1000f / 1000f / 1000f;
				if(gyroIntegrationTime != 0 && timeDiff > 0f && timeDiff < 0.25f) {
					// TODO: Use trapezium rule?
					Vec3 rotationDelta = rotationalVelocity.mul(timeDiff);
					rotation.addLocal(rotationDelta);
					
					/*
					 * The dot product here selects the components of the rotations which
					 * are important for rotating about the world z-axis (not the phone's one)
					 */
					Vec3 gravityUnit = accelerometer.getUnitVector();
					float normalisedRotation = rotationalVelocity.dot(gravityUnit);
					worldRotation += normalisedRotation * timeDiff;
				}
				
				gyroIntegrationTime = nowNs;
				break;
			case Sensor.TYPE_GAME_ROTATION_VECTOR:
			case Sensor.TYPE_ROTATION_VECTOR:
				try {
					SensorManager.getRotationMatrixFromVector(rotMat, event.values);
					// Phone's top center edge (+Y axis, out the mic jack/earpiece) in world space
					pointerRay[0] = rotMat[1];
					pointerRay[1] = rotMat[4];
					pointerRay[2] = rotMat[7];
					pointerRayAvailable = true;
				} catch (Throwable ignored) { }
				break;
			}
		}
    };

	@Override
	public Vec3 getAccelerometerValues() {
		return accelerometer;
	}

	@Override
	public Vec3 getGyroscopeValues() {
		return gyroAvailable ? rotation : null;
	}

	@Override
	public float getWorldRotation() {
		return worldRotation;
	}

	@Override
	public boolean hasPointerRay() {
		return pointerRayAvailable;
	}

	@Override
	public float[] getPointerRay() {
		return pointerRay;
	}
    
    public void broadcastState() {
    	Intent intent = new Intent(INTENT_STATUSUPDATE);
    	intent.setPackage(getPackageName());
    	intent.putExtra(INTENT_EXTRA_STATE, state);
    	intent.putExtra(INTENT_EXTRA_IP, connectedPc);
    	sendBroadcast(intent);
    }
    
    /**
     * Sends out a broadcast intent with information about whether DroidPad is connected.
     * @param state
     * @param connectedPc
     */
    @Override
    public void broadcastState(int state, String connectedPc) {
    	this.state = state;
    	this.connectedPc = connectedPc;
    	broadcastState();
    }

	@Override
	public void broadcastAlert(int type) {
		Intent intent = new Intent(INTENT_ALERT);
		intent.setPackage(getPackageName());
		intent.putExtra(INTENT_EXTRA_ALERT_TYPE, type);
		sendBroadcast(intent);
	}
    
    public int getState() {
    	return state;
    }

    public String getConnectedPc() {
    	return connectedPc;
    }
    
        public void calibrate() {
    	if(accelerometer != null) {
    		calibration = new Calibration(accelerometer.x, accelerometer.y);
    	}
    	rotation.set(0, 0, 0);
    	worldRotation = 0f;
    }

    public static final class TelemetryState {
    	public volatile int speed;
    	public volatile int gear;
    	public volatile int rpmPct;
    	public volatile int ersPct;
    	public volatile int ersMode;
    	public volatile int flags;
    	public volatile int rpmBits;
    	public volatile int suggestedGear;
    	public volatile long lastUpdateMs;
    	public volatile android.view.View view;
    }

    public static final TelemetryState TELEMETRY = new TelemetryState();
    private boolean lastUpshiftFlag = false;
    private long lastShiftVibMs = 0;
    private long lastCurbVibMs = 0;
    private volatile int hapticUpshiftPct = 82;
    private volatile int hapticCurbPct = 51;
    private volatile int hapticOfftrackPct = 73;

    @Override
    public void onHapticConfig(int upshiftPct, int curbPct, int offtrackPct) {
    	hapticUpshiftPct = Math.max(0, Math.min(100, upshiftPct));
    	hapticCurbPct = Math.max(0, Math.min(100, curbPct));
    	hapticOfftrackPct = Math.max(0, Math.min(100, offtrackPct));
    }

    @Override
    public void onVersionWarning(int severity, String message) {
    	Intent intent = new Intent(INTENT_ALERT);
    	intent.putExtra(INTENT_EXTRA_ALERT_TYPE, ConnectionCallbacks.ALERT_VERSION_WARN);
    	intent.putExtra("severity", severity);
    	intent.putExtra("message", message != null ? message : "");
    	sendBroadcast(intent);
    }

    @Override
    public void onLayoutSyncFile(String relPath, byte[] data) {
    	if (relPath == null || data == null || data.length == 0) return;
    	String norm = relPath.replace('\\', '/');
    	while (norm.startsWith("/")) norm = norm.substring(1);
    	if (norm.length() == 0 || norm.contains("..")) return;
    	String low = norm.toLowerCase();
    	if (!low.endsWith(".json") && !low.endsWith(".xml")) return;
    	try {
    		java.io.File base = getExternalFilesDir("Custom layouts");
    		if (base == null) base = uk.digitalsquid.droidpad.layout.Scanner.getInternalLayoutDir(this);
    		java.io.File out = new java.io.File(base, norm);
    		java.io.File parent = out.getParentFile();
    		if (parent != null && !parent.exists()) parent.mkdirs();
    		if (out.exists() && out.length() == data.length) {
    			// Quick byte check to avoid pointless flash writes if already identical
    			java.io.FileInputStream fis = new java.io.FileInputStream(out);
    			byte[] existing = new byte[data.length];
    			int read = 0;
    			while (read < data.length) {
    				int r = fis.read(existing, read, data.length - read);
    				if (r < 0) break;
    				read += r;
    			}
    			fis.close();
    			if (read == data.length && java.util.Arrays.equals(existing, data)) return;
    		}
    		java.io.FileOutputStream fos = new java.io.FileOutputStream(out);
    		fos.write(data);
    		fos.flush();
    		fos.close();
    		app.rescanFiles();
    	} catch (Exception e) {
    		Log.w(TAG, "Failed saving synced layout " + norm, e);
    	}
    }

    private void pulseHaptic(long durationMs, int amplitude) {
    	if (vibrator == null || amplitude < 8) return;
    	try {
    		if (vibEffectCreateOneShot != null && vibVibrateEffect != null) {
    			Object effect = vibEffectCreateOneShot.invoke(null, durationMs, Math.min(255, amplitude));
    			vibVibrateEffect.invoke(vibrator, effect);
    		} else {
    			vibrator.vibrate(durationMs);
    		}
    	} catch (Exception e) {
    		try { vibrator.vibrate(durationMs); } catch (Exception ignored) { }
    	}
    }

    @Override
	public void onTelemetry(int speed, int gear, int rpmPct, int ersPct, int ersMode, int flags, int rpmBits, int suggestedGear) {
		long now = System.currentTimeMillis();
		TELEMETRY.speed = speed;
		TELEMETRY.gear = gear;
		TELEMETRY.rpmPct = rpmPct;
		TELEMETRY.ersPct = ersPct;
		TELEMETRY.ersMode = ersMode;
		TELEMETRY.flags = flags;
		TELEMETRY.rpmBits = rpmBits;
		TELEMETRY.suggestedGear = suggestedGear;
		TELEMETRY.lastUpdateMs = now;

		android.view.View v = TELEMETRY.view;
		if (v != null) {
			v.postInvalidate();
		}

		// Targeted F1 25 telemetry haptics (bit 0x80 = hapticsEnabled sent from PC)
		if ((flags & 0x80) != 0) {
			boolean upshift = (flags & 0x08) != 0;
			boolean onCurb = (flags & 0x10) != 0;
			boolean offTrack = (flags & 0x20) != 0;
			int uAmp = Math.round(hapticUpshiftPct * 2.55f);
			int cAmp = Math.round(hapticCurbPct * 2.55f);
			int oAmp = Math.round(hapticOfftrackPct * 2.55f);
			if (upshift && !lastUpshiftFlag && (now - lastShiftVibMs >= 220)) {
				lastShiftVibMs = now;
				if (uAmp >= 8) pulseHaptic(22L, uAmp);
			} else if (offTrack && (now - lastCurbVibMs >= 110)) {
				lastCurbVibMs = now;
				if (oAmp >= 8) pulseHaptic(65L, oAmp);
			} else if (onCurb && (now - lastCurbVibMs >= 90)) {
				lastCurbVibMs = now;
				if (cAmp >= 8) pulseHaptic(45L, cAmp);
			}
			lastUpshiftFlag = upshift;
		} else {
			lastUpshiftFlag = false;
		}
	}

    @Override
	public void onRumble(int largeMotor, int smallMotor) {
		if (vibrator == null) return;
		int large = Math.max(0, Math.min(255, largeMotor));
		int small = Math.max(0, Math.min(255, smallMotor));
		int amp = Math.min(255, Math.max(large, (int)(small * 0.8f)));
		if (amp < 8) {
			vibrator.cancel();
			lastRumbleMs = 0;
			return;
		}
		long now = System.currentTimeMillis();
		if (now - lastRumbleMs < 25) return;
		lastRumbleMs = now;
		pulseHaptic(80L, amp);
	}

	@Override
	public Layout getScreenData() {
		return screenData;
	}

	public void setScreenData(Layout screenData) {
		this.screenData = screenData;
	}

	/**
	 * Wakes the active connection thread so touch/button changes are sent immediately.
	 */
	public void notifyInputChanged() {
		ConnectionInfo info = activeConnectionInfo;
		if (info != null) {
			info.notifyInputChanged();
		}
	}
	
	// TLS authenticator
	private TlsPSKIdentity pskAuthenticator =  new TlsPSKIdentity() {
		@Override
		public void skipIdentityHint() {
			Log.e(TAG, "skipIdentityHint called!!!11!!");
		}
		
		private UUID computerId;
		
		private DevicePair credentials;
		
		private void retrieveCredentials() {
			if(credentials != null) return;
			Pairing pairing = app.getPairingEngine();
			credentials = pairing.findDevicePair(computerId);
		}
		
		@Override
		public void notifyIdentityHint(byte[] psk_identity_hint) {
			String uuid = new String(psk_identity_hint);
			Log.v(TAG, "Identity received: " + uuid);
			try {
				computerId = UUID.fromString(uuid);
			} catch(NullPointerException e) {
				Log.e(TAG, "No PSK identity given?!?");
			} catch(IllegalArgumentException e) {
				Log.w(TAG, "Incorrectly formatted UUID");
			}
		}
		
		@Override
		public byte[] getPSKIdentity() {
			retrieveCredentials();
			if(credentials == null) return "NOCREDS".getBytes();
			Log.v(TAG, "Sending identity: " + credentials.getDeviceId().toString());
			return credentials.getDeviceId().toString().getBytes();
		}
		
		@Override
		public byte[] getPSK() {
			retrieveCredentials();
			Log.v(TAG, "Sending PSK");
			if(credentials == null) return new byte[] {};
			return credentials.getPsk();
		}
	};
}
