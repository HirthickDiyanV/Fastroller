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

import java.io.BufferedOutputStream;
import java.io.Closeable;
import java.io.DataOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.DataInputStream;
import java.net.DatagramPacket;
import java.net.DatagramSocket;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.ServerSocket;
import java.net.Socket;
import java.net.SocketAddress;
import java.net.SocketException;
import java.nio.ByteBuffer;

import uk.digitalsquid.droidpad.Connection.Progress;
import uk.digitalsquid.droidpad.buttons.AnalogueData;
import uk.digitalsquid.droidpad.buttons.Button;
import uk.digitalsquid.droidpad.buttons.Item;
import uk.digitalsquid.droidpad.buttons.Slider;
import uk.digitalsquid.droidpad.serialise.BinarySerialiser;
import uk.digitalsquid.droidpad.serialise.ClassicSerialiser;
import android.os.AsyncTask;
import android.os.Process;
import android.util.Log;

public class Connection extends AsyncTask<ConnectionInfo, Progress, Void> implements LogTag {
	
	public static final int STATE_CONNECTED = 1;
	public static final int STATE_WAITING = 2;
	public static final int STATE_CONNECTION_LOST = 3;
	
	public static final class Progress {
		public int status;
		public String connectedPc;
		
		public Progress(int status, String connectedPc) {
			this.status = status;
			this.connectedPc = connectedPc;
		}
	}
	
	private App app;
	
	private ConnectionInfo info;
	private boolean idling = true;
	private final Object acceptLock = new Object();
	private volatile Socket pendingSocket = null;
	private volatile boolean stopAccepting = false;
	private Thread acceptorThread = null;
	private volatile Socket activeSocket = null;
	private volatile ServerSocket activeServerSocket = null;
	private volatile DatagramSocket activeUdpSocket = null;
	
	private final byte[] cmdTmp = new byte[12];
	
	@Override
	protected void onPreExecute() {
		super.onPreExecute();
		
	}

	@Override
	protected Void doInBackground(ConnectionInfo... infos) {
		info = infos[0];
		Log.i(TAG, "Normal connection being created on " + info.port);
		ServerSocket serverSocket = createServerSocket(info.port, info.onlyBindLocalInsecure);
		if(serverSocket == null) return null;
		activeServerSocket = serverSocket;
		Log.i(TAG, "Created ServerSocket");
		
		app = (App) info.callbacks.getApplication();
		
		startAcceptor(serverSocket);
		try {
			while(!isCancelled() && isRequired() && acceptSession(serverSocket));
		} finally {
			stopAcceptor(serverSocket);
		}
		
		Log.i(TAG, "Connection thread ending");
		
		return null;
	}
	
	private void startAcceptor(final ServerSocket serverSocket) {
		stopAccepting = false;
		Thread t = new Thread(new Runnable() {
			@Override
			public void run() {
				while (!stopAccepting && !isCancelled() && isRequired()) {
					Socket incoming;
					try {
						incoming = serverSocket.accept();
					} catch (IOException e) {
						continue;
					}
					Socket oldPending = null;
					Socket oldActive = null;
					DatagramSocket oldUdp = null;
					synchronized (acceptLock) {
						if (stopAccepting || isCancelled() || !isRequired()) {
							oldPending = incoming;
						} else {
							oldPending = pendingSocket;
							pendingSocket = incoming;
							if (!idling && activeSocket != null) {
								// Preempt stale half-open USB/Wi-Fi socket immediately on reconnect
								oldActive = activeSocket;
								activeSocket = null;
								oldUdp = activeUdpSocket;
								activeUdpSocket = null;
							}
							acceptLock.notifyAll();
						}
					}
					if (oldPending != null) {
						try { oldPending.close(); } catch (IOException ignored) { }
					}
					if (oldUdp != null) {
						try { oldUdp.close(); } catch (Exception ignored) { }
					}
					if (oldActive != null) {
						Log.i(TAG, "Preempted previous session for incoming connection");
						try { oldActive.close(); } catch (IOException ignored) { }
					}
				}
			}
		}, "FastrollerAcceptor");
		t.setDaemon(true);
		acceptorThread = t;
		t.start();
	}
	
	private void stopAcceptor(ServerSocket serverSocket) {
		stopAccepting = true;
		Socket leftover;
		synchronized (acceptLock) {
			leftover = pendingSocket;
			pendingSocket = null;
			acceptLock.notifyAll();
		}
		if (leftover != null) {
			try { leftover.close(); } catch (IOException ignored) { }
		}
		try {
			if (serverSocket != null) serverSocket.close();
		} catch (IOException ignored) { }
		Thread t = acceptorThread;
		acceptorThread = null;
		if (t != null && t != Thread.currentThread()) {
			try { t.join(250); } catch (InterruptedException ignored) { }
		}
	}
	
	private ServerSocket createServerSocket(int port, boolean onlyLocal) {
		ServerSocket ss = null;
		while(!isCancelled()) {
			try {
				if(onlyLocal) {
					Log.i(TAG, "Insecure connection only being created on local addresses");
					ss = new ServerSocket(port, 50, InetAddress.getByName("localhost"));
				} else 
					ss = new ServerSocket(port);
				ss.setSoTimeout(1000);
				return ss;
			} catch (IOException e) {
				Log.e(TAG, "Failed to create server socket", e);
				safeSleep(500);
			}
		}
		return null;
	}
	
	/**
	 * This is the main execution loop; it accepts a connection then uses it until
	 * disconnection
	 * @param serverSocket
	 * @return <code>false</code> if the thread should end now, <code>true</code>
	 * if another session should be accepted.
	 */
	@SuppressWarnings("resource")
	private boolean acceptSession(ServerSocket serverSocket) {
		Socket socket = acceptConnection(serverSocket);
		if(socket == null) return true;
		Log.i(TAG, "Socket connection created");
		
		try {
			socket.setTcpNoDelay(true);
			socket.setKeepAlive(true);
			socket.setTrafficClass(0x10); // IPTOS_LOWDELAY
		} catch (SocketException e) {
			Log.w(TAG, "Failed to set socket options", e);
		}
		try {
			Process.setThreadPriority(Process.THREAD_PRIORITY_URGENT_DISPLAY);
		} catch (Throwable ignored) { }
		
		BufferedOutputStream bufferedOutput = null;
		DataOutputStream dataOutput = null;
		InputStream rawInput = null;
		DataInputStream dataInput = null;
		try {
			bufferedOutput = new BufferedOutputStream(socket.getOutputStream());
			dataOutput = new DataOutputStream(bufferedOutput);
			rawInput = socket.getInputStream();
			dataInput = new DataInputStream(rawInput);
		} catch (IOException e) {
			Log.e(TAG, "Failed to initialise IO streams", e);
			releaseActiveState(socket, null);
			closeConnections(socket, dataInput, rawInput, dataOutput, bufferedOutput);
			return true; // true means we want another connection
		}
		
		if(isCancelled()) {
			releaseActiveState(socket, null);
			closeConnections(socket, dataInput, rawInput, dataOutput, bufferedOutput);
			return false;
		}
		
		// Accumulate counts
		int numRawDevs = 1;
		int numAxes = 0;
		int numButtons = 0;
        boolean formula = false;
        final boolean speaker = info.spec.getMode()==uk.digitalsquid.droidpad.buttons.ModeSpec.LAYOUTS_SPEAKER;
        final boolean keyboard = info.spec.getMode()==uk.digitalsquid.droidpad.buttons.ModeSpec.LAYOUTS_KEYBOARD;
        for(Item item : info.spec.getLayout()) {
            if (item instanceof uk.digitalsquid.droidpad.buttons.HudWidget &&
                    ((uk.digitalsquid.droidpad.buttons.HudWidget)item).isFormula()) formula = true;
			if(item instanceof Slider) {
				Slider s = (Slider)item;
				switch(s.type) {
				case X:
				case Y:
					numAxes += 1; break;
				case Both:
					numAxes += 2; break;
				}
			} else if(item instanceof Button)
				numButtons++;
		}
		
		try {
			boolean wantsDs4 = false;
			if (info.spec.getMode() == uk.digitalsquid.droidpad.buttons.ModeSpec.LAYOUTS_JS && info.spec.getLayout() != null) {
				String title = info.spec.getLayout().getTitle();
				if (title != null && (title.startsWith("PS5") || title.startsWith("PS4") || title.contains("DualSense") || title.contains("DualShock"))) {
					wantsDs4 = true;
				}
				if (!wantsDs4) {
					for (uk.digitalsquid.droidpad.buttons.Item it : info.spec.getLayout()) {
						if (it instanceof uk.digitalsquid.droidpad.buttons.TouchPanel) {
							wantsDs4 = true;
							break;
						}
					}
				}
			}
			String appVer = AppUpdater.getCurrentVersionName(app);
			if (appVer == null || appVer.length() == 0) appVer = "0.0.0";
			String wifiIpTag = "";
			try {
				android.net.wifi.WifiManager wm = (android.net.wifi.WifiManager) app.getSystemService(android.content.Context.WIFI_SERVICE);
				if (wm != null && wm.getConnectionInfo() != null) {
					int ipInt = wm.getConnectionInfo().getIpAddress();
					if (ipInt != 0) {
						String ipStr = String.format("%d.%d.%d.%d",
								(ipInt & 0xff), (ipInt >> 8 & 0xff), (ipInt >> 16 & 0xff), (ipInt >> 24 & 0xff));
						if (!"0.0.0.0".equals(ipStr) && !"127.0.0.1".equals(ipStr)) {
							wifiIpTag = "<IP=" + ipStr + ">";
						}
					}
				}
			} catch (Throwable ignored) { }
			bufferedOutput.write(
					String.format("<MODE>%s</MODE><MODESPEC>%d,%d,%d</MODESPEC>%s<APPVER=%s><PROTO=1><WARN><SYNC>%s%s%s\n",
					info.spec.getModeString(), numRawDevs, numAxes, numButtons, speaker?"<PCM1>":keyboard?"<KEYS1>":"<SUPPORTSBINARY><UDP>", appVer, formula ? "<F1HUD>" : "", wifiIpTag, wantsDs4 ? "<DS4>" : "").getBytes());
			bufferedOutput.flush();
		} catch (IOException e) {
			Log.e(TAG, "Error sending info to computer", e);
			releaseActiveState(socket, null);
			closeConnections(socket, dataInput, rawInput, dataOutput, bufferedOutput);
			return true; // true means we want another connection
		}
		
		if(isCancelled()) {
			releaseActiveState(socket, null);
			closeConnections(socket, dataInput, rawInput, dataOutput, bufferedOutput);
			return false;
		}
		
		publishProgress(new Progress(STATE_CONNECTED, socket.getInetAddress().getHostAddress()));
		
		if (speaker) {
            try {
                socket.setSoTimeout(3000);
                PcSpeaker.play(dataInput);
            } catch (IOException | RuntimeException ignored) {
            } finally {
                releaseActiveState(socket,null);
                closeConnections(socket,dataInput,rawInput,dataOutput,bufferedOutput);
            }
            return !isCancelled();
        }
        if (keyboard) {
            uk.digitalsquid.droidpad.buttons.ModeSpec spec=info.spec;
            uk.digitalsquid.droidpad.buttons.ModeSpec.KeyboardPeer peer=
                new uk.digitalsquid.droidpad.buttons.ModeSpec.KeyboardPeer(socket.getInetAddress().getHostAddress());
            try {
                socket.setSoTimeout(3000);
                // A response to every frame also bounds the lifetime of a lost connection.
                while (!isCancelled()) {
                    String message=spec.keyboard==peer ?
                        peer.messages.poll(250,java.util.concurrent.TimeUnit.MILLISECONDS) : null;
                    byte[] bytes=message==null ? new byte[0] : message.getBytes("UTF-8");
                    dataOutput.writeShort(bytes.length);
                    dataOutput.write(bytes);
                    dataOutput.flush();
                    int reply=dataInput.readUnsignedByte();
                    if(reply!=0x70 && reply!=0x71) break;
                    peer.enabled=reply==0x71;
                    if(!peer.enabled)peer.messages.clear();
                    spec.keyboard=peer;
                }
            } catch(IOException ignored) {
            } catch(InterruptedException interrupted) {
                Thread.currentThread().interrupt();
            } finally {
                peer.enabled=false;
                if(spec.keyboard==peer)spec.keyboard=null;
                peer.messages.clear();
                releaseActiveState(socket,null);
                closeConnections(socket,dataInput,rawInput,dataOutput,bufferedOutput);
            }
            return !isCancelled();
        }

        // Begin looping
		boolean sendBinary = false;
		boolean wantUdp = false;
		DatagramSocket udpSocket = null;
		SocketAddress udpTarget = null;
		DatagramPacket udpSendPkt = null;
		DatagramPacket udpRecvPkt = null;
		int udpSeq = 1;
		final AnalogueData analogue = new AnalogueData(null, null, 0f, info.reverseX, info.reverseY);
		final long intervalNs = Math.max(1000000L, (long)(info.interval * 1000000000L));
		// Allow immediate button/touch events to fire down to 1 ms (1000 Hz burst ceiling)
		final long minIntervalNs = Math.min(intervalNs, 1000000L);
		long nextSendNs = System.nanoTime();
		while(!isCancelled()) {
			analogue.update(
					info.callbacks.getAccelerometerValues(),
					info.callbacks.getGyroscopeValues(),
					info.callbacks.getWorldRotation(),
					info.reverseX, info.reverseY);
			if (info.callbacks.hasPointerRay()) {
				float[] r = info.callbacks.getPointerRay();
				analogue.setRay(true, r[0], r[1], r[2]);
			} else {
				analogue.setRay(false, 0f, 0f, 0f);
			}
			try {
				final long sendStartNs = System.nanoTime();
				// Check for PC UDP hello ("HI") once if UDP mode requested (opens NAT/firewall pinhole)
				if (wantUdp && udpSocket != null && udpTarget == null) {
					try {
						udpSocket.receive(udpRecvPkt);
						if (udpRecvPkt.getLength() >= 2) {
							udpTarget = udpRecvPkt.getSocketAddress();
							byte[] okBytes = new byte[] { 'O', 'K' };
							udpSocket.send(new DatagramPacket(okBytes, 2, udpTarget));
							Log.i(TAG, "UDP stream active -> " + udpTarget);
						}
					} catch (IOException ignored) { }
				}
				uk.digitalsquid.droidpad.buttons.Layout screenData = info.callbacks.getScreenData();
				if(sendBinary) {
					if (wantUdp && udpSocket != null && udpTarget != null) {
						ByteBuffer buf = BinarySerialiser.encodePacket(analogue, screenData, udpSeq++);
						if (udpSeq == 0) udpSeq = 1;
						udpSendPkt.setData(buf.array(), 0, buf.position());
						udpSendPkt.setSocketAddress(udpTarget);
						udpSocket.send(udpSendPkt);
					} else {
						BinarySerialiser.writeBinary(dataOutput, analogue, screenData);
					}
				} else {
					bufferedOutput.write(ClassicSerialiser.formatLine(analogue, screenData).getBytes());
					bufferedOutput.flush();
				}
				
				// Reset button press overrides
				if(screenData != null) screenData.resetOverrides();
				
				while (rawInput.available() > 0) {
					int b = rawInput.read();
					if (b < 0) break;
					if (b == 'D') {
						byte[] sig = new byte[3];
						dataInput.readFully(sig);
						if (sig[0] == 'C' && sig[1] == 'M' && sig[2] == 'D') {
							int cmd = dataInput.readInt();
							if (cmd == 1) {
								info.callbacks.onRumble(0, 0);
								publishProgress(new Progress(STATE_WAITING, ""));
								closeConnections(socket, dataInput, rawInput, dataOutput, bufferedOutput);
								return false;
							} else if (cmd == 2) {
								int large = dataInput.readUnsignedByte();
								int small = dataInput.readUnsignedByte();
								info.callbacks.onRumble(large, small);
							} else if (cmd == 3) {
								int speed = dataInput.readUnsignedShort();
								int gear = dataInput.readByte();
								int rpmPct = dataInput.readUnsignedByte();
								int ersPct = dataInput.readUnsignedByte();
								int ersMode = dataInput.readUnsignedByte();
								int flags = dataInput.readUnsignedByte();
								int rpmBits = dataInput.readUnsignedShort();
								int suggestedGear = dataInput.readByte();
								info.callbacks.onTelemetry(speed, gear, rpmPct, ersPct, ersMode, flags, rpmBits, suggestedGear);
							} else if (cmd == 4) {
								int upshiftPct = dataInput.readUnsignedByte();
								int curbPct = dataInput.readUnsignedByte();
								int offtrackPct = dataInput.readUnsignedByte();
								info.callbacks.onHapticConfig(upshiftPct, curbPct, offtrackPct);
							} else if (cmd == 5) {
								int severity = dataInput.readUnsignedByte();
								int msgLen = dataInput.readUnsignedShort();
								String msg = "";
								if (msgLen > 0 && msgLen <= 512) {
									byte[] msgBuf = new byte[msgLen];
									dataInput.readFully(msgBuf);
									msg = new String(msgBuf, "UTF-8");
								} else if (msgLen > 512) {
									dataInput.skipBytes(msgLen);
								}
								info.callbacks.onVersionWarning(severity, msg);
							} else if (cmd == 7) {
                                byte[] dash = new byte[dataInput.readUnsignedShort()];
                                dataInput.readFully(dash);
                                uk.digitalsquid.droidpad.buttons.Formula.receive(new String(dash,"UTF-8"));
                            } else if (cmd == 6) {
								int pathLen = dataInput.readUnsignedShort();
								int dataLen = dataInput.readInt();
								if (pathLen > 0 && pathLen <= 256 && dataLen > 0 && dataLen <= 262144) {
									byte[] pBuf = new byte[pathLen];
									dataInput.readFully(pBuf);
									byte[] dBuf = new byte[dataLen];
									dataInput.readFully(dBuf);
									String relPath = new String(pBuf, "UTF-8");
									info.callbacks.onLayoutSyncFile(relPath, dBuf);
								} else {
									if (pathLen > 0) dataInput.skipBytes(pathLen);
									if (dataLen > 0 && dataLen <= 4 * 1024 * 1024) dataInput.skipBytes(dataLen);
								}
							}
						}
					} else if (b == '<') {
						StringBuilder sb = new StringBuilder();
						sb.append('<');
						int ch;
						while ((ch = rawInput.read()) >= 0 && ch != '\n' && sb.length() < 32) {
							sb.append((char) ch);
						}
						String st = sb.toString();
						if (st.startsWith("<HANDOFF>")) {
							Log.i(TAG, "Received <HANDOFF> from PC — keeping listener alive");
							info.callbacks.onRumble(0, 0);
							if (udpSocket != null) {
								try { udpSocket.close(); } catch (Exception ignored) { }
							}
							boolean hasNext = releaseActiveState(socket, udpSocket);
							if (!hasNext) {
								publishProgress(new Progress(STATE_WAITING, ""));
							}
							closeConnections(socket, dataInput, rawInput, dataOutput, bufferedOutput);
							return true;
						} else if (st.startsWith("<STOP>")) {
							info.callbacks.onRumble(0, 0);
							publishProgress(new Progress(STATE_WAITING, ""));
							releaseActiveState(socket, udpSocket);
							closeConnections(socket, dataInput, rawInput, dataOutput, bufferedOutput);
							return false;
						} else if (st.startsWith("<BINARY>")) {
							sendBinary = true;
							if (st.contains("<UDP>") && udpSocket == null) {
								try {
									udpSocket = new DatagramSocket(null);
									udpSocket.setReuseAddress(true);
									udpSocket.bind(new InetSocketAddress(info.port));
									udpSocket.setTrafficClass(0x10);
									udpSocket.setSoTimeout(1);
									activeUdpSocket = udpSocket;
									udpSendPkt = new DatagramPacket(new byte[52 + 16 * 16], 0);
									udpRecvPkt = new DatagramPacket(new byte[16], 16);
									wantUdp = true;
									Log.i(TAG, "UDP socket bound on port " + info.port + ", waiting for PC hello");
								} catch (IOException ue) {
									Log.w(TAG, "UDP bind failed, staying on TCP", ue);
									if (udpSocket != null) {
										udpSocket.close();
										udpSocket = null;
									}
									activeUdpSocket = null;
								}
							}
						}
					}
				}
				
				nextSendNs += intervalNs;
				final long earliestNs = sendStartNs + minIntervalNs;
				if(nextSendNs < earliestNs) nextSendNs = earliestNs;
				if(info.waitForNextSend(nextSendNs, earliestNs)) {
					nextSendNs = System.nanoTime();
				}
				
			} catch (IOException e) {
				Log.w(TAG, "Lost connection with computer", e);
				if (udpSocket != null) {
					try { udpSocket.close(); } catch (Exception ignored) { }
				}
				boolean preempted = releaseActiveState(socket, udpSocket);
				closeConnections(socket, dataInput, rawInput, dataOutput, bufferedOutput);
				if (!preempted) {
					publishProgress(new Progress(STATE_CONNECTION_LOST, ""));
				}
				return true; // true means we want another connection
			}
		}
		// If we get to here, user must have cancelled the loop
		try {
			if(sendBinary) {
				BinarySerialiser.writeStopCommand(dataOutput);
			} else {
				bufferedOutput.write(ClassicSerialiser.writeStopCommand().getBytes());
				bufferedOutput.flush();
			}
			publishProgress(new Progress(STATE_WAITING, ""));
		} catch(IOException e) {
			Log.w(TAG, "Failed to send stop message to server", e);
		}
		if (udpSocket != null) {
			try { udpSocket.close(); } catch (Exception ignored) { }
		}
		releaseActiveState(socket, udpSocket);
		closeConnections(socket, dataInput, rawInput, dataOutput, bufferedOutput);
		
		return false;
	}
	
	private boolean releaseActiveState(Socket socket, DatagramSocket udpSocket) {
		synchronized (acceptLock) {
			if (udpSocket != null && activeUdpSocket == udpSocket) {
				activeUdpSocket = null;
			}
			if (activeSocket == socket) {
				activeSocket = null;
			}
			idling = true;
			return pendingSocket != null;
		}
	}
	
	private Socket acceptConnection(ServerSocket serverSocket) {
		while (!isCancelled() && isRequired()) {
			synchronized (acceptLock) {
				if (pendingSocket != null) {
					Socket s = pendingSocket;
					pendingSocket = null;
					activeSocket = s;
					idling = false;
					return s;
				}
				try {
					acceptLock.wait(500);
				} catch (InterruptedException ignored) { }
			}
		}
		return null;
	}
	
	private void safeSleep(long time) {
		try {
			Thread.sleep(time);
		} catch (InterruptedException e) { }
	}
	
	private void closeConnections(Socket socket, Closeable... closeables) {
		closeConnections(closeables);
		try {
			socket.close();
		} catch (IOException e) {
			Log.w(TAG, "Failed to close socket", e);
		}
	}
	
	private void closeConnections(Closeable... closeables) {
		for(Closeable c : closeables) {
			try {
				if(c != null) c.close();
			} catch (IOException e) {
				Log.w(TAG, "Failed to close closeable", e);
			}
		}
	}
	
	@Override
	protected void onProgressUpdate(Progress... values) {
		super.onProgressUpdate(values);
		for(Progress p : values) {
			info.callbacks.broadcastState(p.status, p.connectedPc);
		}
	}

	@Override
	protected void onPostExecute(Void result) {
		super.onPostExecute(result);
		Log.d(TAG, "Loop finished successfully");
		info.callbacks.onConnectionFinished();
	}
	
	@Override
	protected void onCancelled() {
		super.onCancelled();
		Log.d(TAG, "Loop finished after being cancelled");
	}
	
	/**
	 * Closes the current connection if the thread is idling.
	 * @return <code>true</code> if the attempt succeeded, <code>false</code> otherwise.
	 */
	public boolean attemptClose() {
		if(idling) {
			this.cancel(true);
		}
		return idling;
	}

	/**
	 * Immediately closes the active client socket and stops this listener so a new mode
	 * (e.g. Joystick -> Mouse -> Slideshow) can bind and reconnect immediately.
	 */
	public void forceClose() {
		stopAccepting = true;
		this.cancel(true);
		Socket leftover;
		Socket s;
		DatagramSocket us;
		synchronized (acceptLock) {
			leftover = pendingSocket;
			pendingSocket = null;
			s = activeSocket;
			activeSocket = null;
			us = activeUdpSocket;
			activeUdpSocket = null;
			acceptLock.notifyAll();
		}
		if (leftover != null) {
			try { leftover.close(); } catch (IOException ignored) { }
		}
		if (us != null) {
			try { us.close(); } catch (Exception ignored) { }
		}
		if (s != null) {
			try { s.close(); } catch (IOException ignored) { }
		}
		try {
			ServerSocket ss = activeServerSocket;
			if (ss != null) ss.close();
		} catch (IOException ignored) { }
	}
	
	/**
	 * Returns <code>true</code> if the service is required by the UI
	 */
	protected boolean isRequired() {
		if(app != null) return app.isServiceRequired();
		return true;
	}
}
