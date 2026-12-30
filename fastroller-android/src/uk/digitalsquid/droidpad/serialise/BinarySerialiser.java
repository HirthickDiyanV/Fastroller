package uk.digitalsquid.droidpad.serialise;

import java.io.DataOutputStream;
import java.io.IOException;
import java.nio.ByteBuffer;

import uk.digitalsquid.droidpad.LogTag;
import uk.digitalsquid.droidpad.buttons.AnalogueData;
import uk.digitalsquid.droidpad.buttons.Button;
import uk.digitalsquid.droidpad.buttons.Item;
import uk.digitalsquid.droidpad.buttons.Layout;

/**
 * Format of this binary structure is available in a separate file
 * attached to this source
 * @author william
 *
 */
public class BinarySerialiser implements LogTag {
	
	static final int HEADER_FLAG_HAS_ACCEL = 0x1;
	static final int HEADER_FLAG_HAS_GYRO = 0x2;
	static final int HEADER_FLAG_STOP = 0x4;
	
		static final int HEADER_SIZE = 52;
	static final int ITEM_SIZE = 16;

	static final byte[] HEADER_BYTES = "DPAD".getBytes();
	static final byte[] INFO_HEADER_BYTES = "DINF".getBytes();
	public static final byte[] CMD_HEADER_BYTES = "DCMD".getBytes();

	private static final ThreadLocal<ByteBuffer> PACKET_BUFFER = new ThreadLocal<ByteBuffer>() {
		@Override
		protected ByteBuffer initialValue() {
			return ByteBuffer.allocate(HEADER_SIZE + ITEM_SIZE * 16);
		}
	};

	private static ByteBuffer acquireBuffer(int requiredBytes) {
		ByteBuffer buf = PACKET_BUFFER.get();
		if (buf.capacity() < requiredBytes) {
			buf = ByteBuffer.allocate(requiredBytes);
			PACKET_BUFFER.set(buf);
		}
		buf.clear();
		return buf;
	}

	public static final void writeBinary(DataOutputStream out, AnalogueData analogue, Layout layout) throws IOException {
		final ByteBuffer buf = encodePacket(analogue, layout, 0);
		final int totalBytes = buf.position();
		out.write(buf.array(), 0, totalBytes);
		out.flush();
	}

	/**
	 * Encodes a binary DPAD packet into the ThreadLocal ByteBuffer (zero per-frame allocations).
	 * When seq != 0 (UDP mode), stores wrap-safe uint32 sequence number in reserved bytes 40..43.
	 */
	public static final ByteBuffer encodePacket(AnalogueData analogue, Layout layout, int seq) {
		int elems = 0;
		boolean hasVolUp = false;
		boolean hasVolDown = false;
		if (layout != null) {
			for (Item item : layout) {
				if (item.isSendable()) {
					elems++;
					elems += item.getExtraElementCount();
				}
			}
			hasVolUp = layout.hasVolumeUpButton();
			hasVolDown = layout.hasVolumeDownButton();
			if (hasVolUp) elems++;
			if (hasVolDown) elems++;
		}
		final int totalBytes = HEADER_SIZE + elems * ITEM_SIZE;
		final ByteBuffer buf = acquireBuffer(totalBytes);
		writeHeader(buf, analogue, elems, seq);
		if (layout != null) {
			for(Item item : layout) {
				if (item.isSendable()) {
					item.writeBinary(buf);
					item.writeExtraBinary(buf);
				}
			}
			if (hasVolUp) {
				buf.putInt(Item.FLAG_BUTTON);
				buf.putInt(layout.isVolUpPressed() ? 1 : 0);
				buf.putInt(Button.xboxTargetToCode(layout.getVolumeUpXbox()));
				buf.putInt(Button.xboxTargetToExtraData3(layout.getVolumeUpXbox()));
			}
			if (hasVolDown) {
				buf.putInt(Item.FLAG_BUTTON);
				buf.putInt(layout.isVolDownPressed() ? 1 : 0);
				buf.putInt(Button.xboxTargetToCode(layout.getVolumeDownXbox()));
				buf.putInt(Button.xboxTargetToExtraData3(layout.getVolumeDownXbox()));
			}
		}
		return buf;
	}
	
	private static final void writeHeader(ByteBuffer buf, AnalogueData analogue, int elems, int seq) {
		final int flags = (analogue.hasAccelerometer() ? HEADER_FLAG_HAS_ACCEL : 0) |
					(analogue.hasGyroscope() ? HEADER_FLAG_HAS_GYRO : 0);
		
		float accelX = analogue.hasAccelerometer() ? analogue.getAccelerometer().x : 0;
		float accelY = analogue.hasAccelerometer() ? analogue.getAccelerometer().y : 0;
		final float accelZ = analogue.hasAccelerometer() ? analogue.getAccelerometer().z : 0;
		if(analogue.isInvertX()) accelX = -accelX;
		if(analogue.isInvertY()) accelY = -accelY;
		final float gyroX = analogue.hasGyroscope() ? analogue.getGyroscope().x : 0;
		final float gyroY = analogue.hasGyroscope() ? analogue.getGyroscope().y : 0;
		final float gyroZ = analogue.hasGyroscope() ? analogue.getGyroscope().z : 0;
		final float gyroAcc = analogue.hasGyroscope() ? analogue.getWorldRotation() : 0;
		
		buf.put(HEADER_BYTES);
		buf.putInt(elems);
		buf.putInt(flags);
		buf.putFloat(accelX);
		buf.putFloat(accelY);
		buf.putFloat(accelZ);
		buf.putFloat(gyroX);
		buf.putFloat(gyroY);
		buf.putFloat(gyroZ);
		buf.putFloat(gyroAcc);
		if (seq != 0) {
			buf.putInt(seq);
		} else {
			buf.putFloat(0);
		}
		if (analogue.hasRay()) {
			buf.putShort(packUnit16(analogue.getRayX()));
			buf.putShort(packUnit16(analogue.getRayY()));
			buf.putShort(packUnit16(analogue.getRayZ()));
			buf.putShort((short) 0x5259); // "RY" magic marker
		} else {
			buf.putInt(0);
			buf.putInt(0);
		}
	}

	private static short packUnit16(float v) {
		if (v > 1f) v = 1f;
		else if (v < -1f) v = -1f;
		return (short) Math.round(v * 32767f);
	}
	
	/**
	 * Sends a stop command out in the binary format.
	 * @param out
	 * @throws IOException 
	 */
	public static final void writeStopCommand(DataOutputStream out) throws IOException {
		final int elems = 0;
		final int flags = HEADER_FLAG_STOP;
		
		final float accelX = 0;
		final float accelY = 0;
		final float accelZ = 0;
		final float gyroX = 0;
		final float gyroY = 0;
		final float gyroZ = 0;
		final float gyroZN = 0;
		final float reservedX = 0;
		final float reservedY = 0;
		final float reservedZ = 0;
		
		out.write(HEADER_BYTES);
		out.writeInt(elems);
		out.writeInt(flags);
		out.writeFloat(accelX);
		out.writeFloat(accelY);
		out.writeFloat(accelZ);
		out.writeFloat(gyroX);
		out.writeFloat(gyroY);
		out.writeFloat(gyroZ);
		out.writeFloat(gyroZN);
		out.writeFloat(reservedX);
		out.writeFloat(reservedY);
		out.writeFloat(reservedZ);
		out.flush();
	}
	
	public static final void writeConnectionInfo(DataOutputStream out, int mode, int rawDevs, int axes, int buttons) throws IOException {
		out.write(INFO_HEADER_BYTES);
		out.writeInt(mode);
		out.writeInt(rawDevs);
		out.writeInt(axes);
		out.writeInt(buttons);
		// 32 bytes reserved
		out.writeInt(0);
		out.writeInt(0);
		out.writeInt(0);
		out.writeInt(0);
		out.writeInt(0);
		out.writeInt(0);
		out.writeInt(0);
		out.writeInt(0);
		out.flush();
	}
}
