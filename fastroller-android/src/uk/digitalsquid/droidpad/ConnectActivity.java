/*  This file is part of Fastroller.
 *
 *  Fastroller is free software: you can redistribute it and/or modify
 *  it under the terms of the GNU General Public License as published by
 *  the Free Software Foundation, either version 3 of the License, or
 *  (at your option) any later version.
 */

package uk.digitalsquid.droidpad;

import java.net.Inet4Address;
import java.net.InetAddress;
import java.net.NetworkInterface;
import java.util.Enumeration;

import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.Context;
import android.content.Intent;
import android.graphics.Typeface;
import android.net.wifi.WifiInfo;
import android.net.wifi.WifiManager;
import android.os.Build;
import android.os.Bundle;
import android.provider.Settings;
import android.text.ClipboardManager;
import android.util.Log;
import android.util.TypedValue;
import android.view.View;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import android.widget.Toast;

/**
 * Dedicated Android Connection tab: live Wi-Fi IP, Wi-Fi pairing guide,
 * USB Debugging setup guide, and direct shortcut to Developer Options.
 */
@SuppressWarnings("deprecation")
public class ConnectActivity extends Activity {

	private static final String TAG = "FastrollerConnect";
	private boolean isLight = false;
	private TextView lblIp;
	private TextView lblIpHint;
	private String currentIp = "";
	PcPowerControls powerControls;

	@Override
	protected void onCreate(Bundle savedInstanceState) {
		isLight = AppTheme.isWhite(this);
		if (Build.VERSION.SDK_INT >= 11) {
			setTheme(isLight ? android.R.style.Theme_Holo_Light : android.R.style.Theme_Holo);
		}
		super.onCreate(savedInstanceState);

		float d = getResources().getDisplayMetrics().density;
		int pad = Math.round(14 * d);
		int gap = Math.round(12 * d);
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

		// Card 1: Phone Wi-Fi IP
		LinearLayout ipCard = makeCard(cardBg, pad, gap);
		LinearLayout heading = new LinearLayout(this);
		heading.setGravity(android.view.Gravity.CENTER_VERTICAL);
		heading.addView(makeTitle("Phone network address", fg), new LinearLayout.LayoutParams(0,-2,1));
		powerControls = new PcPowerControls(this);
		int iconSize=Math.round(48*d);
		heading.addView(powerControls.powerIcon(android.graphics.Color.WHITE),iconSize,iconSize);
		ipCard.addView(heading);

		lblIp = new TextView(this);
		lblIp.setTextColor(fg);
		lblIp.setTextSize(TypedValue.COMPLEX_UNIT_SP, 24);
		lblIp.setTypeface(Typeface.MONOSPACE, Typeface.BOLD);
		lblIp.setPadding(0, Math.round(6 * d), 0, Math.round(2 * d));
		ipCard.addView(lblIp);

		lblIpHint = new TextView(this);
		lblIpHint.setTextColor(muted);
		lblIpHint.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12);
		lblIpHint.setPadding(0, 0, 0, Math.round(10 * d));
		ipCard.addView(lblIpHint);

		LinearLayout ipBtns = new LinearLayout(this);
		ipBtns.setOrientation(LinearLayout.HORIZONTAL);
		Button btnCopy = new Button(this);
		btnCopy.setText("Copy IP");
		btnCopy.setBackgroundColor(accent);
		btnCopy.setTextColor(onAccent);
		btnCopy.setTypeface(null, Typeface.BOLD);
		btnCopy.setOnClickListener(new View.OnClickListener() {
			@Override
			public void onClick(View v) {
				if (currentIp.length() == 0) {
					Toast.makeText(ConnectActivity.this, "Connect to Wi-Fi first", Toast.LENGTH_SHORT).show();
					return;
				}
				try {
					ClipboardManager cm = (ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE);
					if (cm != null) cm.setText(currentIp);
					Toast.makeText(ConnectActivity.this, "Copied " + currentIp, Toast.LENGTH_SHORT).show();
				} catch (Throwable ignored) { }
			}
		});
		LinearLayout.LayoutParams lp1 = new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f);
		lp1.rightMargin = Math.round(8 * d);
		ipBtns.addView(btnCopy, lp1);

		Button btnRefresh = new Button(this);
		btnRefresh.setText("Refresh");
		btnRefresh.setTypeface(null, Typeface.BOLD);
		btnRefresh.setOnClickListener(new View.OnClickListener() {
			@Override
			public void onClick(View v) {
				refreshIp();
			}
		});
		ipBtns.addView(btnRefresh, new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f));
		ipCard.addView(ipBtns);
		root.addView(ipCard);



		// Card 2: USB Debugging (Lowest Latency)
		LinearLayout usbCard = makeCard(cardBg, pad, gap);
		usbCard.addView(makeTitle("USB Connection (Lowest Lag)", fg));
		usbCard.addView(makeBody(
				"1. Open Settings -> About Phone and tap Build Number (or OS Version on Xiaomi/HyperOS) 7 times to unlock Developer Options.\n"
				+ "2. Tap Open Developer Options below and enable USB Debugging.\n"
				+ "3. Plug your phone into the PC via a USB data cable and tap Allow on the USB debugging prompt.\n"
				+ "4. Open any layout in the Joystick tab, then select USB (ADB) and click Connect on Fastroller PC.",
				muted, d));

		Button btnDev = new Button(this);
		btnDev.setText("Open Developer Options");
		btnDev.setBackgroundColor(accent);
		btnDev.setTextColor(onAccent);
		btnDev.setTypeface(null, Typeface.BOLD);
		btnDev.setOnClickListener(new View.OnClickListener() {
			@Override
			public void onClick(View v) {
				openDevSettings();
			}
		});
		LinearLayout.LayoutParams devLp = new LinearLayout.LayoutParams(
				LinearLayout.LayoutParams.FILL_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT);
		devLp.topMargin = Math.round(10 * d);
		usbCard.addView(btnDev, devLp);
		root.addView(usbCard);

		// Card 3: Wi-Fi Setup Guide
		LinearLayout wifiCard = makeCard(cardBg, pad, 0);
		wifiCard.addView(makeTitle("Wi-Fi Connection Guide", fg));
		wifiCard.addView(makeBody(
				"1. Connect both your phone and PC to the same Wi-Fi network (turn off Mobile Data, VPNs, and guest/AP isolation).\n"
				+ "2. Open Fastroller PC -> Connection tab.\n"
				+ "3. Easiest: scan the Same Wi-Fi QR code with your phone camera.\n"
				+ "   Or choose Wi-Fi IP on PC and type the IP shown above (port 3141).\n"
				+ "4. Open a layout in Joystick / Mouse / Slide and click Connect on PC.\n\n"
				+ "Tip: If you start on USB and unplug the cable, Fastroller can automatically fall back to Wi-Fi!",
				muted, d));
		root.addView(wifiCard);

		setContentView(scroll);
		EdgeToEdgeHelper.apply(this, bg, isLight);
		refreshIp();
	}

	@Override
	protected void onResume() {
		super.onResume();
		refreshIp();
	}

	@Override protected void onDestroy(){ if (powerControls != null) powerControls.stop(); super.onDestroy(); }

	private void refreshIp() {
		String tether = tetherAddress();
        String ip = findLanIpv4();
		currentIp = ip;
		if (!tether.isEmpty()) {
            lblIp.setText(tether);
            lblIpHint.setText("USB tethering · port 3141. Choose USB tethering on Windows." + (ip.isEmpty()?"":"  Wi-Fi: "+ip));
        } else if (ip.length() > 0) {
			lblIp.setText(ip);
			lblIpHint.setText("Controller port: 3141 · Mic port: 3145 (same Wi-Fi required)");
		} else {
			lblIp.setText("Not on Wi-Fi");
			lblIpHint.setText("Join the same Wi-Fi or enable USB tethering in Android settings, then tap Refresh.");
		}
	}

	private String tetherAddress() {
        try {
            Enumeration<NetworkInterface> all=NetworkInterface.getNetworkInterfaces();
            while(all.hasMoreElements()){
                NetworkInterface iface=all.nextElement();
                if (!iface.getName().matches("(rndis|usb|ncm)[0-9]+")) continue;
                Enumeration<java.net.InetAddress> addresses=iface.getInetAddresses();
                while(addresses.hasMoreElements()){
                    java.net.InetAddress ip=addresses.nextElement();
                    if(ip instanceof java.net.Inet4Address && ip.isSiteLocalAddress())return ip.getHostAddress();
                }
            }
        } catch(Exception ignored) {}
        return "";
    }

    private String findLanIpv4() {
		try {
			WifiManager wm = (WifiManager) getApplicationContext().getSystemService(Context.WIFI_SERVICE);
			if (wm != null) {
				WifiInfo info = wm.getConnectionInfo();
				if (info != null) {
					int ipInt = info.getIpAddress();
					if (ipInt != 0) {
						return (ipInt & 0xFF) + "."
								+ ((ipInt >> 8) & 0xFF) + "."
								+ ((ipInt >> 16) & 0xFF) + "."
								+ ((ipInt >> 24) & 0xFF);
					}
				}
			}
		} catch (Throwable ignored) { }
		try {
			Enumeration<NetworkInterface> ifaces = NetworkInterface.getNetworkInterfaces();
			while (ifaces != null && ifaces.hasMoreElements()) {
				NetworkInterface nif = ifaces.nextElement();
				if (!nif.isUp() || nif.isLoopback()) continue;
				Enumeration<InetAddress> addrs = nif.getInetAddresses();
				while (addrs.hasMoreElements()) {
					InetAddress addr = addrs.nextElement();
					if (addr instanceof Inet4Address && !addr.isLoopbackAddress() && addr.isSiteLocalAddress()) {
						return addr.getHostAddress();
					}
				}
			}
		} catch (Throwable ignored) { }
		return "";
	}

	private void openDevSettings() {
		try {
			Intent i = new Intent(Settings.ACTION_APPLICATION_DEVELOPMENT_SETTINGS);
			startActivity(i);
			Toast.makeText(this, R.string.enableUsbDebugRequest, Toast.LENGTH_LONG).show();
		} catch (ActivityNotFoundException e) {
			Log.w(TAG, "Couldn't open dev settings", e);
			Toast.makeText(this, "Unlock Developer Options first (tap Build Number 7 times)", Toast.LENGTH_LONG).show();
		}
	}

	private LinearLayout makeCard(int bgColor, int pad, int bottomMargin) {
		LinearLayout card = new LinearLayout(this);
		card.setOrientation(LinearLayout.VERTICAL);
		card.setBackgroundColor(bgColor);
		card.setPadding(pad, pad, pad, pad);
		LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
				LinearLayout.LayoutParams.FILL_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT);
		lp.bottomMargin = bottomMargin;
		card.setLayoutParams(lp);
		return card;
	}

	private TextView makeTitle(String text, int color) {
		TextView tv = new TextView(this);
		tv.setText(text);
		tv.setTextColor(color);
		tv.setTextSize(TypedValue.COMPLEX_UNIT_SP, 16);
		tv.setTypeface(null, Typeface.BOLD);
		return tv;
	}

	private TextView makeBody(String text, int color, float d) {
		TextView tv = new TextView(this);
		tv.setText(text);
		tv.setTextColor(color);
		tv.setTextSize(TypedValue.COMPLEX_UNIT_SP, 13);
		tv.setLineSpacing(Math.round(3 * d), 1.0f);
		tv.setPadding(0, Math.round(6 * d), 0, 0);
		return tv;
	}
}
