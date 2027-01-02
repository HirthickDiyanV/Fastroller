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

package uk.digitalsquid.droidpad.layout;

import java.io.IOException;
import java.io.Reader;
import java.util.Locale;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import uk.digitalsquid.droidpad.LogTag;
import uk.digitalsquid.droidpad.buttons.Button;
import uk.digitalsquid.droidpad.buttons.HudWidget;
import uk.digitalsquid.droidpad.buttons.Item;
import uk.digitalsquid.droidpad.buttons.Layout;
import uk.digitalsquid.droidpad.buttons.ModeSpec;
import uk.digitalsquid.droidpad.buttons.Orientation;
import uk.digitalsquid.droidpad.buttons.Slider;
import uk.digitalsquid.droidpad.buttons.ToggleButton;
import uk.digitalsquid.droidpad.buttons.TouchPanel;

public class JsonDecoder implements LogTag {
	
	public static final ModeSpec decodeLayout(Reader reader) throws IOException {
		StringBuffer contents = new StringBuffer();
		char[] buf = new char[1024];
		int read = -1;
		while((read = reader.read(buf)) != -1) {
			contents.append(buf, 0, read);
		}
		try {
			return decodeLayout(contents.toString());
		} catch (JSONException e) {
			IOException e1 = new IOException("Failed to parse JSON string from reader");
			e1.initCause(e);
			throw e1;
		}
	}
	
	public static final ModeSpec decodeLayout(String input) throws JSONException {
		JSONObject root = new JSONObject(input);
		ModeSpec result = new ModeSpec();
		
				String modeStr = root.optString("mode");
		result.setMode(getModeId(modeStr));
		
		String title = root.optString("name", "Custom Layout");
		String description = root.optString("description", "A new custom layout");
		int gridX = root.optInt("gridX", 4);
		int gridY = root.optInt("gridY", 5);
		int editorWidth = root.optInt("width", 720);
		int editorHeight = root.optInt("height", 405);
		boolean horizontal = root.has("horizontal") ? root.optBoolean("horizontal", false) : (editorWidth > editorHeight);
		String steering = root.optString("steering", "accel");
		Layout layout = new Layout(title, description, gridX, gridY);
		layout.setActivityHorizontal(horizontal);
		layout.setGyroSteering(steering.equalsIgnoreCase("gyro"));
		layout.setFolder(root.optString("folder", ""));
		layout.setVolumeUpXbox(root.optString("volumeUp", ""));
		layout.setVolumeDownXbox(root.optString("volumeDown", ""));
		if(modeStr.equalsIgnoreCase("trackpad") || modeStr.equalsIgnoreCase("laptop")) {
			layout.setExtraDetail(Layout.EXTRA_MOUSE_TRACKPAD);
		} else if(modeStr.equalsIgnoreCase("touch") || modeStr.equalsIgnoreCase("absmouse")) {
			layout.setExtraDetail(Layout.EXTRA_MOUSE_ABSOLUTE);
		}
		result.setLayout(layout);
		
		JSONArray items = root.getJSONArray("items");
		for(int i = 0; i < items.length(); i++) {
			JSONObject item = items.getJSONObject(i);
			String type = item.optString("type", "button");
			boolean gridSnap = item.optBoolean("gridSnap", true);
			float x = (float)item.optDouble("x", 0);
			float y = (float)item.optDouble("y", 0);
			float width = (float)item.optDouble("width", 1);
			float height = (float)item.optDouble("height", 1);
			int textSize = item.optInt("textSize", 20);
			boolean isReset = item.optBoolean("reset", false);
			String text = item.optString("text");
			if(text.equals("")) text = String.format(Locale.getDefault(), "%d", i+1);
			
			Orientation orientation = Orientation.Both;
			String orientationType = item.optString("orientation", "both");
			if(orientationType.equals("both")) orientation = Orientation.Both;
			if(orientationType.equals("x")) orientation = Orientation.X;
			if(orientationType.equals("y")) orientation = Orientation.Y;
			
			Item component = null;
			if(type.equals("button")) {
				component = new Button(x, y, width, height, !gridSnap, text, textSize)
						.setResetButton(isReset)
						.setConfirmBeforeSend(item.optBoolean("confirm", false))
						.setLongPressHold(item.optBoolean("longPress", false))
						.setRepeatMode(item.optBoolean("repeat", false))
						.setXboxTarget(item.optString("xbox", ""))
                        .setDial(item.optInt("dialSteps",-1),item.optString("dialKeys","V/C")).setSpring(item.optBoolean("springSlider",false));
			} else if(type.equals("toggle")) {
				String xbox = item.optString("xbox", "");
				if (xbox.length() == 0 && text.equalsIgnoreCase("STEER")) {
					xbox = "STEER";
				}
				ToggleButton tb = new ToggleButton(x, y, width, height, !gridSnap, text, textSize);
				tb.setXboxTarget(xbox);
				if (xbox.equalsIgnoreCase("STEER")) {
					tb.setInitialOn(true);
				}
				component = tb;
			} else if(type.equals("slider")) {
				boolean isPedal = item.optBoolean("pedal", false);
				float topHoldPct = (float) Math.max(0.0, Math.min(45.0, item.optDouble("topHoldPct", 16.0))) / 100f;
				boolean autoReset = item.optBoolean("autoReset", true);
				float autoResetPos = (float) item.optDouble("autoResetPos", isPedal ? -1.0 : 0.0);
				int rotation = item.optInt("rotation", 0);
				String axisTarget = item.optString("axis", "");
				String axisXTarget = item.optString("axisX", "");
				String axisYTarget = item.optString("axisY", "");
				component = new Slider(x, y, width, height, !gridSnap, orientation)
						.setPedal(isPedal)
						.setTopHoldPct(topHoldPct)
						.setAutoReset(autoReset, autoResetPos)
						.setRotation(rotation)
						.setAxisTarget(axisTarget)
						.setAxisXTarget(axisXTarget)
						.setAxisYTarget(axisYTarget)
						.setLabel(item.optString("text", ""));
			} else if(type.equals("panel")) {
				component = new TouchPanel(x, y, width, height, !gridSnap, orientation);
			} else if(type.startsWith("hud_")) {
				component = new HudWidget(x, y, width, height, !gridSnap, type)
						.setLabel(item.optString("text", ""))
						.setAlwaysShow(item.optBoolean("alwaysShow", false));
			}
			if(component != null) layout.add(component);
		}
		
		return result;
	}
	
	static final int getModeId(String mode) {
		if(mode.equalsIgnoreCase("joystick") || mode.equalsIgnoreCase("js")) return ModeSpec.LAYOUTS_JS;
		if(mode.equalsIgnoreCase("mouse") || mode.equalsIgnoreCase("trackpad") || mode.equalsIgnoreCase("laptop")) return ModeSpec.LAYOUTS_MOUSE;
		if(mode.equalsIgnoreCase("touch") || mode.equalsIgnoreCase("absmouse")) return ModeSpec.LAYOUTS_MOUSE_ABS;
		if(mode.equalsIgnoreCase("slideshow") || mode.equalsIgnoreCase("slide")) return ModeSpec.LAYOUTS_SLIDE;
		return ModeSpec.LAYOUTS_JS;
	}
}
