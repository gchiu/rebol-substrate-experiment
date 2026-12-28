package org.glon.view;

import android.content.ContentProvider;
import android.content.ContentValues;
import android.content.Context;
import android.database.Cursor;
import android.database.MatrixCursor;
import android.net.Uri;
import android.os.ParcelFileDescriptor;
import android.provider.OpenableColumns;

import java.io.File;
import java.io.FileNotFoundException;
import java.io.IOException;

/**
 * Hands one picture to the application the person shares it with: read only,
 * not exported, and only for an address that share() granted.
 */
public final class SharedImage extends ContentProvider {
    static String type(String path) {
        String p = path.toLowerCase(java.util.Locale.ROOT);
        return p.endsWith(".png") ? "image/png" : p.endsWith(".jpg") || p.endsWith(".jpeg") ? "image/jpeg" : null;
    }

    /** The picture's file if path names one below root/view, else null. */
    private static File file(File root, String path) {
        try {
            File top = new File(root, "view").getCanonicalFile(), f = new File(root, path).getCanonicalFile();
            return type(path) != null && f.getPath().startsWith(top.getPath() + File.separator) && f.isFile() ? f : null;
        } catch (IOException e) {
            return null;
        }
    }

    static Uri uri(Context c, File root, String path) {
        return file(root, path) == null ? null
                : new Uri.Builder().scheme("content").authority(c.getPackageName() + ".shared").path(path).build();
    }

    private File named(Uri u) throws FileNotFoundException {
        String p = u.getPath();
        File f = p == null || p.length() < 2 ? null : file(new File(getContext().getFilesDir(), "glon"), p.substring(1));
        if (f == null) throw new FileNotFoundException();
        return f;
    }

    @Override public boolean onCreate() {
        return true;
    }

    @Override public String getType(Uri u) {
        return u.getPath() == null ? null : type(u.getPath());
    }

    @Override public ParcelFileDescriptor openFile(Uri u, String mode) throws FileNotFoundException {
        if (!"r".equals(mode)) throw new FileNotFoundException("read only");
        return ParcelFileDescriptor.open(named(u), ParcelFileDescriptor.MODE_READ_ONLY);
    }

    @Override public Cursor query(Uri u, String[] want, String where, String[] args, String order) {
        MatrixCursor c = new MatrixCursor(new String[] { OpenableColumns.DISPLAY_NAME, OpenableColumns.SIZE });
        try {
            File f = named(u);
            c.addRow(new Object[] { f.getName(), f.length() });
        } catch (FileNotFoundException e) {
            // an empty answer
        }
        return c;
    }

    @Override public Uri insert(Uri u, ContentValues v) {
        throw new UnsupportedOperationException();
    }

    @Override public int delete(Uri u, String where, String[] args) {
        throw new UnsupportedOperationException();
    }

    @Override public int update(Uri u, ContentValues v, String where, String[] args) {
        throw new UnsupportedOperationException();
    }
}
