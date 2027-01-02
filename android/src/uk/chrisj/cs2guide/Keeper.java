package uk.chrisj.cs2guide;

import java.io.File;
import java.io.IOException;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.Iterator;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicLong;
import java.util.concurrent.atomic.AtomicReference;
import java.util.function.BiConsumer;

/** Brings what is kept in step with the site: what every visit needs, and the maps that were asked for. */
final class Keeper {
    enum End { KEPT, MORE, WIFI, OFFLINE, FULL, HALTED }

    private static final class NoRoom extends IOException {}

    static final String LIST = "/offline.txt"; // offline.mjs writes it
    private static final int AT_ONCE = 8; // most files are small, so it is the waiting for each that takes the time
    private static final int TRIES = 5; // in a row, with no file finished in between
    private static final int MISSES = 16; // files that may fail before the connection is to blame, and not they

    private final Kept kept;
    private final File root;
    private final long spare; // bytes to leave free on the device, which works badly without
    private final long pause; // ms before the second try, and twice that before the next

    Keeper(Kept kept, File root, long spare, long pause) {
        this.kept = kept;
        this.root = root;
        this.spare = spare;
        this.pause = pause;
    }

    /** `most` is how many bytes to fetch: with more to do it fetches none and ends in MORE. `far` is told
     * how many bytes are here, and of how many. */
    End run(Set<String> groups, long most, Site site, Halt halt, BiConsumer<Long, Long> far) {
        for (int failed = 0; ; ) {
            AtomicInteger finished = new AtomicInteger();
            try {
                return pass(groups, most, site, halt, far, finished);
            } catch (Site.NoWifi none) {
                return halt.halted() ? End.HALTED : End.WIFI;
            } catch (NoRoom full) {
                return halt.halted() ? End.HALTED : End.FULL;
            } catch (IOException lost) {
                if (halt.halted()) return End.HALTED;
                failed = finished.get() > 0 ? 1 : failed + 1;
                if (failed >= TRIES) return End.OFFLINE;
            }
            try {
                halt.rest(pause << (failed - 1));
            } catch (InterruptedException stop) {
                return End.HALTED;
            }
            if (halt.halted()) return End.HALTED;
        }
    }

    private End pass(Set<String> groups, long most, Site site, Halt halt, BiConsumer<Long, Long> far, AtomicInteger finished) throws IOException {
        kept.take(site.get(LIST, halt));
        Map<String, Kept.Item> files = new HashMap<>(); // two paths may have the same one
        for (Kept.Item item : kept.items()) {
            if (item.group().equals(Kept.PAGE) || groups.contains(item.group())) files.putIfAbsent(item.sum(), item);
        }
        // The page first, then map by map, and of each the pictures before the larger clips.
        List<Kept.Item> owed = files.values().stream()
                .filter(item -> !kept.holds(item))
                .sorted(Comparator.comparing((Kept.Item item) -> !item.group().equals(Kept.PAGE))
                        .thenComparing(Kept.Item::group).thenComparing(item -> item.type().startsWith("video"))
                        .thenComparing(Kept.Item::path))
                .toList();
        long all = files.values().stream().mapToLong(Kept.Item::bytes).sum();
        long missing = owed.stream().mapToLong(Kept.Item::bytes).sum();
        if (missing > most) return End.MORE;
        if (root.getUsableSpace() < spare + missing) throw new NoRoom(); // rather than after an hour
        AtomicLong here = new AtomicLong(all - missing);
        far.accept(here.get(), all);
        Iterator<Kept.Item> line = owed.iterator();
        AtomicReference<IOException> broken = new AtomicReference<>();
        AtomicReference<IOException> missed = new AtomicReference<>(); // for the next pass, which has a newer list
        AtomicInteger misses = new AtomicInteger();
        List<Thread> hands = new ArrayList<>();
        for (int i = 0; i < Math.min(AT_ONCE, owed.size()); i++) {
            Thread hand = new Thread(() -> {
                try {
                    while (broken.get() == null) {
                        Kept.Item item;
                        synchronized (line) {
                            if (!line.hasNext()) return;
                            item = line.next();
                        }
                        if (root.getUsableSpace() < spare + item.bytes()) throw new NoRoom();
                        try {
                            site.fetch(item, kept.part(item), halt, came -> far.accept(here.addAndGet(came), all));
                            kept.add(item);
                            finished.incrementAndGet();
                        } catch (Site.NoWifi | Halt.Halted end) {
                            throw end;
                        } catch (IOException lost) {
                            if (halt.halted() || misses.incrementAndGet() > MISSES) throw lost;
                            missed.set(lost);
                        }
                    }
                } catch (IOException lost) {
                    broken.compareAndSet(null, lost);
                }
            }, "fetch");
            hand.start();
            hands.add(hand);
        }
        for (Thread hand : hands) {
            try {
                hand.join();
            } catch (InterruptedException stop) {
                halt.now();
                throw new IOException(stop);
            }
        }
        if (broken.get() != null) throw broken.get();
        if (missed.get() != null) throw missed.get();
        kept.settle();
        return End.KEPT;
    }
}
