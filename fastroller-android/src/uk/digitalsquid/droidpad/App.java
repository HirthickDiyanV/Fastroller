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

import java.util.ArrayList;
import java.util.List;

import uk.digitalsquid.droidpad.buttons.Button;
import uk.digitalsquid.droidpad.buttons.HudWidget;
import uk.digitalsquid.droidpad.buttons.Item;
import uk.digitalsquid.droidpad.buttons.Layout;
import uk.digitalsquid.droidpad.buttons.ModeSpec;
import uk.digitalsquid.droidpad.buttons.Orientation;
import uk.digitalsquid.droidpad.buttons.Slider;
import uk.digitalsquid.droidpad.buttons.ToggleButton;
import uk.digitalsquid.droidpad.buttons.TouchPanel;
import uk.digitalsquid.droidpad.layout.Scanner;
import android.app.Application;
import android.hardware.Sensor;
import android.hardware.SensorManager;

/**
 * Global session things, such as (new) button layout mechanism
 * @author william
 *
 */
public class App extends Application {
	
	private Scanner fileScanner;
	
	private List<Layout> getJSLayouts() {
		List<Layout> ret = new ArrayList<Layout>();
		ret.add(new Layout(new Item[] {
				new Button(0, 0, 4, 3, "1", 30),
				new Button(0, 3, 4, 2, "2", 30),
		}));
		ret.add(new Layout(new Item[] {
				new Button(0, 0, 4, 2, "1", 30),
				new Button(0, 2, 2, 3, "2", 30),
				new Button(2, 2, 2, 3, "3", 30),
		}));
		ret.add(new Layout(new Item[] {
				new Button(0, 0, 2, 2, "1", 30),
				new Button(2, 0, 2, 2, "2", 30),
				new Button(0, 2, 2, 3, "3", 30),
				new Button(2, 2, 2, 3, "4", 30),
		}));
		ret.add(new Layout(new Item[] {
				new Button(0, 0, 2, 2, "1", 30),
				new Button(2, 0, 2, 2, "2", 30),
				new Button(0, 2, 2, 3, "3", 30),
				new Button(2, 2, 2, 2, "4", 30),
				new Button(2, 4, 2, 1, "5", 30),
		}));
		ret.add(new Layout(new Item[] {
				new Button(1, 0, 2, 1, "1", 30),
				new Slider(1, 1, 2, 2, Orientation.Both),
				new Slider(0, 1, 1, 2, Orientation.Y),
				new Button(3, 0, 1, 1, "2", 30),
				new Button(0, 0, 1, 1, "3", 30),
				new Button(3, 1, 1, 2, "4", 30),
				new Button(0, 3, 1, 1, "5", 30),
				new ToggleButton(1, 3, 1, 1, "6", 30),
				new ToggleButton(2, 3, 1, 1, "7", 30),
				new Button(3, 3, 1, 1, "8", 30),
				
				new ToggleButton(0, 4, 1, 1, "9", 30),
				new Button(1, 4, 2, 1, "10", 30),
				new Button(3, 4, 1, 1, "11", 30),
		}));
		ret.add(new Layout(new Item[] {
				new Slider(0, 1, 4, 3, Orientation.Both),
				
				new Button(0, 4, 1, 1, "1", 30),
				new Button(1, 4, 2, 1, "2", 30),
				new Button(3, 4, 1, 1, "3", 30),

				new Button(0, 0, 1, 1, "4", 30),
				new Button(1, 0, 1, 1, "5", 30),
				new Button(2, 0, 1, 1, "6", 30),
				new Button(3, 0, 1, 1, "7", 30),
		}));
		ret.add(new Layout(new Item[] {
				new Slider(0, 1, 4, 3, Orientation.Both),
				
				new Button(0, 4, 1, 1, "1", 30),
				new Button(1, 4, 2, 1, "2", 30),
				new ToggleButton(3, 4, 1, 1, "3", 30),

				new ToggleButton(0, 0, 1, 1, "4", 30),
				new Button(1, 0, 1, 1, "5", 30),
				new Button(2, 0, 1, 1, "6", 30),
				new ToggleButton(3, 0, 1, 1, "7", 30),
		}));
		ret.add(new Layout(new Item[] {
				new Slider(1, 1, 2, 2, Orientation.Both),
				
				new Slider(1, 0, 2, 1, Orientation.X),
				new Slider(0, 1, 1, 2, Orientation.Y),
				new Slider(1, 3, 2, 1, Orientation.X),
				new Slider(3, 1, 1, 2, Orientation.Y),
				
				new Button(0, 3, 1, 1, "1", 30),
				new Button(3, 3, 1, 1, "2", 30),

				new Button(0, 4, 1, 1, "3", 30),
				new Button(1, 4, 1, 1, "4", 30),
				new Button(2, 4, 1, 1, "5", 30),
				new Button(3, 4, 1, 1, "6", 30),
				
				new ToggleButton(0, 0, 1, 1, "7", 30),
				new ToggleButton(3, 0, 1, 1, "8", 30),
		}));
		// Put built-in Racing Wheel & Fighting Pad at root, and group legacy Joystick 1..8 into "Classic Joysticks" folder!
		{
			Layout wheel = new Layout("Racing Wheel (Pedals + Gyro)", "Spring-return Brake/Gas pedals (0->100%), ABXY, STEER toggle, mini stick & F1 25 HUD.", 1, 1);
			wheel.setActivityHorizontal(true);
			wheel.setGyroSteering(isGyroSupported());
			// Zero-overlap Racing Wheel layout (verified)
			wheel.add(new Slider(0.02f, 0.14f, 0.21f, 0.80f, true, Orientation.Y).setPedal(true).setLabel("BRAKE").setAxisTarget("lt"));
			wheel.add(new Slider(0.77f, 0.14f, 0.21f, 0.80f, true, Orientation.Y).setPedal(true).setLabel("GAS").setAxisTarget("rt"));
			wheel.add(new Button(0.26f, 0.03f, 0.13f, 0.11f, true, "LB", 14).setXboxTarget("LB"));
			wheel.add(new Button(0.42f, 0.03f, 0.16f, 0.11f, true, "Guide", 14).setXboxTarget("GUIDE"));
			wheel.add(new Button(0.61f, 0.03f, 0.13f, 0.11f, true, "RB", 14).setXboxTarget("RB"));
			wheel.add(new Button(0.26f, 0.17f, 0.14f, 0.11f, true, "Back", 13).setXboxTarget("BACK"));
			wheel.add(new Button(0.43f, 0.17f, 0.14f, 0.11f, true, "RST", 13).setResetButton(true).setXboxTarget("NONE"));
			wheel.add(new Button(0.60f, 0.17f, 0.14f, 0.11f, true, "Start", 13).setXboxTarget("START"));
			wheel.add(new Button(0.26f, 0.31f, 0.14f, 0.11f, true, "LS", 13).setXboxTarget("L3"));
			wheel.add(new Button(0.60f, 0.31f, 0.14f, 0.11f, true, "RS", 13).setXboxTarget("R3"));
			wheel.add(new Button(0.44f, 0.36f, 0.12f, 0.14f, true, "Y", 20).setXboxTarget("Y"));
			wheel.add(new Button(0.29f, 0.49f, 0.12f, 0.14f, true, "X", 20).setXboxTarget("X"));
			wheel.add(new Button(0.59f, 0.49f, 0.12f, 0.14f, true, "B", 20).setXboxTarget("B"));
			wheel.add(new Button(0.44f, 0.62f, 0.12f, 0.14f, true, "A", 20).setXboxTarget("A"));
			wheel.add(new HudWidget(0.25f, 0.002f, 0.50f, 0.026f, true, "hud_rpm").setLabel("RPM"));
			wheel.add(new HudWidget(0.405f, 0.286f, 0.19f, 0.068f, true, "hud_pod").setLabel("HUD"));
			ToggleButton steerToggle = new ToggleButton(0.27f, 0.81f, 0.19f, 0.14f, true, "STEER", 12);
			steerToggle.setXboxTarget("STEER");
			steerToggle.setInitialOn(true);
			wheel.add(steerToggle);
			wheel.add(new Slider(0.54f, 0.77f, 0.17f, 0.20f, true, Orientation.Both));
			ret.add(wheel);

			// Built-in Fighting Pad / Arcade Gamepad (zero-overlap 16 controls, perfect for 2-player local!)
			Layout fight = new Layout("Fighting Pad (D-Pad + 6 Buttons)", "Ergonomic gamepad for fighting games & 2-player local co-op: D-Pad, ABXY, LB/RB, LT/RT & mini stick.", 1, 1);
			fight.setActivityHorizontal(true);
			fight.setGyroSteering(false);
			fight.add(new Button(0.02f, 0.04f, 0.16f, 0.13f, true, "LB", 15).setXboxTarget("LB"));
			fight.add(new Button(0.20f, 0.04f, 0.14f, 0.13f, true, "LT", 15).setXboxTarget("LT"));
			fight.add(new Button(0.42f, 0.04f, 0.16f, 0.12f, true, "Guide", 13).setXboxTarget("GUIDE"));
			fight.add(new Button(0.66f, 0.04f, 0.14f, 0.13f, true, "RT", 15).setXboxTarget("RT"));
			fight.add(new Button(0.82f, 0.04f, 0.16f, 0.13f, true, "RB", 15).setXboxTarget("RB"));
			fight.add(new Button(0.36f, 0.20f, 0.12f, 0.12f, true, "Back", 12).setXboxTarget("BACK"));
			fight.add(new Button(0.52f, 0.20f, 0.12f, 0.12f, true, "Start", 12).setXboxTarget("START"));
			fight.add(new Button(0.09f, 0.24f, 0.12f, 0.19f, true, "▲", 20).setXboxTarget("DPAD_UP"));
			fight.add(new Button(0.02f, 0.45f, 0.11f, 0.19f, true, "◄", 20).setXboxTarget("DPAD_LEFT"));
			fight.add(new Button(0.15f, 0.45f, 0.11f, 0.19f, true, "►", 20).setXboxTarget("DPAD_RIGHT"));
			fight.add(new Button(0.09f, 0.66f, 0.12f, 0.19f, true, "▼", 20).setXboxTarget("DPAD_DOWN"));
			fight.add(new Button(0.76f, 0.24f, 0.12f, 0.19f, true, "Y", 22).setXboxTarget("Y"));
			fight.add(new Button(0.66f, 0.45f, 0.12f, 0.19f, true, "X", 22).setXboxTarget("X"));
			fight.add(new Button(0.86f, 0.45f, 0.12f, 0.19f, true, "B", 22).setXboxTarget("B"));
			fight.add(new Button(0.76f, 0.66f, 0.12f, 0.19f, true, "A", 22).setXboxTarget("A"));
			fight.add(new Slider(0.40f, 0.56f, 0.20f, 0.34f, true, Orientation.Both).setAxisXTarget("lx").setAxisYTarget("ly"));
			ret.add(fight);
		}
		for (int i = 0; i < ret.size(); i++) {
			Layout l = ret.get(i);
			if (l.getTitle() == null || (!l.getTitle().startsWith("Racing Wheel") && !l.getTitle().startsWith("Fighting Pad"))) {
				l.setFolder("Classic Joysticks");
			}
		}
		return ret;
	}
	private List<Layout> getMouseLayouts() {
		List<Layout> ret = new ArrayList<Layout>();
		ret.add(new Layout(R.string.layout_mouse_simple, R.string.layout_mouse_simple_desc, 5, 5, new Item[] {
				new Button(0, 0, 2, 5, "Left"),
				new Button(2, 0, 1, 2, "Middle"),
				new TouchPanel(2, 2, 1, 3, Orientation.Y),
				new Button(3, 0, 2, 5, "Right"),
		}));
		ret.add(new Layout(R.string.layout_mouse_adv, R.string.layout_mouse_adv_desc, Layout.EXTRA_MOUSE_TRACKPAD, 5, 8, new Item[] {
				new TouchPanel(0, 0, 5, 5, Orientation.Both),
				new Button(0, 5, 2, 3, "Left"),
				new Button(2, 5, 1, 1, "Middle"),
				new TouchPanel(2, 6, 1, 2, Orientation.Y),
				new Button(3, 5, 2, 3, "Right"),
		}));
		
		// This layout requires a gyroscope.
		if(isGyroSupported()) ret.add(new Layout(R.string.layout_mouse_abs, R.string.layout_mouse_abs_desc, Layout.EXTRA_MOUSE_ABSOLUTE, 5, 5, new Item[] {
				new Button(0, 0, 2, 5, "Left"),
				new Button(2, 0, 1, 2, "Middle"),
				new TouchPanel(2, 2, 1, 3, Orientation.Y),
				new Button(3, 0, 2, 4, "Right"),
				new Button(3, 4, 2, 1, "Reset").setResetButton(true),
		}));
		return ret;
	}
	private List<Layout> getSlideLayouts() {
		List<Layout> ret = new ArrayList<Layout>();
		ret.add(new Layout(R.string.layout_slide, R.string.layout_slide_desc, 4, 5, new Item[] {
				new Button(0, 3, 4, 2, "Next slide", 30),
				new Button(1, 2, 2, 1, "Prev slide", 16),
				new Button(0, 2, 1, 1, "Start"),
				new Button(3, 2, 1, 1, "End"),
				new ToggleButton(3, 0, 1, 2, "White", 0),
				new ToggleButton(2, 0, 1, 2, "Black", 0),
				new Button(0, 0, 2, 1, "Beginning"),
				new Button(0, 1, 2, 1, "End"),
		}));
		return ret;
	}
	
	/**
	 * Gets the layouts with the title & description filled in. Makes them up if they aren't present.
	 * @param type
	 * @return
	 */
	public final List<Layout> getLayouts(int type) {
		if(fileScanner == null) fileScanner = new Scanner(getBaseContext());
		List<Layout> ret;
		switch(type) {
		case ModeSpec.LAYOUTS_JS:
			ret = getJSLayouts();
			ret.addAll(fileScanner.getJsModes());
			break;
		case ModeSpec.LAYOUTS_MOUSE:
			ret = getMouseLayouts();
			ret.addAll(fileScanner.getMouseModes());
			break;
		case ModeSpec.LAYOUTS_SLIDE:
			ret = getSlideLayouts();
			ret.addAll(fileScanner.getSlideshowModes());
			break;
		default:
			throw new IllegalArgumentException("Invalid value for 'type'");
		}
		
		// Used to label unlabelled modes.
		int posCounter = 0;
		for(Layout l : ret) {
			posCounter++;
			if(l.titleId == -1) {
				String name = "???";
				switch(type) { // Get class name
				case ModeSpec.LAYOUTS_JS:
					name = "Joystick"; // i18nise?
					break;
				case ModeSpec.LAYOUTS_MOUSE:
					name = "Mouse";
					break;
				case ModeSpec.LAYOUTS_SLIDE:
					name = "Slideshow";
					break;
				}
				l.setTitle(getString(R.string.generic_layout_title, name, posCounter));
			} else if(l.titleId == -2) {
				// Do nothing
			} else {
				l.setTitle(getString(l.titleId));
			}
			
			if(l.descriptionId == -1) {
				int buttonCount = 0;
				int sliderCount = 0;
				int trackCount = 0;
				for(Item i : l) {
					if(i instanceof Button)
						buttonCount++;
					if(i instanceof Slider)
						sliderCount++;
					if(i instanceof TouchPanel)
						trackCount++;
				}
				l.setDescription(getString(R.string.generic_layout_description, buttonCount, sliderCount, trackCount));
			} else if(l.descriptionId == -2) {
				// Do nothing
			} else {
				l.setDescription(getString(l.descriptionId));
			}
		}
		return ret;
	}
	
	/**
	 * Rescans custom layouts on SD card
	 */
	public void rescanFiles() {
		if(fileScanner == null) fileScanner = new Scanner(getBaseContext());
		fileScanner.rescan();
	}
	
	/**
	 * Returns <code>true</code> if the current device reports having a gyroscope.
	 * @return
	 */
	public boolean isGyroSupported() {
		SensorManager manager = (SensorManager) getSystemService(SENSOR_SERVICE);
		if(manager == null) return false;
		return manager.getSensorList(Sensor.TYPE_GYROSCOPE).size() > 0;
	}
	
	public boolean isServiceRequired() {
		return serviceRequired;
	}
	public void setServiceRequired(boolean serviceRequired) {
		this.serviceRequired = serviceRequired;
	}

	/**
	 * When set to true, the background service is not allowed to die. If false,
	 * the background service will die at some point after disconnecting successfully.
	 */
	private boolean serviceRequired = true;
	
	private Pairing pairing;
	
	public Pairing getPairingEngine() {
		if(pairing == null) pairing = new Pairing(this);
		return pairing;
	}
}
