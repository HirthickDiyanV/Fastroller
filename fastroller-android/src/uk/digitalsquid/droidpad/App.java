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
			Layout f1 = new Layout("Formula Wheel", "F1 25 live dashboard. Swipe to change page.", 1, 1);
			f1.setActivityHorizontal(true);
			f1.setGyroSteering(false);
			f1.add(new HudWidget(0.25f, 0.19f, 0.5f, 0.47f, true, "hud_f1"));
			f1.add(new Slider(0.0f, 0.0167f, 0.24f, 0.9706f, true, Orientation.Y).setPedal(true).setTopHoldPct(0.04f).setLabel("BRAKE").setAxisTarget("lt"));
			f1.add(new Slider(0.76f, 0.02f, 0.24f, 0.98f, true, Orientation.Y).setPedal(true).setTopHoldPct(0.11f).setLabel("GAS").setAxisTarget("rt"));
			f1.add(new Button(0.25f, 0.01f, 0.095f, 0.17f, true, "Shift -", 12).setXboxTarget("LB"));
			f1.add(new Button(0.35f, 0.01f, 0.095f, 0.17f, true, "DRS", 12).setXboxTarget("A"));
			f1.add(new Button(0.45f, 0.01f, 0.095f, 0.17f, true, "Radio", 12).setXboxTarget("Y"));
			f1.add(new Button(0.55f, 0.01f, 0.095f, 0.17f, true, "ERS", 12).setXboxTarget("B"));
			f1.add(new Button(0.65f, 0.01f, 0.095f, 0.17f, true, "Shift +", 12).setXboxTarget("RB"));
			f1.add(new Button(0.25f, 0.67f, 0.12f, 0.15f, true, "BB -", 12).setXboxTarget("KEY_K"));
			f1.add(new Button(0.375f, 0.67f, 0.12f, 0.15f, true, "BB +", 12).setXboxTarget("KEY_J"));
			f1.add(new Button(0.5f, 0.67f, 0.12f, 0.15f, true, "DIFF -", 12).setXboxTarget("KEY_U"));
			f1.add(new Button(0.625f, 0.67f, 0.12f, 0.15f, true, "DIFF +", 12).setXboxTarget("KEY_I"));
			f1.add(new Button(0.25f, 0.83f, 0.095f, 0.16f, true, "N", 12).setXboxTarget("L3"));
			f1.add(new Button(0.35f, 0.83f, 0.095f, 0.16f, true, "PIT", 12).setXboxTarget("X"));
			f1.add(new Button(0.45f, 0.83f, 0.095f, 0.16f, true, "MFD", 12).setXboxTarget("START"));
			f1.add(new Button(0.55f, 0.83f, 0.095f, 0.16f, true, "BOX", 12).setXboxTarget("BACK"));
			f1.add(new Button(0.65f, 0.83f, 0.095f, 0.16f, true, "R", 12).setXboxTarget("R3"));
			ret.add(f1);

			// Built-in Fighting Pad (Street Fighter 3x3 arcade grid with Y+B & A+B combo buttons — matches Ref SS/Update 3)
			Layout fight = new Layout("Fighting Pad (Street Fighter)", "Arcade 3x3 grid (LB/LT/RB, Y+B/Y/A+B, X/A/B), RT, Back/Start & dual sticks.", 1, 1);
			fight.setActivityHorizontal(true);
			fight.setGyroSteering(false);
			fight.add(new Button(0.05f, 0.03f, 0.13f, 0.15f, true, "RT", 16).setXboxTarget("RT"));
			fight.add(new Button(0.26f, 0.04f, 0.14f, 0.10f, true, "Back", 13).setXboxTarget("BACK"));
			fight.add(new Button(0.42f, 0.04f, 0.14f, 0.10f, true, "Start", 13).setXboxTarget("START"));
			fight.add(new Slider(0.07f, 0.30f, 0.22f, 0.38f, true, Orientation.Both).setAxisXTarget("lx").setAxisYTarget("ly"));
			fight.add(new Slider(0.32f, 0.56f, 0.17f, 0.29f, true, Orientation.Both).setAxisXTarget("rx").setAxisYTarget("ry"));
			fight.add(new Button(0.52f, 0.22f, 0.14f, 0.22f, true, "LB", 18).setXboxTarget("LB"));
			fight.add(new Button(0.68f, 0.22f, 0.14f, 0.22f, true, "LT", 18).setXboxTarget("LT"));
			fight.add(new Button(0.84f, 0.22f, 0.14f, 0.22f, true, "RB", 18).setXboxTarget("RB"));
			fight.add(new Button(0.52f, 0.47f, 0.14f, 0.22f, true, "Y+B", 17).setXboxTarget("Y+B"));
			fight.add(new Button(0.68f, 0.47f, 0.14f, 0.22f, true, "Y", 22).setXboxTarget("Y"));
			fight.add(new Button(0.84f, 0.47f, 0.14f, 0.22f, true, "A+B", 17).setXboxTarget("A+B"));
			fight.add(new Button(0.52f, 0.72f, 0.14f, 0.22f, true, "X", 22).setXboxTarget("X"));
			fight.add(new Button(0.68f, 0.72f, 0.14f, 0.22f, true, "A", 22).setXboxTarget("A"));
			fight.add(new Button(0.84f, 0.72f, 0.14f, 0.22f, true, "B", 22).setXboxTarget("B"));
			ret.add(fight);

			// Built-in Xbox Controller (matches Ref SS/Update 3/xbox.jpeg, zero-overlap 19 controls)
			Layout xbox = new Layout("Xbox Controller", "Full Xbox layout: LT/LB/Guide/RB/RT, Back/Start, LS/RS, D-Pad, dual sticks & ABXY.", 1, 1);
			xbox.setActivityHorizontal(true);
			xbox.setGyroSteering(false);
			xbox.add(new Button(0.04f, 0.03f, 0.16f, 0.10f, true, "LT", 14).setXboxTarget("LT"));
			xbox.add(new Button(0.23f, 0.03f, 0.16f, 0.10f, true, "LB", 14).setXboxTarget("LB"));
			xbox.add(new Button(0.42f, 0.03f, 0.16f, 0.10f, true, "Guide", 13).setXboxTarget("GUIDE"));
			xbox.add(new Button(0.61f, 0.03f, 0.16f, 0.10f, true, "RB", 14).setXboxTarget("RB"));
			xbox.add(new Button(0.80f, 0.03f, 0.16f, 0.10f, true, "RT", 14).setXboxTarget("RT"));
			xbox.add(new Button(0.34f, 0.20f, 0.14f, 0.10f, true, "Back", 12).setXboxTarget("BACK"));
			xbox.add(new Button(0.52f, 0.20f, 0.14f, 0.10f, true, "Start", 12).setXboxTarget("START"));
			xbox.add(new Button(0.34f, 0.33f, 0.14f, 0.10f, true, "LS", 12).setXboxTarget("L3"));
			xbox.add(new Button(0.52f, 0.33f, 0.14f, 0.10f, true, "RS", 12).setXboxTarget("R3"));
			xbox.add(new Slider(0.08f, 0.26f, 0.20f, 0.34f, true, Orientation.Both).setAxisXTarget("lx").setAxisYTarget("ly"));
			xbox.add(new Button(0.24f, 0.62f, 0.08f, 0.13f, true, "▲", 16).setXboxTarget("DPAD_UP"));
			xbox.add(new Button(0.14f, 0.76f, 0.09f, 0.09f, true, "◄", 16).setXboxTarget("DPAD_LEFT"));
			xbox.add(new Button(0.33f, 0.76f, 0.09f, 0.09f, true, "►", 16).setXboxTarget("DPAD_RIGHT"));
			xbox.add(new Button(0.24f, 0.86f, 0.08f, 0.12f, true, "▼", 16).setXboxTarget("DPAD_DOWN"));
			xbox.add(new Slider(0.47f, 0.63f, 0.19f, 0.32f, true, Orientation.Both).setAxisXTarget("rx").setAxisYTarget("ry"));
			xbox.add(new Button(0.77f, 0.22f, 0.11f, 0.18f, true, "Y", 20).setXboxTarget("Y"));
			xbox.add(new Button(0.67f, 0.42f, 0.11f, 0.18f, true, "X", 20).setXboxTarget("X"));
			xbox.add(new Button(0.87f, 0.42f, 0.11f, 0.18f, true, "B", 20).setXboxTarget("B"));
			xbox.add(new Button(0.77f, 0.62f, 0.11f, 0.18f, true, "A", 20).setXboxTarget("A"));
			ret.add(xbox);

			// Built-in PS5 DualSense Controller (matches Ref SS/Update 3/ps5.jpeg, zero-overlap 20 controls)
			Layout ps5 = new Layout("PS5 DualSense", "DualSense layout: L1/L2/R1/R2, L3/R3, Share/Options, Touchpad, PS, D-Pad, △□○✕ & dual sticks.", 1, 1);
			ps5.setActivityHorizontal(true);
			ps5.setGyroSteering(false);
			ps5.add(new Button(0.06f, 0.05f, 0.14f, 0.20f, true, "L2", 18).setXboxTarget("LT"));
			ps5.add(new Button(0.22f, 0.02f, 0.15f, 0.14f, true, "L1", 16).setXboxTarget("LB"));
			ps5.add(new Button(0.63f, 0.02f, 0.15f, 0.14f, true, "R1", 16).setXboxTarget("RB"));
			ps5.add(new Button(0.80f, 0.05f, 0.14f, 0.20f, true, "R2", 18).setXboxTarget("RT"));
			ps5.add(new Button(0.23f, 0.19f, 0.11f, 0.16f, true, "L3", 14).setXboxTarget("L3"));
			ps5.add(new Button(0.36f, 0.19f, 0.09f, 0.14f, true, "CRT", 11).setXboxTarget("BACK"));
			ps5.add(new Button(0.55f, 0.19f, 0.09f, 0.14f, true, "OPT", 11).setXboxTarget("START"));
			ps5.add(new Button(0.66f, 0.19f, 0.11f, 0.16f, true, "R3", 14).setXboxTarget("R3"));
			ps5.add(new TouchPanel(0.37f, 0.38f, 0.26f, 0.28f, true, Orientation.Both));
			ps5.add(new Button(0.45f, 0.72f, 0.10f, 0.18f, true, "PS", 15).setXboxTarget("GUIDE"));
			ps5.add(new Button(0.11f, 0.33f, 0.09f, 0.14f, true, "▲", 16).setXboxTarget("DPAD_UP"));
			ps5.add(new Button(0.02f, 0.48f, 0.09f, 0.14f, true, "◄", 16).setXboxTarget("DPAD_LEFT"));
			ps5.add(new Button(0.20f, 0.48f, 0.09f, 0.14f, true, "►", 16).setXboxTarget("DPAD_RIGHT"));
			ps5.add(new Button(0.11f, 0.63f, 0.09f, 0.14f, true, "▼", 16).setXboxTarget("DPAD_DOWN"));
			ps5.add(new Button(0.80f, 0.33f, 0.09f, 0.14f, true, "△", 18).setXboxTarget("Y"));
			ps5.add(new Button(0.71f, 0.48f, 0.09f, 0.14f, true, "□", 18).setXboxTarget("X"));
			ps5.add(new Button(0.89f, 0.48f, 0.09f, 0.14f, true, "○", 18).setXboxTarget("B"));
			ps5.add(new Button(0.80f, 0.63f, 0.09f, 0.14f, true, "✕", 18).setXboxTarget("A"));
			ps5.add(new Slider(0.22f, 0.69f, 0.16f, 0.27f, true, Orientation.Both).setAxisXTarget("lx").setAxisYTarget("ly"));
			ps5.add(new Slider(0.62f, 0.69f, 0.16f, 0.27f, true, Orientation.Both).setAxisXTarget("rx").setAxisYTarget("ry"));
			ret.add(ps5);
		}
		for (int i = 0; i < ret.size(); i++) {
			Layout l = ret.get(i);
			String t = l.getTitle();
			if (t == null || (!t.startsWith("Formula Wheel") && !t.startsWith("Racing Wheel") && !t.startsWith("Fighting Pad") && !t.startsWith("Xbox Controller") && !t.startsWith("PS5 DualSense"))) {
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
		Layout trackpad = new Layout(R.string.layout_mouse_adv, R.string.layout_mouse_adv_desc, Layout.EXTRA_MOUSE_TRACKPAD, 8, 6, new Item[] {
				new TouchPanel(0, 0, 8, 4, Orientation.Both),
				new Button(0, 4, 3, 2, "Left"),
				new Button(3, 4, 2, 2, "Middle"),
				new Button(5, 4, 3, 2, "Right"),
		});
		trackpad.setActivityHorizontal(true);
		ret.add(trackpad);
		
		// This layout requires a gyroscope (landscape pointing mouse).
		if(isGyroSupported()) {
			Layout absMouse = new Layout(R.string.layout_mouse_abs, R.string.layout_mouse_abs_desc, Layout.EXTRA_MOUSE_ABSOLUTE, 5, 5, new Item[] {
					new Button(0, 0, 2, 5, "Left"),
					new Button(2, 0, 1, 2, "Middle"),
					new TouchPanel(2, 2, 1, 3, Orientation.Y),
					new Button(3, 0, 2, 4, "Right"),
					new Button(3, 4, 2, 1, "Reset").setResetButton(true),
			});
			absMouse.setActivityHorizontal(true);
			ret.add(absMouse);
		}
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
		// Landscape Slideshow + Laser remote (button indices 0..7 match classic presenter;
		// 8 = Laser hold, 9 = Laser Lock toggle, 10 = Re-center gyro laser).
		Layout slideLaser = new Layout(R.string.layout_slide_laser, R.string.layout_slide_laser_desc, 6, 4, new Item[] {
				new Button(2, 2, 4, 2, "Next slide", 30),          // 0
				new Button(0, 2, 2, 2, "Prev slide", 20),          // 1
				new Button(0, 1, 1, 1, "Start F5"),                // 2
				new Button(1, 1, 1, 1, "End ESC"),                 // 3
				new ToggleButton(5, 0, 1, 1, "White", 0),          // 4
				new ToggleButton(5, 1, 1, 1, "Black", 0),          // 5
				new Button(0, 0, 1, 1, "First"),                   // 6
				new Button(1, 0, 1, 1, "Last"),                    // 7
				new Button(2, 0, 2, 2, "LASER", 26),               // 8 (hold to shine)
				new ToggleButton(4, 1, 1, 1, "Lock", 0),           // 9 (hands-free toggle)
				new Button(4, 0, 1, 1, "Center").setResetButton(true), // 10 (re-center)
		});
		slideLaser.setActivityHorizontal(true);
		ret.add(slideLaser);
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
