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
import java.net.UnknownHostException;

import uk.digitalsquid.droidpad.buttons.Layout;
import uk.digitalsquid.droidpad.buttons.ModeSpec;
import android.annotation.SuppressLint;
import android.app.Activity;
import android.app.AlertDialog;
import android.app.AlertDialog.Builder;
import android.app.Dialog;
import android.content.BroadcastReceiver;
import android.content.ComponentName;
import android.content.Context;
import android.content.DialogInterface;
import android.content.Intent;
import android.content.IntentFilter;
import android.content.ServiceConnection;
import android.content.pm.ActivityInfo;
import android.net.wifi.WifiManager;
import android.net.wifi.WifiManager.WifiLock;
import android.os.Build;
import android.os.Bundle;
import android.os.IBinder;
import android.os.PowerManager;
import android.os.PowerManager.WakeLock;
import android.util.Log;
import android.view.KeyEvent;
import android.view.Menu;
import android.view.MenuInflater;
import android.view.MenuItem;
import android.view.View;
import android.view.View.OnClickListener;
import android.view.ViewConfiguration;
import android.view.animation.Animation;
import android.view.animation.AnimationUtils;
import android.widget.LinearLayout;
import android.widget.ProgressBar;
import android.widget.TextView;
import android.widget.Toast;

@SuppressLint("NewApi")
public class Buttons extends Activity implements LogTag, OnClickListener
{
	private BGService boundService = null;
	private Intent serviceIntent;
	WakeLock wakelock;
	
	App app;
	
	WifiManager wm;
	WifiLock wL;
	
	public static final String MODE_SPEC = "uk.digitalsquid.droidpad.Buttons.ModeSpec";
	public static final String EXTRA_TEST_MODE = "uk.digitalsquid.fastroller.TEST_MODE";
	private boolean isTestMode = false;
	
	LinearLayout connectionContainer;
	ProgressBar connectionStatusProgress;
	TextView connectionStatus, connectionIp;
	TextView micOverlayBtn;
	TextView linkBadge;
	
	Animation fadeIn, fadeOut;
	
	ButtonView bview;
	
	/**
	 * The mode, as specified by the user on the previous screen.
	 */
	ModeSpec mode;
	
    @Override
    public void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        app = (App) getApplication();
        applyImmersiveSticky();
        
        setContentView(R.layout.buttons);
        
        // Lock service
    	app.setServiceRequired(true);
        
        mode = (ModeSpec) getIntent().getSerializableExtra(MODE_SPEC);
        isTestMode = getIntent().getBooleanExtra(EXTRA_TEST_MODE, false);
        if (isTestMode) { Toast.makeText(this, "Live Test Mode - press Back to return to Editor", Toast.LENGTH_LONG).show(); }
        if(mode == null) {
        	Log.w(TAG, "Activity not started with mode specification");
        	finish();
        	return;
        }
        if(mode.getLayout().isActivityHorizontal())
        	setRequestedOrientation(ActivityInfo.SCREEN_ORIENTATION_LANDSCAPE);
        
        fadeIn = AnimationUtils.loadAnimation(this, R.anim.fadein);
        fadeOut = AnimationUtils.loadAnimation(this, R.anim.fadeout_delay);
        
        // Set up broadcast listening
        statusFilter = new IntentFilter();
        statusFilter.addAction(BGService.INTENT_STATUSUPDATE);
        statusFilter.addAction(BGService.INTENT_ALERT);
        
        bview = (ButtonView) findViewById(R.id.buttonView);
        
        connectionContainer = (LinearLayout) findViewById(R.id.connectionContainer);
        connectionStatus = (TextView) findViewById(R.id.connectionStatus);
        connectionIp = (TextView) findViewById(R.id.connectionIp);
        connectionStatusProgress = (ProgressBar) findViewById(R.id.connectionStatusProgress);
        
        connectionStatus.setText(R.string.connectWaiting);
        
        findViewById(R.id.softMenuButton).setOnClickListener(this);
        linkBadge = (TextView) findViewById(R.id.linkBadge);
        micOverlayBtn = (TextView) findViewById(R.id.micOverlayBtn);
        if (micOverlayBtn != null) {
            micOverlayBtn.setOnClickListener(this);
            micOverlayBtn.setOnLongClickListener(new View.OnLongClickListener() {
                @Override
                public boolean onLongClick(View v) {
                    MicStreamer mic = MicStreamer.get();
                    if (mic.isRunning()) {
                        mic.setMuted(!mic.isMuted());
                        updateMicOverlayBtn();
                        Toast.makeText(Buttons.this, mic.isMuted() ? "Mic muted" : "Mic live", Toast.LENGTH_SHORT).show();
                    }
                    return true;
                }
            });
            updateMicOverlayBtn();
        }
        if(Build.VERSION.SDK_INT > Build.VERSION_CODES.ICE_CREAM_SANDWICH)
	        if(ViewConfiguration.get(this).hasPermanentMenuKey())
	        	findViewById(R.id.softMenuButton).setVisibility(View.GONE);
        
        // Wifi management etc.
        wm = (WifiManager) getSystemService(Context.WIFI_SERVICE);
        wL = wm.createWifiLock(
        		Build.VERSION.SDK_INT >= Build.VERSION_CODES.HONEYCOMB_MR1
        				? WifiManager.WIFI_MODE_FULL_HIGH_PERF
        				: WifiManager.WIFI_MODE_FULL,
        		"DroidPad");
		wL.acquire();
		
        wifiFilter = new IntentFilter();
        wifiFilter.addAction(WifiManager.NETWORK_IDS_CHANGED_ACTION);
        wifiFilter.addAction(WifiManager.NETWORK_STATE_CHANGED_ACTION);
        wifiFilter.addAction(WifiManager.RSSI_CHANGED_ACTION);
        wifiFilter.addAction(WifiManager.SUPPLICANT_CONNECTION_CHANGE_ACTION);
        wifiFilter.addAction(WifiManager.SUPPLICANT_STATE_CHANGED_ACTION);
        wifiFilter.addAction(WifiManager.WIFI_STATE_CHANGED_ACTION);
        
        serviceIntent = new Intent(Buttons.this, BGService.class);
        wakelock = ((PowerManager) getSystemService(Context.POWER_SERVICE)).newWakeLock(PowerManager.SCREEN_DIM_WAKE_LOCK,TAG);
        
        // We will now start the service to get DroidPad running.
		Log.v(TAG, "Starting DroidPad service");
		startService(serviceIntent);
    }

    private ServiceConnection serviceConnection = new ServiceConnection() {
        public void onServiceConnected(ComponentName className, IBinder service) {
            boundService = ((BGService.LocalBinder)service).getService();
            // Suggest we use the current mode, and set the mode to what the
            // service wants us to use.
            ModeSpec newMode = boundService.onModeChosen(mode);
            if(newMode != mode)
            	Toast.makeText(getBaseContext(), "Session still running, resuming", Toast.LENGTH_LONG).show();
            mode = newMode;
	        bview.setModeSpec(Buttons.this, mode);
	        updateStatus(boundService.getState());
        }

        public void onServiceDisconnected(ComponentName className) {
            boundService = null;
        }
    };
    
	private IntentFilter statusFilter;
	private final BroadcastReceiver statusReceiver = new BroadcastReceiver() {
		@Override
		public void onReceive(Context context, Intent intent) {
			if(intent.getAction().equals(BGService.INTENT_STATUSUPDATE))
				updateStatus(intent.getIntExtra(BGService.INTENT_EXTRA_STATE, BGService.STATE_WAITING), intent.getStringExtra(BGService.INTENT_EXTRA_IP));
			else if(intent.getAction().equals(BGService.INTENT_ALERT)) {
				int type = intent.getIntExtra(BGService.INTENT_EXTRA_ALERT_TYPE, 0);
				if (type == ConnectionCallbacks.ALERT_VERSION_WARN) {
					showVersionWarning(
							intent.getIntExtra("severity", 0),
							intent.getStringExtra("message"));
				} else {
					showAlert(type);
				}
			}
		}
	};
	
	void updateStatus(int status) { updateStatus(status, null); }
	void updateStatus(int status, String peerIp) {
		if (linkBadge != null) {
			if (status == BGService.STATE_CONNECTED) {
				String ip = peerIp != null ? peerIp.trim().toLowerCase() : "";
				boolean isUsb = ip.equals("127.0.0.1") || ip.equals("::1") || ip.equals("::ffff:127.0.0.1") || ip.equals("0:0:0:0:0:0:0:1") || ip.equals("localhost");
				linkBadge.setText(isUsb ? "USB" : "WI-FI");
				linkBadge.setTextColor(isUsb ? 0xFF34D399 : 0xFF38BDF8);
				linkBadge.setBackgroundColor(isUsb ? 0xC0064E3B : 0xC00C4A6E);
				linkBadge.setVisibility(View.VISIBLE);
			} else {
				linkBadge.setVisibility(View.GONE);
			}
		}
		switch(status) {
		case BGService.STATE_WAITING:
			if(connectionContainer.getVisibility() != View.VISIBLE) { // Anim in
				connectionContainer.startAnimation(fadeIn);
			}
			connectionStatusProgress.setVisibility(View.VISIBLE);
			connectionContainer.setVisibility(View.VISIBLE);
			
			connectionStatus.setText(R.string.connectWaiting);
			break;
		case BGService.STATE_CONNECTION_LOST:
			if(connectionContainer.getVisibility() != View.VISIBLE) { // Anim in
				connectionContainer.startAnimation(fadeIn);
			}
			connectionStatusProgress.setVisibility(View.VISIBLE);
			connectionContainer.setVisibility(View.VISIBLE);
			
			connectionStatus.setText(R.string.connectFailed);
			break;
		case BGService.STATE_CONNECTED:
			connectionStatusProgress.setVisibility(View.GONE);
			connectionContainer.setVisibility(View.GONE); // But is being animated
			connectionContainer.startAnimation(fadeOut);
			
			connectionStatus.setText(R.string.connected);
			break;
		}
	}
	
	private String lastVersionWarnShown = "";
	private AlertDialog activeVersionDialog = null;

	private void showVersionWarning(int severity, String message) {
		if (isFinishing()) return;
		final String msg = (message != null && message.length() > 0)
				? message
				: "Fastroller PC and Phone versions do not match.";
		if (msg.equals(lastVersionWarnShown) && activeVersionDialog != null && activeVersionDialog.isShowing()) {
			return;
		}
		if (msg.equals(lastVersionWarnShown) && severity == 0) {
			return;
		}
		lastVersionWarnShown = msg;
		if (activeVersionDialog != null && activeVersionDialog.isShowing()) {
			try { activeVersionDialog.dismiss(); } catch (Exception ignored) { }
		}
		AlertDialog.Builder b = new Builder(this);
		b.setTitle(severity >= 1 ? "Incompatible Version" : "Version Mismatch");
		b.setMessage(msg);
		b.setPositiveButton("OK", new DialogInterface.OnClickListener() {
			@Override
			public void onClick(DialogInterface dialog, int which) {
				dialog.dismiss();
			}
		});
		if (msg.toLowerCase().contains("phone") || severity >= 1) {
			b.setNeutralButton("Check Updates", new DialogInterface.OnClickListener() {
				@Override
				public void onClick(DialogInterface dialog, int which) {
					dialog.dismiss();
					AppUpdater.check(Buttons.this, true);
				}
			});
		}
		activeVersionDialog = b.show();
	}

	static final int DIALOG_AUTH_FAILED = 1;
	
	void showAlert(int type) {
		switch(type) {
		case ConnectionCallbacks.ALERT_AUTH_FAILED:
			showDialog(DIALOG_AUTH_FAILED);
			break;
		}
	}
	
	@Override
	public Dialog onCreateDialog(int id, Bundle args) {
		super.onCreateDialog(id, args);
		AlertDialog.Builder builder = new Builder(this);
		switch(id) {
		case DIALOG_AUTH_FAILED:
			builder.setTitle(R.string.authfailedtitle);
			builder.setMessage(R.string.authfaileddescription);
			builder.setPositiveButton(android.R.string.ok, new DialogInterface.OnClickListener() {
				@Override
				public void onClick(DialogInterface dialog, int which) {
					dialog.dismiss();
				}
			});
			return builder.create();
		}
		return null;
	}
	
	private IntentFilter wifiFilter;
	private final BroadcastReceiver wifiReceiver = new BroadcastReceiver() {

		@Override
		public void onReceive(Context context, Intent intent) {
			connectionIp.setText(getWifiStateText());
		}
	};
	
	/**
	 * Returns the resource ID of the text to display as the wifi state.
	 * @return
	 */
    private String getWifiStateText() {
    	int stringId = -1;
        switch (wm.getWifiState())
        {
        case WifiManager.WIFI_STATE_UNKNOWN:
        case WifiManager.WIFI_STATE_DISABLED:
        	stringId = R.string.wifi_disabled;
        	break;
        case WifiManager.WIFI_STATE_DISABLING:
        	stringId = R.string.wifi_disabling;
        	break;
        case WifiManager.WIFI_STATE_ENABLED:
        	// Ask the supplicant how the connection is
	        switch (wm.getConnectionInfo().getSupplicantState())
	        {
	        case ASSOCIATED:
	        case ASSOCIATING:
	        case FOUR_WAY_HANDSHAKE:
	        case GROUP_HANDSHAKE:
	        	stringId = R.string.wifi_connecting;
	        	break;
	        case COMPLETED:
	            // All authentication completed. 
	            // Trying to associate with a BSS/SSID.
	        	int ip = wm.getConnectionInfo().getIpAddress();
	        	return getResources().getString(R.string.wifi_connectToPhone, intToInetAddress(ip).getHostAddress());
	        case DISCONNECTED:
	        case DORMANT:
	        case INACTIVE:
	        case INVALID:
	        case UNINITIALIZED:
	        	stringId = R.string.wifi_disconnected;
	        	break;
	        case SCANNING:
	        	stringId = R.string.wifi_scanning;
	        	break;
			default:
				break;
	        }
	        break;
        case WifiManager.WIFI_STATE_ENABLING:
        	stringId = R.string.wifi_enabling;
        	break;
        }
        // If got through, return string resource
        if(stringId == -1) return "";
        return getResources().getString(stringId);
    }

	public static final InetAddress intToInetAddress(int hostAddress) {
	    byte[] addressBytes = { (byte)(0xff & hostAddress),
	                            (byte)(0xff & (hostAddress >> 8)),
	                            (byte)(0xff & (hostAddress >> 16)),
	                            (byte)(0xff & (hostAddress >> 24)) };
	
	    try {
	       return InetAddress.getByAddress(addressBytes);
	    } catch(UnknownHostException e) {
	       return null;
	    }
	}

    /**
     * Binds to the DroidPad service, to communicate with it.
     */
    private void bind() {
        bindService(serviceIntent, serviceConnection,0);
    }
    private void unbind() {
    	if(boundService != null) {
    		unbindService(serviceConnection);
    	}
    }
    
    @Override
    public void onResume() {
    	super.onResume();
        applyImmersiveSticky();
        wakelock.acquire();
		registerReceiver(statusReceiver, statusFilter);
        registerReceiver(wifiReceiver, wifiFilter);
    	bind();
    	getWifiStateText();
    }
    
    @Override
    public void onWindowFocusChanged(boolean hasFocus) {
        super.onWindowFocusChanged(hasFocus);
        if (hasFocus) {
            applyImmersiveSticky();
        }
    }

    private void applyImmersiveSticky() {
        try {
            if (Build.VERSION.SDK_INT >= 19) {
                View decor = getWindow().getDecorView();
                // IMMERSIVE_STICKY | LAYOUT_STABLE | LAYOUT_HIDE_NAVIGATION | LAYOUT_FULLSCREEN | HIDE_NAVIGATION | FULLSCREEN
                int flags = 0x1000 | 0x0100 | 0x0200 | 0x0400 | 0x0002 | 0x0004;
                decor.setSystemUiVisibility(flags);
            } else {
                getWindow().setFlags(
                        android.view.WindowManager.LayoutParams.FLAG_FULLSCREEN,
                        android.view.WindowManager.LayoutParams.FLAG_FULLSCREEN);
            }
        } catch (Throwable ignored) { }
    }

    @Override
    public void onPause() {
        if (mode != null && mode.getLayout() != null) { mode.getLayout().setVolUpPressed(false); mode.getLayout().setVolDownPressed(false); }
    	super.onPause();
        wakelock.release();
		unregisterReceiver(wifiReceiver);
		unregisterReceiver(statusReceiver);
    	unbind();
    }
    
    @Override
    public boolean dispatchKeyEvent(KeyEvent event) {
        int keyCode = event.getKeyCode();
        Layout lay = (mode != null) ? mode.getLayout() : null;
        if (lay != null) {
            if (keyCode == KeyEvent.KEYCODE_VOLUME_UP && lay.hasVolumeUpButton()) {
                if (event.getAction() == KeyEvent.ACTION_DOWN) {
                    if (event.getRepeatCount() == 0) {
                        lay.setVolUpPressed(true);
                        notifyInputChanged();
                    }
                    return true;
                } else if (event.getAction() == KeyEvent.ACTION_UP) {
                    lay.setVolUpPressed(false);
                    notifyInputChanged();
                    return true;
                }
            } else if (keyCode == KeyEvent.KEYCODE_VOLUME_DOWN && lay.hasVolumeDownButton()) {
                if (event.getAction() == KeyEvent.ACTION_DOWN) {
                    if (event.getRepeatCount() == 0) {
                        lay.setVolDownPressed(true);
                        notifyInputChanged();
                    }
                    return true;
                } else if (event.getAction() == KeyEvent.ACTION_UP) {
                    lay.setVolDownPressed(false);
                    notifyInputChanged();
                    return true;
                }
            }
        }
        return super.dispatchKeyEvent(event);
    }

    @Override
    public void onDestroy() {
    	app.setServiceRequired(false);
		if (isFinishing()) {
			if (boundService != null) boundService.disconnectAndStop();
			try { stopService(serviceIntent); } catch (Exception ignored) { }
		}
    	Log.d(TAG, "Broadcasting that service can be shut down");
    	super.onDestroy();
    }
    
    /**
     * Sends the layout info to the service, if it is connected.
     * @param layout
     */
    public void sendEvent(Layout layout) {
    	if(boundService == null) return;
    	boundService.setScreenData(layout);
    }

    /**
     * Signals the service that onscreen input changed and should be transmitted immediately.
     */
    public void notifyInputChanged() {
    	if(boundService == null) return;
    	boundService.notifyInputChanged();
    }
    
    @Override
    public boolean onCreateOptionsMenu(Menu menu) {
    	super.onCreateOptionsMenu(menu);
    	MenuInflater inflater = getMenuInflater();
    	inflater.inflate(R.menu.buttons_menu, menu);
		return true;
    	
    }
    @Override
    public boolean onOptionsItemSelected(MenuItem item) {
    	super.onOptionsItemSelected(item);
    	if (!item.hasSubMenu()) {
    		switch (item.getItemId()) {
    		case R.id.calibrate:
    			if(boundService != null) {
    				boundService.calibrate();
    			}
    			break;
    		case R.id.stop:
    			stopService(serviceIntent);
    			finish();
    			break;
    		}
    	}
		return true;
    }

	private void updateMicOverlayBtn() {
		if (micOverlayBtn == null) return;
		MicStreamer mic = MicStreamer.get();
		if (!mic.isRunning()) {
			micOverlayBtn.setText("MIC OFF");
			micOverlayBtn.setTextColor(0xFFA1A1AA);
			micOverlayBtn.setBackgroundColor(0xB0202024);
		} else if (mic.isMuted()) {
			micOverlayBtn.setText("MIC MUTED");
			micOverlayBtn.setTextColor(0xFFFDE68A);
			micOverlayBtn.setBackgroundColor(0xC0451A03);
		} else {
			micOverlayBtn.setText("MIC ON");
			micOverlayBtn.setTextColor(0xFF34D399);
			micOverlayBtn.setBackgroundColor(0xC0064E3B);
		}
	}

	public void onRequestPermissionsResult(int requestCode, String[] permissions, int[] grantResults) {
		if (requestCode == MicStreamer.REQ_RECORD_AUDIO && grantResults != null && grantResults.length > 0
				&& grantResults[0] == android.content.pm.PackageManager.PERMISSION_GRANTED) {
			MicStreamer.get().start(this);
			updateMicOverlayBtn();
		}
	}

	@Override
	public void onClick(View v) {
		switch(v.getId()) {
		case R.id.softMenuButton:
			openOptionsMenu();
			break;
		case R.id.micOverlayBtn:
			MicStreamer mic = MicStreamer.get();
			if (mic.isRunning()) {
				mic.stop();
			} else if (!MicStreamer.hasPermission(this)) {
				MicStreamer.requestPermission(this);
				Toast.makeText(this, "Allow Microphone permission, then tap MIC again", Toast.LENGTH_SHORT).show();
			} else {
				mic.start(this);
			}
			updateMicOverlayBtn();
			break;
		}
	}
}
