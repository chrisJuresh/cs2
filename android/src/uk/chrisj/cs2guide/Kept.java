package uk.chrisj.cs2guide;

import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.StandardCopyOption;
import java.util.Collection;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.regex.Pattern;

/**
 * The site's files on this device, each under the name of its digest, so what a new build of the site did not
 * change is not fetched again. `now` is the site's list for the last build whose own files (group "page") are all
 * here, and `next` a later one that still misses some: those come from the site. sw.js does the same in a browser.
 */
final class Kept {
    /** A file of the site: `group` is "page" for what every visit needs, or the name of a map. */
    record Item(String sum, long bytes, String type, String group, String path) {}

    static final String PAGE = "page";
    private static final Pattern SUM = Pattern.compile("[0-9a-f]{32}|[0-9a-f]{64}"); // MD5 or SHA-256

    private final File root;
    private final File files;
    private final Set<String> here = ConcurrentHashMap.newKeySet();
    private volatile Map<String, Item> now = Map.of();
    private volatile Map<String, Item> next; // null when `now` is the newest

    Kept(File root) {
        this.root = root;
        files = new File(root, "files");
        files.mkdirs();
        now = saved("now");
        Map<String, Item> later = saved("next");
        next = later.isEmpty() ? null : later;
        // One look at the folder, as asking about ten thousand files one by one takes seconds on a slow tablet.
        String[] found = files.list();
        for (String name : found == null ? new String[0] : found) {
            if (SUM.matcher(name).matches()) here.add(name);
            else new File(files, name).delete(); // half of one
        }
        tidy();
    }

    static Map<String, Item> read(byte[] list) throws IOException {
        Map<String, Item> out = new LinkedHashMap<>();
        for (String line : new String(list, StandardCharsets.UTF_8).split("\n")) {
            String[] says = line.split(" ");
            // Nor is the page that a site may answer with for a path it does not have.
            if (says.length < 5 || !SUM.matcher(says[0]).matches() || !says[4].startsWith("/") && !says[4].startsWith(Built.MEDIA)) {
                throw new IOException("not a list");
            }
            try {
                out.put(says[4], new Item(says[0], Long.parseLong(says[1]), says[2], says[3], says[4]));
            } catch (NumberFormatException odd) {
                throw new IOException("not a list", odd);
            }
        }
        return out;
    }

    private Map<String, Item> saved(String name) {
        try {
            return read(Files.readAllBytes(new File(root, name).toPath()));
        } catch (IOException none) {
            return Map.of();
        }
    }

    private void save(String name, byte[] list) throws IOException {
        File part = new File(root, name + ".part");
        try (FileOutputStream out = new FileOutputStream(part)) {
            out.write(list);
            out.getFD().sync();
        }
        Files.move(part.toPath(), new File(root, name).toPath(), StandardCopyOption.ATOMIC_MOVE);
    }

    /** The site has this list now. */
    synchronized void take(byte[] list) throws IOException {
        Map<String, Item> items = read(list);
        if (whole(items)) {
            save("now", list);
            new File(root, "next").delete();
            now = items;
            next = null;
        } else {
            save("next", list);
            next = items;
        }
    }

    /** With no connection what is missing of `next` cannot be had, and half of each would be a broken page. */
    synchronized void alone() {
        if (next == null) return;
        if (whole(next)) now = next;
        next = null;
    }

    private boolean whole(Map<String, Item> items) {
        return !items.isEmpty() && items.values().stream().allMatch(item -> !item.group.equals(PAGE) || here.contains(item.sum));
    }

    /** What the site has, as far as is known here. */
    Collection<Item> items() {
        Map<String, Item> later = next;
        return (later == null ? now : later).values();
    }

    /** What is here for this path, or null for the site to answer. */
    Item at(String path) {
        Map<String, Item> later = next;
        Item item = (later == null ? now : later).get(path);
        if (item == null || !here.contains(item.sum)) return null;
        if (file(item).length() == item.bytes) return item;
        here.remove(item.sum); // the device lost its power before it was written down
        return null;
    }

    boolean holds(Item item) {
        return here.contains(item.sum);
    }

    InputStream open(Item item) throws IOException {
        return new FileInputStream(file(item));
    }

    /** The bytes of it from one to another, both included. */
    InputStream open(Item item, long from, long to) throws IOException {
        return new Part(file(item), from, to);
    }

    /**
     * A part of a file, for a WebView. That takes any answer for the whole file, and goes to the part itself:
     * it asks how much there is, skips to where the part begins, and then reads until there is no more, so
     * past where the part ends. This is there from the start, and lets it think that it went.
     */
    private static final class Part extends InputStream {
        private final FileInputStream in;
        private final long whole;
        private long left;

        Part(File file, long from, long to) throws IOException {
            in = new FileInputStream(file);
            in.getChannel().position(from);
            whole = file.length();
            left = Math.min(to + 1, whole) - from;
        }

        @Override
        public int available() {
            return (int) Math.min(Integer.MAX_VALUE, whole);
        }

        @Override
        public long skip(long bytes) {
            return bytes;
        }

        @Override
        public int read(byte[] into, int at, int most) throws IOException {
            if (left <= 0) return -1;
            int read = in.read(into, at, (int) Math.min(most, left));
            if (read > 0) left -= read;
            return read;
        }

        @Override
        public int read() throws IOException {
            byte[] one = new byte[1];
            return read(one, 0, 1) < 0 ? -1 : one[0] & 0xff;
        }

        @Override
        public void close() throws IOException {
            in.close();
        }
    }

    /** Where to put what comes of it. Two threads never fetch the same one. */
    File part(Item item) {
        return new File(files, item.sum + ".part");
    }

    /** Takes in what `part` has, which is known to be right. */
    void add(Item item) throws IOException {
        Files.move(part(item).toPath(), file(item).toPath(), StandardCopyOption.ATOMIC_MOVE);
        here.add(item.sum);
    }

    /** All of what the page itself is made of has come: the later build is what there is from now on. */
    synchronized void settle() throws IOException {
        File later = new File(root, "next");
        if (next == null || !whole(next)) return;
        Files.move(later.toPath(), new File(root, "now").toPath(), StandardCopyOption.ATOMIC_MOVE);
        now = next;
        next = null;
    }

    /** Lets go of these, but for what another group has too. */
    synchronized void drop(Set<String> groups) {
        Set<String> others = new HashSet<>();
        for (Item item : items()) if (!groups.contains(item.group)) others.add(item.sum);
        for (Item item : items()) if (groups.contains(item.group) && !others.contains(item.sum)) remove(item.sum);
    }

    /** Lets go of what neither list has. Only at the start: a page that is open may be of the build before. */
    private void tidy() {
        if (now.isEmpty() && next == null) return;
        Set<String> wanted = new HashSet<>();
        for (Map<String, Item> list : next == null ? List.of(now) : List.of(now, next)) for (Item item : list.values()) wanted.add(item.sum);
        for (String sum : List.copyOf(here)) if (!wanted.contains(sum)) remove(sum);
    }

    private void remove(String sum) {
        if (here.remove(sum)) new File(files, sum).delete();
    }

    private File file(Item item) {
        return new File(files, item.sum);
    }

    /** Bytes here and bytes in all, for each group. */
    Map<String, long[]> sizes() {
        Map<String, long[]> out = new HashMap<>();
        Set<String> seen = new HashSet<>();
        for (Item item : items()) {
            if (!seen.add(item.group + item.sum)) continue;
            long[] size = out.computeIfAbsent(item.group, group -> new long[2]);
            size[1] += item.bytes;
            if (here.contains(item.sum)) size[0] += item.bytes;
        }
        return out;
    }
}
