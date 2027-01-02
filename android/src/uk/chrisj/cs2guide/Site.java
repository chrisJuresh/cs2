package uk.chrisj.cs2guide;

import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.net.URLConnection;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.function.LongConsumer;

/** What the app asks the site and its picture host for itself. */
final class Site {
    /** There is no Wi-Fi to ask by. */
    static final class NoWifi extends IOException {}

    /** Opens a connection by the network that may be used, or throws NoWifi. */
    interface Way {
        URLConnection open(URL url) throws IOException;
    }

    private final Way way;
    private final int patience; // ms for an answer, and between two parts of one

    Site(int patience, Way way) {
        this.patience = patience;
        this.way = way;
    }

    private HttpURLConnection ask(String path) throws IOException {
        HttpURLConnection asked = (HttpURLConnection) way.open(new URL(path.startsWith("/") ? Built.ORIGIN + path : path));
        asked.setInstanceFollowRedirects(false);
        asked.setConnectTimeout(patience);
        asked.setReadTimeout(patience);
        asked.setUseCaches(false);
        return asked;
    }

    /** All of something small. */
    byte[] get(String path, Halt halt) throws IOException {
        HttpURLConnection asked = ask(path);
        halt.add(asked);
        boolean whole = false;
        try {
            if (asked.getResponseCode() != 200) throw new IOException(path + " " + asked.getResponseCode());
            try (InputStream in = asked.getInputStream()) {
                byte[] body = in.readAllBytes();
                whole = true;
                return body;
            }
        } finally {
            halt.remove(asked);
            if (!whole) asked.disconnect();
        }
    }

    /** Writes the file to `part`, tells `came` of each piece, and throws if it is not what the list says. */
    void fetch(Kept.Item item, File part, Halt halt, LongConsumer came) throws IOException {
        HttpURLConnection asked = ask(item.path());
        halt.add(asked);
        long now = 0;
        boolean whole = false;
        try {
            if (asked.getResponseCode() != 200) throw new IOException(item.path() + " " + asked.getResponseCode());
            MessageDigest sum = MessageDigest.getInstance(item.sum().length() == 32 ? "MD5" : "SHA-256");
            try (InputStream in = asked.getInputStream(); FileOutputStream out = new FileOutputStream(part)) {
                byte[] some = new byte[1 << 16];
                for (int read; (read = in.read(some)) >= 0; ) {
                    now += read;
                    if (now > item.bytes()) throw new IOException(item.path() + " is longer than was said");
                    sum.update(some, 0, read);
                    out.write(some, 0, read);
                    came.accept(read);
                    if (halt.halted()) throw new Halt.Halted();
                }
            }
            if (!hex(sum.digest()).equals(item.sum())) throw new IOException(item.path() + " is not what the list says");
            whole = true;
        } catch (NoSuchAlgorithmException never) {
            throw new IllegalStateException(never);
        } finally {
            halt.remove(asked);
            if (!whole) {
                asked.disconnect(); // or it would be read to its end, for the next to use
                part.delete();
                came.accept(-now);
            }
        }
    }

    private static String hex(byte[] bytes) {
        StringBuilder out = new StringBuilder();
        for (byte one : bytes) out.append(Character.forDigit(one >> 4 & 15, 16)).append(Character.forDigit(one & 15, 16));
        return out.toString();
    }
}
