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

import java.io.BufferedReader;
import java.io.File;
import java.io.FileReader;
import java.io.IOException;
import java.util.ArrayList;
import java.util.List;

import uk.digitalsquid.droidpad.LogTag;
import uk.digitalsquid.droidpad.buttons.Layout;
import uk.digitalsquid.droidpad.buttons.ModeSpec;
import android.content.Context;
import android.os.Environment;
import android.util.Log;
import android.widget.Toast;


/**
 * Scans the given folder for custom layouts then loads them.
 * @author william
 *
 */
public class Scanner implements LogTag {
	
	private final Context context;
	
	public Scanner(Context context) {
		this.context = context;
	}
	
	private List<Layout> jsModes;
	private List<Layout> mouseModes;
	private List<Layout> slideshowModes;
	
		private static boolean sMigratedInternal = false;

	/**
	 * Canonical layout directory — prefers app-specific external files dir so PC ADB
	 * can mirror 100% of phone layouts & folders directly on Android 15 (no root needed!).
	 * Automatically migrates any legacy internal files once, preserving folder structure.
	 */
	public static File getInternalLayoutDir(Context context) {
		File internalDir = new File(context.getFilesDir(), "Custom layouts");
		File extDir = context.getExternalFilesDir("Custom layouts");
		if (extDir != null) {
			if (!extDir.exists()) extDir.mkdirs();
			if (!sMigratedInternal) {
				sMigratedInternal = true;
				try {
					migrateRecursive(internalDir, extDir);
				} catch (Exception e) {
					Log.w(TAG, "Layout migration warning", e);
				}
			}
			return extDir;
		}
		if (!internalDir.exists()) internalDir.mkdirs();
		return internalDir;
	}

	private static void migrateRecursive(File srcDir, File dstDir) {
		if (srcDir == null || !srcDir.exists() || !srcDir.isDirectory()) return;
		File[] children = srcDir.listFiles();
		if (children == null) return;
		for (File src : children) {
			File dst = new File(dstDir, src.getName());
			if (src.isDirectory()) {
				if (!dst.exists()) dst.mkdirs();
				migrateRecursive(src, dst);
				// Remove empty migrated directory
				String[] rem = src.list();
				if (rem != null && rem.length == 0) {
					src.delete();
				}
				continue;
			}
			if (!src.isFile()) continue;
			boolean needCopy = !dst.exists() || src.lastModified() > dst.lastModified() + 2000L;
			if (needCopy) {
				try {
					File parent = dst.getParentFile();
					if (parent != null && !parent.exists()) parent.mkdirs();
					java.io.FileInputStream in = new java.io.FileInputStream(src);
					java.io.FileOutputStream out = new java.io.FileOutputStream(dst);
					byte[] buf = new byte[8192];
					int n;
					while ((n = in.read(buf)) > 0) {
						out.write(buf, 0, n);
					}
					in.close();
					out.flush();
					out.close();
					dst.setLastModified(src.lastModified());
				} catch (Exception e) {
					Log.w(TAG, "Failed migrating layout " + src.getName(), e);
					continue;
				}
			}
			if (dst.exists() && dst.length() == src.length()) {
				src.delete();
			}
		}
	}

	private void scanFolder(File folder) {
		scanFolder(folder, "");
	}

	private final java.util.Set<String> seenLayoutKeys = new java.util.HashSet<String>();

	private void scanFolder(File folder, String folderLabel) {
		if(folder == null) return;
		if(!folder.exists()) folder.mkdirs();
		File[] layouts = folder.listFiles();
		if(layouts == null) return;
		for(File layout : layouts) {
			if(layout.isDirectory()) {
				String subName = folderLabel.length() == 0 ? layout.getName() : (folderLabel + "/" + layout.getName());
				scanFolder(layout, subName);
				continue;
			}
			if(!layout.isFile()) continue;
			String dedupKey = ((folderLabel.length() == 0 ? "" : folderLabel + "/") + layout.getName()).toLowerCase();
			if(seenLayoutKeys.contains(dedupKey)) continue;
			try {
				ModeSpec spec = decodeLayout(layout);
				seenLayoutKeys.add(dedupKey);
				if (spec.getLayout() != null) {
					spec.getLayout().setSourceFilePath(layout.getAbsolutePath());
					if (spec.getLayout().getFolder().length() == 0 && folderLabel.length() > 0) {
						spec.getLayout().setFolder(folderLabel);
					}
				}
				switch(spec.getMode()) {
				case ModeSpec.LAYOUTS_JS:
					jsModes.add(spec.getLayout());
					break;
				case ModeSpec.LAYOUTS_MOUSE:
				case ModeSpec.LAYOUTS_MOUSE_ABS:
					mouseModes.add(spec.getLayout());
					break;
				case ModeSpec.LAYOUTS_SLIDE:
					slideshowModes.add(spec.getLayout());
					break;
				}
			} catch(IOException e) {
				Log.e(TAG, "Failed to parse custom layout " + layout.getName(), e);
			}
		}
	}

	private void scanForLayouts() throws IOException {
		jsModes = new ArrayList<Layout>();
		mouseModes = new ArrayList<Layout>();
		slideshowModes = new ArrayList<Layout>();
		seenLayoutKeys.clear();

		// Always scan internal storage (Android 15 friendly, no permissions needed)
		scanFolder(getInternalLayoutDir(context));

		// Also scan app-specific external files dir (ADB pushable without root or storage permissions!)
		File extFiles = context.getExternalFilesDir("Custom layouts");
		if(extFiles != null) {
			scanFolder(extFiles);
		}

		// Also scan legacy external storage if readable
		if(isExternalStorageReadable()) {
			File sd = Environment.getExternalStorageDirectory();
			scanFolder(new File(sd, String.format("/Android/data/%s/Custom layouts", context.getPackageName())));
		}
	}
	
	static final ModeSpec decodeLayout(File layout) throws IOException {
		BufferedReader reader = new BufferedReader(new FileReader(layout));
		reader.mark(256);
		char[] head = new char[1];
		reader.read(head);
		reader.reset();
		switch(head[0]) {
		case '<': // XML
			return XmlDecoder.decodeLayout(reader);
		case '{': // JSON
			return JsonDecoder.decodeLayout(reader);
		default: // Not sure; try both
			try {
				return XmlDecoder.decodeLayout(reader);
			} catch(IOException e) {
				Log.w(TAG, "File " + layout.getAbsolutePath() + " couldn't be decoded as XML");
			}
			return JsonDecoder.decodeLayout(reader);
		}
	}
	
	private boolean isExternalStorageReadable() {
		String state = Environment.getExternalStorageState();
		if(Environment.MEDIA_MOUNTED.equals(state))
			return true;
		if(Environment.MEDIA_MOUNTED_READ_ONLY.equals(state))
			return true;
		return false;
	}
	
	/**
	 * Rescans the SD card folder
	 * @return <code>true</code> on success
	 */
	public boolean rescan() {
		try {
			scanForLayouts();
			return true;
		} catch (IOException e) {
			Log.w(TAG, "Failed to scan custom layouts", e);
			return false;
		}
	}

	public List<Layout> getJsModes() {
		if(jsModes == null) rescan();
		return jsModes;
	}

	public List<Layout> getMouseModes() {
		if(mouseModes == null) rescan();
		return mouseModes;
	}

	public List<Layout> getSlideshowModes() {
		if(slideshowModes == null) rescan();
		return slideshowModes;
	}
}
