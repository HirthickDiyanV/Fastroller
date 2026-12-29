/*  This file is part of Fastroller. */

package uk.digitalsquid.droidpad;

import java.io.File;
import java.io.FileNotFoundException;

import android.content.ContentProvider;
import android.content.ContentValues;
import android.database.Cursor;
import android.database.MatrixCursor;
import android.net.Uri;
import android.os.ParcelFileDescriptor;
import android.provider.OpenableColumns;

/**
 * Minimal zero-dependency ContentProvider to share the downloaded update APK
 * with Android's package installer on Android 7.0 - 15 (avoids FileUriExposedException).
 * Serves ONLY getCacheDir()/updates/Fastroller-update.apk read-only.
 */
public class UpdateFileProvider extends ContentProvider {

    public static final String FILE_NAME = "Fastroller-update.apk";

    public static Uri getUpdateUri(android.content.Context ctx) {
        return Uri.parse("content://" + ctx.getPackageName() + ".updates/" + FILE_NAME);
    }

    public static File getUpdateFile(android.content.Context ctx) {
        File dir = new File(ctx.getCacheDir(), "updates");
        if (!dir.exists()) {
            dir.mkdirs();
        }
        return new File(dir, FILE_NAME);
    }

    @Override
    public boolean onCreate() {
        return true;
    }

    @Override
    public ParcelFileDescriptor openFile(Uri uri, String mode) throws FileNotFoundException {
        if (uri == null || !("/" + FILE_NAME).equals(uri.getPath())) {
            throw new FileNotFoundException("Not found: " + uri);
        }
        File f = getUpdateFile(getContext());
        if (!f.exists() || !f.isFile()) {
            throw new FileNotFoundException("Update APK missing");
        }
        return ParcelFileDescriptor.open(f, ParcelFileDescriptor.MODE_READ_ONLY);
    }

    @Override
    public String getType(Uri uri) {
        return "application/vnd.android.package-archive";
    }

    @Override
    public Cursor query(Uri uri, String[] projection, String selection, String[] selectionArgs, String sortOrder) {
        if (uri == null || !("/" + FILE_NAME).equals(uri.getPath())) {
            return null;
        }
        File f = getUpdateFile(getContext());
        String[] cols = (projection != null && projection.length > 0)
                ? projection
                : new String[] { OpenableColumns.DISPLAY_NAME, OpenableColumns.SIZE };
        Object[] row = new Object[cols.length];
        for (int i = 0; i < cols.length; i++) {
            if (OpenableColumns.DISPLAY_NAME.equals(cols[i])) {
                row[i] = FILE_NAME;
            } else if (OpenableColumns.SIZE.equals(cols[i])) {
                row[i] = f.exists() ? Long.valueOf(f.length()) : Long.valueOf(0L);
            }
        }
        MatrixCursor mc = new MatrixCursor(cols, 1);
        mc.addRow(row);
        return mc;
    }

    @Override
    public Uri insert(Uri uri, ContentValues values) {
        return null;
    }

    @Override
    public int delete(Uri uri, String selection, String[] selectionArgs) {
        return 0;
    }

    @Override
    public int update(Uri uri, ContentValues values, String selection, String[] selectionArgs) {
        return 0;
    }
}
