/*  This file is part of DroidPad / Fastroller. */

package uk.digitalsquid.droidpad.buttons;

import java.io.DataOutputStream;
import java.io.IOException;
import java.io.Serializable;
import java.nio.ByteBuffer;

import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.Paint.Align;
import android.graphics.Paint.Style;
import android.graphics.PointF;
import android.graphics.RectF;

public abstract class Item implements Serializable {
	private static final long serialVersionUID = -2217591684825043179L;
	
	public static final int FLAG_BUTTON			= 0x1;
	public static final int FLAG_TOGGLE_BUTTON	= 0x2 | FLAG_BUTTON;
	public static final int FLAG_SLIDER			= 0x4;
	public static final int FLAG_TRACKPAD		= 0x8;
	public static final int FLAG_HAS_X_AXIS		= 0x10;
	public static final int FLAG_HAS_Y_AXIS		= 0x20;
	public static final int FLAG_IS_RESET		= 0x40;
	public static final int FLAG_IS_PEDAL		= 0x80;
	public static final int FLAG_TP_F2			= 0x100;
	
	protected static final int TEXT_SIZE = 14;
	
	// Fastroller monochrome Black / White theme (zero blue/cyan tint)
	public static boolean isWhiteTheme = false;
	protected static final Paint bp = new Paint();
	protected static final Paint pText = new Paint();
    protected static final Paint bpS = new Paint();
	protected static final Paint pTextS = new Paint();
    protected static final Paint pThinBorder = new Paint();
    protected static final Paint pGrayBG = new Paint();
    protected static final Paint pCardFill = new Paint();
    protected static final Paint pCyanGlow = new Paint();
    protected static final Paint pTealTrack = new Paint();
    
    private static final boolean ANTIALIAS = true;
	
    static {
		bp.setAntiAlias(ANTIALIAS);
        bp.setStrokeWidth(2.2f);
        bp.setStyle(Style.STROKE);
        
        pCardFill.setAntiAlias(ANTIALIAS);
        pCardFill.setStyle(Style.FILL);
        
        pText.setAntiAlias(ANTIALIAS);
        pText.setTextSize(TEXT_SIZE);
        pText.setTextAlign(Align.CENTER);
		
		bpS.setAntiAlias(ANTIALIAS);
        bpS.setStrokeWidth(2.5f);
        bpS.setStyle(Style.FILL_AND_STROKE);
        
        pTextS.setAntiAlias(ANTIALIAS);
        pTextS.setTextSize(TEXT_SIZE);
        pTextS.setTextAlign(Align.CENTER);
        
        pThinBorder.setAntiAlias(ANTIALIAS);
        pThinBorder.setTextAlign(Align.CENTER);
        pThinBorder.setStrokeWidth(2f);
        pThinBorder.setStyle(Style.STROKE);

        pGrayBG.setAntiAlias(ANTIALIAS);
        pGrayBG.setStyle(Style.FILL);
        pGrayBG.setStrokeWidth(2f);

        pCyanGlow.setAntiAlias(ANTIALIAS);
        pCyanGlow.setStyle(Style.FILL);

        pTealTrack.setAntiAlias(ANTIALIAS);
        pTealTrack.setStyle(Style.FILL);

        applyTheme(false);
    }

    public static void applyTheme(boolean white) {
        isWhiteTheme = white;
        if (white) {
            bp.setColor(0xFF1A1A1A);
            pCardFill.setColor(0xFFF2F2F2);
            pText.setColor(0xFF0A0A0A);
            bpS.setColor(0xFF000000);
            pTextS.setColor(0xFFFFFFFF);
            pThinBorder.setColor(0xFF000000);
            pGrayBG.setColor(0xFFDCDCDC);
            pCyanGlow.setColor(0xFF111111);
            pTealTrack.setColor(0xFFD4D4D4);
        } else {
            bp.setColor(0xFFFFFFFF);
            pCardFill.setColor(0xFF111111);
            pText.setColor(0xFFFFFFFF);
            bpS.setColor(0xFFFFFFFF);
            pTextS.setColor(0xFF000000);
            pThinBorder.setColor(0xFFFFFFFF);
            pGrayBG.setColor(0xFF262626);
            pCyanGlow.setColor(0xFFFFFFFF);
            pTealTrack.setColor(0xFF2A2A2A);
        }
    }
	
	public final Position pos;
	
	protected boolean selected = false;
	
	protected ButtonPresses callbacks;
	
	public Item(int x, int y, int sx, int sy) {
		pos = new GridPosition(x, y, sx < 1 ? 1 : sx, sy < 1 ? 1 : sy);
	}
	
	public Item(float x, float y, float sx, float sy, boolean free) {
		if(free)
			pos = new FreePosition(x, y, sx, sy);
		else
			pos = new GridPosition((int)x, (int)y, (int)sx < 1 ? 1 : (int)sx, (int)sy < 1 ? 1 : (int)sy);
	}
	
	public final void draw(Canvas c, ScreenInfo info) {
		RectF area = pos.computeArea(info);
		PointF centre = pos.computeCentre(info);
		drawInternal(c, area, centre, info.landscape);
		drawInArea(c, area, centre, info.landscape);
	}
	
	protected abstract void drawInArea(Canvas c, RectF area, PointF centre, boolean landscape);
	
	protected void drawInternal(Canvas c, RectF area, PointF centre, boolean landscape) {
		float radius = Math.min(18f, Math.min(area.width(), area.height()) * 0.25f);
		c.drawRoundRect(area, radius, radius, selected ? bpS : pCardFill);
		c.drawRoundRect(area, radius, radius, selected ? pThinBorder : bp);
	}
	
	public boolean isSelected() {
		return selected;
	}

	/**
	 * False for local-only display widgets (e.g. F1 25 telemetry HUD elements).
	 */
	public boolean isSendable() {
		return true;
	}

	/** Optional extra binary elements (e.g. TouchPanel 2nd finger for PS4/PS5 DS4 touchpad). */
	public int getExtraElementCount() {
		return 0;
	}

	public void writeExtraBinary(ByteBuffer buf) {
	}

	/** Optional raw multi-touch hook (used by TouchPanel for true 2-finger absolute tracking). */
	public boolean onMultiTouch(ScreenInfo info, android.view.MotionEvent ev, int skipIdx, float scale) {
		return false;
	}
	
	public abstract String getOutputString();
	
	public final void writeBinary(DataOutputStream os) throws IOException {
		os.writeInt(getFlags());
		os.writeInt(getData1());
		os.writeInt(getData2());
		os.writeInt(getData3());
	}

	public final void writeBinary(ByteBuffer buf) {
		buf.putInt(getFlags());
		buf.putInt(getData1());
		buf.putInt(getData2());
		buf.putInt(getData3());
	}
	
	abstract int getFlags();
	abstract int getData1();
	abstract int getData2();
	abstract int getData3();
	
	public boolean pointIsInArea(ScreenInfo info, float x2, float y2) {
		return pos.computeArea(info).contains(x2, y2);
	}
	
	public abstract void resetStickyLock();
	public abstract void finaliseState();
	public abstract void onMouseOn(ScreenInfo info, float x, float y);
	public abstract void onMouseOff();

	protected void setCallbacks(ButtonPresses callbacks) {
		this.callbacks = callbacks;
	}
	
	public static class ScreenInfo {
		public float width, height;
		public float gridWidth, gridHeight;
		public boolean landscape;
		
		public ScreenInfo() {
			width = 1000;
			height = 1000;
			gridWidth = 100;
			gridHeight = 100;
		}
		public ScreenInfo(float w, float h, float gw, float gh, boolean landscape) {
			width = w;
			height = h;
			gridWidth = gw;
			gridHeight = gh;
			this.landscape = landscape;
		}
		public void set(float w, float h, float gw, float gh, boolean landscape) {
			width = w;
			height = h;
			gridWidth = gw;
			gridHeight = gh;
			this.landscape = landscape;
		}
	}
	
	public static abstract class Position implements Serializable {
		private static final long serialVersionUID = -7465262293417889805L;
		private Position() { }
		public abstract RectF computeArea(ScreenInfo info);
		public abstract PointF computeCentre(ScreenInfo info);
	}
	
	public static class GridPosition extends Position {
		private static final long serialVersionUID = 9207230734790003508L;
		public static final int BUTTON_GAP = 6;
		public int x, y, sx, sy;
		
		public GridPosition(int x, int y, int sx, int sy) {
			this.x = x;
			this.y = y;
			this.sx = sx;
			this.sy = sy;
		}
		
		@Override
		public final RectF computeArea(ScreenInfo info) {
			return new RectF(
					x * info.gridWidth + BUTTON_GAP,
					y * info.gridHeight + BUTTON_GAP,
					(x + sx) * info.gridWidth - BUTTON_GAP,
					(y + sy) * info.gridHeight - BUTTON_GAP);
		}
		
		@Override
		public final PointF computeCentre(ScreenInfo info) {
			return new PointF(((float)x + (float)sx / 2) * info.gridWidth,
					((float)y + (float)sy / 2) * info.gridHeight);
		}
	}
	
	public static class FreePosition extends Position {
		private static final long serialVersionUID = -7306582893921329366L;
		public static final int BUTTON_GAP = 0;
		public float x, y, sx, sy;
		
		public FreePosition(float x, float y, float sx, float sy) {
			this.x = x;
			this.y = y;
			this.sx = sx;
			this.sy = sy;
		}
		
		@Override
		public final RectF computeArea(ScreenInfo info) {
			return new RectF(
					x * info.width + BUTTON_GAP,
					y * info.height + BUTTON_GAP,
					(x + sx) * info.width - BUTTON_GAP,
					(y + sy) * info.height - BUTTON_GAP);
		}
		
		@Override
		public final PointF computeCentre(ScreenInfo info) {
			return new PointF((x + sx / 2) * info.width,
					(y + sy / 2) * info.height);
		}
	}
}
