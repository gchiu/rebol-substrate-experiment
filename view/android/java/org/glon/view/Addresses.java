package org.glon.view;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Context;
import android.content.SharedPreferences;
import android.text.InputType;
import android.view.View;
import android.view.WindowManager;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.TextView;

/**
 * The addresses and keys the person gave for https (GL-ANDROID-NET.md). An
 * application names an entry; it never sees or chooses where the entry leads.
 * Kept in the application's private storage, which is not backed up.
 */
final class Addresses {
    interface Closed {
        void closed(boolean saved);
    }

    private static SharedPreferences store(Context c) {
        return c.getSharedPreferences("https", Context.MODE_PRIVATE);
    }

    static String address(Context c, String name) {
        return store(c).getString(name + ".address", "");
    }

    static String key(Context c, String name) {
        return store(c).getString(name + ".key", "");
    }

    /** An empty address forgets the entry. A new address never keeps the old one's key. */
    private static void save(Context c, String name, String address, String key) {
        SharedPreferences.Editor e = store(c).edit();
        if (address.isEmpty()) e.remove(name + ".address").remove(name + ".key");
        else {
            if (!key.isEmpty()) e.putString(name + ".key", key);
            else if (!address.equals(address(c, name))) e.remove(name + ".key");
            e.putString(name + ".address", address);
        }
        e.apply();
    }

    interface Check {
        String problem(String address);
    }

    static AlertDialog ask(Activity a, String name, String shown, Check check, Closed then) {
        EditText address = new EditText(a), key = new EditText(a);
        TextView wrong = new TextView(a);
        address.setSingleLine();
        address.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_URI);
        address.setHint("https://");
        address.setText(address(a, name));
        key.setSingleLine();
        key.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_PASSWORD);
        key.setHint(key(a, name).isEmpty() ? "Key, if it needs one" : "Key: leave empty to keep it");
        key.setImportantForAutofill(View.IMPORTANT_FOR_AUTOFILL_NO);
        LinearLayout box = new LinearLayout(a);
        box.setOrientation(LinearLayout.VERTICAL);
        int pad = Math.round(20 * a.getResources().getDisplayMetrics().density);
        box.setPadding(pad, pad / 2, pad, 0);
        box.addView(address);
        box.addView(key);
        box.addView(wrong);
        boolean[] saved = { false };
        AlertDialog d = new AlertDialog.Builder(a).setTitle("Address for \"" + shown + "\"").setView(box)
                .setPositiveButton("Save", null).setNegativeButton("Cancel", null).create();
        d.setOnDismissListener(x -> then.closed(saved[0]));
        d.getWindow().addFlags(WindowManager.LayoutParams.FLAG_SECURE);      // no screenshot of a key
        d.show();
        // set here, so that a mistake leaves the question open
        d.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener(v -> {
            String to = address.getText().toString().trim(), k = key.getText().toString().trim();
            String problem = to.isEmpty() ? null : check.problem(to);
            if (problem == null) problem = Fetch.keyProblem(k);
            if (problem != null) {
                wrong.setText(problem);
                return;
            }
            save(a, name, to, k);
            saved[0] = true;
            d.dismiss();
        });
        return d;
    }
}
