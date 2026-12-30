package uk.digitalsquid.droidpad.buttons;

import uk.digitalsquid.droidpad.Vec3;

public class AnalogueData {
	private Vec3 accelerometer;
	private Vec3 gyroscope;
	private float worldRotation;
	private boolean hasRay;
	private float rayX;
	private float rayY;
	private float rayZ;
	
	private boolean invertX;
	private boolean invertY;
	
	public AnalogueData(Vec3 accelerometer, Vec3 gyroscope, float worldRotation, boolean invX, boolean invY) {
		this.accelerometer = accelerometer;
		this.gyroscope = gyroscope;
		this.worldRotation = worldRotation;
		invertX = invX;
		invertY = invY;
	}

	/** Zero-allocation in-place update for the high-frequency send loop. */
	public void update(Vec3 accelerometer, Vec3 gyroscope, float worldRotation, boolean invX, boolean invY) {
		this.accelerometer = accelerometer;
		this.gyroscope = gyroscope;
		this.worldRotation = worldRotation;
		this.invertX = invX;
		this.invertY = invY;
	}

	public void setRay(boolean hasRay, float rx, float ry, float rz) {
		this.hasRay = hasRay;
		this.rayX = rx;
		this.rayY = ry;
		this.rayZ = rz;
	}

	public boolean hasRay() { return hasRay; }
	public float getRayX() { return rayX; }
	public float getRayY() { return rayY; }
	public float getRayZ() { return rayZ; }
	
	@Deprecated
	public AnalogueData(float[] accelerometer, float[] gyroscope, boolean invX, boolean invY) {
		this.accelerometer = new Vec3(accelerometer);
		this.gyroscope = new Vec3(gyroscope);
		this.worldRotation = gyroscope[3];
		invertX = invX;
		invertY = invY;
	}

	@Deprecated
	public float[] getAccelerometerOld() {
		return accelerometer.toFloats();
	}
	
	public Vec3 getAccelerometer() {
		return accelerometer;
	}

	@Deprecated
	public float[] getGyroscopeOld() {
		return gyroscope != null ? gyroscope.toFloats() : null;
	}
	
	public Vec3 getGyroscope() {
		return gyroscope;
	}
	
	public boolean hasAccelerometer() {
		return accelerometer != null;
	}
	public boolean hasGyroscope() {
		return gyroscope != null;
	}

	public boolean isInvertX() {
		return invertX;
	}

	public boolean isInvertY() {
		return invertY;
	}

	public float getWorldRotation() {
		return worldRotation;
	}
}
