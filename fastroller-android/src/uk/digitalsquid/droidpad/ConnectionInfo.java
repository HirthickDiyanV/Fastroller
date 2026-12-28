package uk.digitalsquid.droidpad;

import org.spongycastle.crypto.tls.TlsPSKIdentity;

import uk.digitalsquid.droidpad.buttons.ModeSpec;

public final class ConnectionInfo {
	public int port, securePort;
	/**
	 * The interval between sending updates IN SECONDS
	 */
	public float interval;
	public ConnectionCallbacks callbacks;
	public ModeSpec spec;
	public boolean reverseX, reverseY;
	
	public TlsPSKIdentity identity;
	
	/**
	 * If <code>true</code>, insecure connections should only be made locally (for USB).
	 */
	public boolean onlyBindLocalInsecure;

	/**
	 * Monitor notified when onscreen input changes so the send loop can wake immediately.
	 */
	public Object sendSignal = new Object();
	private boolean inputDirty = false;

	/**
	 * Marks onscreen input as changed and wakes any waiting send loop immediately.
	 */
	public void notifyInputChanged() {
		synchronized (sendSignal) {
			inputDirty = true;
			sendSignal.notifyAll();
		}
	}

	/**
	 * Waits until the next scheduled send tick, or wakes early when input changes
	 * (respecting a minimum cooldown interval so rapid touch moves do not flood TCP).
	 * Returns true if woken early by input.
	 */
	public boolean waitForNextSend(long nextSendNs, long earliestNs) {
		final long waitNs = nextSendNs - System.nanoTime();
		boolean wokenByInput = false;

		synchronized (sendSignal) {
			if (inputDirty) {
				inputDirty = false;
				wokenByInput = true;
			} else if (waitNs > 0) {
				try {
					sendSignal.wait(waitNs / 1000000L, (int)(waitNs % 1000000L));
				} catch (InterruptedException e) { }
				if (inputDirty) {
					inputDirty = false;
					wokenByInput = true;
				}
			}
		}

		if (wokenByInput) {
			final long remainNs = earliestNs - System.nanoTime();
			if (remainNs > 0) {
				try {
					Thread.sleep(remainNs / 1000000L, (int)(remainNs % 1000000L));
				} catch (InterruptedException e) { }
			}
		}
		return wokenByInput;
	}
}