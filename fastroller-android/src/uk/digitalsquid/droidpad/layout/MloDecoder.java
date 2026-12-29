package uk.digitalsquid.droidpad.layout;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.StringReader;
import java.util.Locale;
import java.util.zip.ZipEntry;
import java.util.zip.ZipInputStream;

import org.json.JSONArray;
import org.json.JSONObject;
import org.xmlpull.v1.XmlPullParser;
import org.xmlpull.v1.XmlPullParserFactory;

import uk.digitalsquid.droidpad.buttons.Button;
import uk.digitalsquid.droidpad.buttons.Layout;
import uk.digitalsquid.droidpad.buttons.ModeSpec;
import uk.digitalsquid.droidpad.buttons.Orientation;
import uk.digitalsquid.droidpad.buttons.Slider;
import uk.digitalsquid.droidpad.buttons.TouchPanel;

/**
 * Imports Monect PC Remote (.mlo) custom layout archives (ZIP containing layout.xml / *.json,
 * or plain JSON .mlo files) into Fastroller ModeSpec layouts.
 */
public class MloDecoder {

	public static ModeSpec decodeLayout(File file) throws IOException {
		byte[] raw = readAll(new FileInputStream(file));
		String defaultName = file.getName();
		if (defaultName.toLowerCase(Locale.US).endsWith(".mlo")) {
			defaultName = defaultName.substring(0, defaultName.length() - 4);
		}
		if (raw.length == 0) {
			throw new IOException("Empty .mlo file");
		}
		// Plain JSON .mlo
		String trimmedHead = new String(raw, 0, Math.min(raw.length, 64), "UTF-8").trim();
		if (trimmedHead.startsWith("{")) {
			return decodeMloJson(new String(raw, "UTF-8"), defaultName);
		}
		// ZIP-based .mlo (contains layout.xml or *.json)
		if (raw.length >= 2 && raw[0] == 'P' && raw[1] == 'K') {
			String xmlText = null;
			String jsonText = null;
			try {
				ZipInputStream zis = new ZipInputStream(new FileInputStream(file));
				ZipEntry ze;
				while ((ze = zis.getNextEntry()) != null) {
					String zn = ze.getName().toLowerCase(Locale.US);
					if (zn.equals("layout.xml") || zn.endsWith("/layout.xml")) {
						xmlText = new String(readAll(zis), "UTF-8");
					} else if (zn.endsWith(".json") && jsonText == null) {
						jsonText = new String(readAll(zis), "UTF-8");
					}
					zis.closeEntry();
				}
				zis.close();
			} catch (IOException e) {
				throw new IOException("Corrupted .mlo ZIP archive (make sure it was copied in binary mode, not as text): " + e.getMessage());
			}
			if (jsonText != null && jsonText.trim().startsWith("{")) {
				return decodeMloJson(jsonText, defaultName);
			}
			if (xmlText != null && xmlText.trim().length() > 0) {
				return decodeMloXml(xmlText, defaultName);
			}
			throw new IOException("No layout.xml or .json found inside .mlo archive");
		}
		throw new IOException("Unsupported .mlo file format");
	}

	private static ModeSpec decodeMloJson(String text, String defaultName) throws IOException {
		try {
			JSONObject root = new JSONObject(text);
			if (root.has("items")) {
				// Already Fastroller JSON schema
				return JsonDecoder.decodeLayout(text);
			}
			String name = root.optString("layout_name", root.optString("name", defaultName));
			Layout layout = new Layout(name, "Imported from .mlo", 1, 1);
			layout.setActivityHorizontal(true);
			layout.setGyroSteering(false);
			JSONArray els = root.optJSONArray("elements");
			if (els != null) {
				for (int i = 0; i < els.length(); i++) {
					JSONObject o = els.getJSONObject(i);
					String type = o.optString("type", "button").toLowerCase(Locale.US);
					float x = (float) o.optDouble("x", 0.5);
					float y = (float) o.optDouble("y", 0.5);
					float sizePx = (float) o.optDouble("size", 100.0);
					float w = normSize(o.has("width") ? (float) o.optDouble("width", 0.12) : sizePx / 1280f, 0.08f, 0.35f);
					float h = normSize(o.has("height") ? (float) o.optDouble("height", 0.16) : sizePx / 720f, 0.10f, 0.45f);
					if (x > 1.5f) x /= 1280f;
					if (y > 1.5f) y /= 720f;
					float left = clamp(x - w * 0.5f, 0f, 1f - w);
					float top = clamp(y - h * 0.5f, 0f, 1f - h);
					String key = o.optString("key", "");
					String label = o.optString("label", key.length() > 0 ? key : "BTN");
					addMappedControl(layout, type, label, key, left, top, w, h);
				}
			}
			ModeSpec spec = new ModeSpec();
			spec.setMode(ModeSpec.LAYOUTS_JS);
			spec.setLayout(layout);
			return spec;
		} catch (Exception e) {
			throw new IOException("Failed to decode JSON .mlo: " + e.getMessage());
		}
	}

	private static ModeSpec decodeMloXml(String xmlText, String defaultName) throws IOException {
		try {
			XmlPullParserFactory f = XmlPullParserFactory.newInstance();
			XmlPullParser p = f.newPullParser();
			p.setInput(new StringReader(xmlText));
			Layout layout = new Layout(defaultName, "Imported from .mlo", 1, 1);
			layout.setActivityHorizontal(true);
			layout.setGyroSteering(false);
			float canvasW = 1280f, canvasH = 720f;
			int ev = p.getEventType();
			while (ev != XmlPullParser.END_DOCUMENT) {
				if (ev == XmlPullParser.START_TAG) {
					String tag = p.getName().toLowerCase(Locale.US);
					if (tag.equals("layout") || tag.equals("root")) {
						String nm = attr(p, "name", "title", "layoutName");
						if (nm.length() > 0) layout.setTitle(nm);
						float cw = parseFloat(attr(p, "width", "screenWidth", "canvasWidth"), 0f);
						float ch = parseFloat(attr(p, "height", "screenHeight", "canvasHeight"), 0f);
						if (cw > 10f) canvasW = cw;
						if (ch > 10f) canvasH = ch;
					} else if (tag.contains("button") || tag.contains("btn") || tag.contains("joystick") || tag.contains("stick")
							|| tag.contains("dpad") || tag.contains("touch") || tag.contains("pad") || tag.contains("slider") || tag.contains("trigger")) {
						float rx = parseFloat(attr(p, "x", "left", "posX"), 0.5f);
						float ry = parseFloat(attr(p, "y", "top", "posY"), 0.5f);
						float rw = parseFloat(attr(p, "width", "w", "size"), 0.12f);
						float rh = parseFloat(attr(p, "height", "h", "size"), 0.16f);
						if (rx > 1.5f) rx /= canvasW;
						if (ry > 1.5f) ry /= canvasH;
						if (rw > 1.5f) rw /= canvasW;
						if (rh > 1.5f) rh /= canvasH;
						rw = normSize(rw, 0.06f, 0.5f);
						rh = normSize(rh, 0.08f, 0.6f);
						rx = clamp(rx, 0f, 1f - rw);
						ry = clamp(ry, 0f, 1f - rh);
						String key = attr(p, "key", "code", "value");
						String label = attr(p, "label", "text", "name");
						if (label.length() == 0) label = key.length() > 0 ? key : tag;
						addMappedControl(layout, tag, label, key, rx, ry, rw, rh);
					}
				}
				ev = p.next();
			}
			ModeSpec spec = new ModeSpec();
			spec.setMode(ModeSpec.LAYOUTS_JS);
			spec.setLayout(layout);
			return spec;
		} catch (Exception e) {
			throw new IOException("Failed to decode XML .mlo: " + e.getMessage());
		}
	}

	private static void addMappedControl(Layout layout, String type, String label, String key, float x, float y, float w, float h) {
		String kl = (key != null ? key : "").toUpperCase(Locale.US);
		if (type.contains("joystick") || type.contains("stick")) {
			boolean right = kl.contains("RIGHT") || kl.equals("RS") || kl.equals("R");
			Slider s = new Slider(x, y, w, h, true, Orientation.Both);
			s.setAxisXTarget(right ? "rx" : "lx").setAxisYTarget(right ? "ry" : "ly");
			layout.add(s);
		} else if (type.contains("dpad")) {
			float cw = w / 3f, ch = h / 3f;
			layout.add(new Button(x + cw, y, cw, ch, true, "▲", 18).setXboxTarget("DPAD_UP"));
			layout.add(new Button(x, y + ch, cw, ch, true, "◄", 18).setXboxTarget("DPAD_LEFT"));
			layout.add(new Button(x + cw * 2f, y + ch, cw, ch, true, "►", 18).setXboxTarget("DPAD_RIGHT"));
			layout.add(new Button(x + cw, y + ch * 2f, cw, ch, true, "▼", 18).setXboxTarget("DPAD_DOWN"));
		} else if (type.contains("touch") || type.contains("pad")) {
			layout.add(new TouchPanel(x, y, w, h, true, Orientation.Both));
		} else if (type.contains("slider") || type.contains("trigger")) {
			boolean isLt = kl.contains("L2") || kl.contains("LT") || kl.contains("LEFT");
			layout.add(new Slider(x, y, w, h, true, Orientation.Y).setPedal(true).setLabel(label).setAxisTarget(isLt ? "lt" : "rt"));
		} else {
			String mapped = mapXboxToken(kl);
			layout.add(new Button(x, y, w, h, true, label, 16).setXboxTarget(mapped));
		}
	}

	private static String mapXboxToken(String raw) {
		if (raw == null || raw.length() == 0) return "";
		String[] parts = raw.split("[+,]");
		StringBuilder out = new StringBuilder();
		for (String p : parts) {
			String t = p.trim().toUpperCase(Locale.US);
			if (t.length() == 0) continue;
			String k = "";
			if (t.equals("A") || t.equals("CROSS") || t.equals("XBOX_A")) k = "A";
			else if (t.equals("B") || t.equals("CIRCLE") || t.equals("XBOX_B")) k = "B";
			else if (t.equals("X") || t.equals("SQUARE") || t.equals("XBOX_X")) k = "X";
			else if (t.equals("Y") || t.equals("TRIANGLE") || t.equals("XBOX_Y")) k = "Y";
			else if (t.equals("LB") || t.equals("L1")) k = "LB";
			else if (t.equals("RB") || t.equals("R1")) k = "RB";
			else if (t.equals("LT") || t.equals("L2")) k = "LT";
			else if (t.equals("RT") || t.equals("R2")) k = "RT";
			else if (t.equals("L3") || t.equals("LS")) k = "L3";
			else if (t.equals("R3") || t.equals("RS")) k = "R3";
			else if (t.equals("BACK") || t.equals("SELECT") || t.equals("SHARE") || t.equals("CREATE")) k = "BACK";
			else if (t.equals("START") || t.equals("OPTIONS")) k = "START";
			else if (t.equals("GUIDE") || t.equals("PS") || t.equals("HOME")) k = "GUIDE";
			else if (t.equals("UP") || t.equals("DPAD_UP")) k = "DPAD_UP";
			else if (t.equals("DOWN") || t.equals("DPAD_DOWN")) k = "DPAD_DOWN";
			else if (t.equals("LEFT") || t.equals("DPAD_LEFT")) k = "DPAD_LEFT";
			else if (t.equals("RIGHT") || t.equals("DPAD_RIGHT")) k = "DPAD_RIGHT";
			if (k.length() > 0) {
				if (out.length() > 0) out.append('+');
				out.append(k);
			}
		}
		return out.toString();
	}

	private static String attr(XmlPullParser p, String... names) {
		for (String n : names) {
			String v = p.getAttributeValue(null, n);
			if (v != null && v.trim().length() > 0) return v.trim();
		}
		return "";
	}

	private static float parseFloat(String s, float def) {
		if (s == null || s.length() == 0) return def;
		try { return Float.parseFloat(s); } catch (Exception e) { return def; }
	}

	private static float normSize(float v, float lo, float hi) {
		return clamp(v, lo, hi);
	}

	private static float clamp(float v, float lo, float hi) {
		return Math.max(lo, Math.min(hi, v));
	}

	private static byte[] readAll(InputStream in) throws IOException {
		ByteArrayOutputStream bos = new ByteArrayOutputStream();
		byte[] buf = new byte[4096];
		int r;
		while ((r = in.read(buf)) != -1) {
			bos.write(buf, 0, r);
		}
		return bos.toByteArray();
	}
}
