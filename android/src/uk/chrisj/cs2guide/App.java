package uk.chrisj.cs2guide;

import android.app.Application;
import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.job.JobInfo;
import android.app.job.JobScheduler;
import android.content.ComponentName;
import android.content.Intent;
import android.content.SharedPreferences;
import android.net.ConnectivityManager;
import android.net.Network;
import android.net.NetworkCapabilities;
import android.net.NetworkRequest;
import android.text.format.Formatter;
import android.util.Log;
import java.io.File;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;
import java.util.TreeSet;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.FutureTask;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.locks.ReentrantLock;
import java.util.function.Consumer;
import org.json.JSONException;
import org.json.JSONObject;

/** What the window and the downloads share: what is kept, when to fetch, and the notifications. */
public final class App extends Application {
    static final int SAVING = 1; // the notification of a download, and the other of how one ended
    static final int TOLD = 2;
    private static final int LOOK = 1; // the jobs: for a new build of the site now and then, and to go on with a download
    private static final int REST = 2;
    private static final String CHANNEL = "saving";
    private static final String BUILD = "/build.txt"; // offline.mjs: the digest of the list
    private static final long SPARE = 500_000_000; // bytes left free, near what Android calls a full device
    private static final long LITTLE = 30_000_000; // bytes fetched with no more ado while the app is open
    private static final int PATIENCE = 60_000; // ms
    private static final long PAUSE = 5_000; // ms
    private static final long EVERY = 12 * 60 * 60_000L; // ms between looks with the app closed
    private static final long NOTED = 1_000; // ms between saying how far it is
    private static final int PAGE_PATIENCE = 1_200; // ms, as in sw.js

    private final ExecutorService aside = Executors.newCachedThreadPool();
    private final ReentrantLock updating = new ReentrantLock(); // taken before `running`
    private final ReentrantLock running = new ReentrantLock();
    private volatile boolean shown; // that the app is on the screen
    private FutureTask<Kept> reading;
    private File root;
    private SharedPreferences notes;
    private volatile Halt halt = new Halt();
    private volatile String build = ""; // the site's, as it was last heard
    private volatile String end = ""; // how the last download went, for the page to say
    private long done;
    private long total;
    private long said;

    @Override
    public void onCreate() {
        super.onCreate();
        notes = getSharedPreferences("notes", MODE_PRIVATE);
        root = new File(getNoBackupFilesDir(), "site");
        root.mkdirs();
        reading = new FutureTask<>(() -> new Kept(root));
        aside.execute(reading);
        NotificationChannel channel = new NotificationChannel(CHANNEL, "Saving maps", NotificationManager.IMPORTANCE_LOW);
        channel.setShowBadge(false);
        notifications().createNotificationChannel(channel);
    }

    Kept kept() {
        try {
            return reading.get();
        } catch (Exception broken) {
            throw new IllegalStateException(broken);
        }
    }

    // --- the page --------------------------------------------------------------

    /** Hears which build the site has, before the page is opened. Without an answer soon, what is here is shown. */
    void ready() {
        Network network = connectivity().getActiveNetwork();
        Halt mine = new Halt();
        Future<String> asked = network == null ? null : aside.submit(() -> hear(new Site(PATIENCE, network::openConnection), mine));
        try {
            if (asked != null) {
                asked.get(PAGE_PATIENCE, TimeUnit.MILLISECONDS);
                return;
            }
        } catch (ExecutionException | InterruptedException | TimeoutException none) {
            aside.execute(mine::now); // which may itself wait for the connection
        }
        kept().alone();
    }

    private String hear(Site site, Halt halt) throws IOException {
        String heard = new String(site.get(BUILD, halt), StandardCharsets.UTF_8).trim();
        if (!heard.equals(notes.getString("build", ""))) {
            kept().take(site.get(Keeper.LIST, halt));
            notes.edit().putString("build", heard).apply();
        }
        build = heard;
        return heard;
    }

    /** Whether the site has another build than the page that is open. */
    boolean newer() {
        String open = build;
        ready();
        return !open.isEmpty() && !open.equals(build);
    }

    /** The colour of the bars, which the page says. */
    int color() {
        return notes.getInt("color", 0);
    }

    void color(int color) {
        notes.edit().putInt("color", color).apply();
    }

    // --- keeping ---------------------------------------------------------------

    /** The maps that were asked for. */
    private Set<String> wanted() {
        return new TreeSet<>(notes.getStringSet("maps", Set.of()));
    }

    private void wanted(Set<String> maps) {
        notes.edit().putStringSet("maps", new HashSet<>(maps)).apply();
    }

    void want(Set<String> maps) {
        Set<String> all = wanted();
        all.addAll(maps);
        wanted(all);
        notes.edit().remove("told").apply();
        later();
    }

    void drop(Set<String> maps) {
        Set<String> all = wanted();
        all.removeAll(maps);
        wanted(all);
        aside.execute(() -> {
            stop();
            running.lock();
            try {
                kept().drop(maps);
            } finally {
                running.unlock();
            }
            if (!all.isEmpty()) later();
        });
    }

    /** For the page to show: each group's bytes here and in all, and what is going on. */
    String state() {
        try {
            JSONObject groups = new JSONObject();
            for (Map.Entry<String, long[]> one : kept().sizes().entrySet()) {
                groups.put(one.getKey(), new org.json.JSONArray(one.getValue()));
            }
            JSONObject out = new JSONObject().put("groups", groups).put("wanted", new org.json.JSONArray(wanted()))
                    .put("busy", running.isLocked()).put("end", end).put("free", Math.max(0, root.getUsableSpace() - SPARE));
            synchronized (this) {
                return out.put("done", done).put("total", total).toString();
            }
        } catch (JSONException never) {
            throw new IllegalStateException(never);
        }
    }

    /** The page is open, and has drawn its map: now is the time to fetch what is new. */
    void sync() {
        aside.execute(() -> {
            if (jobs().getPendingJob(LOOK) == null) {
                jobs().schedule(job(LOOK).setPeriodic(EVERY).setRequiresBatteryNotLow(true).build());
            }
            if (running.isLocked()) return; // it is being seen to
            Network network = connectivity().getActiveNetwork();
            if (free(network) && run(network, LITTLE, false) == Keeper.End.MORE && shown) later();
        });
    }

    /** Goes on with it whether or not the app is open. It has to be asked while it is. */
    private void later() {
        try {
            startForegroundService(new Intent(this, Work.class));
        } catch (RuntimeException closed) { // the app was closed meanwhile
            rest();
        }
    }

    /** Goes on once there is Wi-Fi, also after the device was restarted. */
    void rest() {
        jobs().schedule(job(REST).build());
    }

    private JobInfo.Builder job(int id) {
        NetworkRequest wifi = new NetworkRequest.Builder()
                .addTransportType(NetworkCapabilities.TRANSPORT_WIFI)
                .addCapability(NetworkCapabilities.NET_CAPABILITY_INTERNET)
                .addCapability(NetworkCapabilities.NET_CAPABILITY_VALIDATED)
                .addCapability(NetworkCapabilities.NET_CAPABILITY_NOT_METERED)
                .removeCapability(NetworkCapabilities.NET_CAPABILITY_NOT_VPN)
                .build();
        return new JobInfo.Builder(id, new ComponentName(this, Rest.class)).setRequiredNetwork(wifi).setPersisted(true);
    }

    /** Whether this network is Wi-Fi, or a cable, that nobody pays for by the byte. */
    private boolean free(Network network) {
        NetworkCapabilities can = network == null ? null : connectivity().getNetworkCapabilities(network);
        return can != null
                && !can.hasTransport(NetworkCapabilities.TRANSPORT_CELLULAR)
                && can.hasCapability(NetworkCapabilities.NET_CAPABILITY_NOT_METERED);
    }

    Keeper.End run(boolean noticed) {
        return run(connectivity().getActiveNetwork(), Long.MAX_VALUE, noticed);
    }

    /** Fetches by this network, unless that is being done already, which is null. `noticed` is that the
     * notification says how far it is. */
    private Keeper.End run(Network network, long most, boolean noticed) {
        if (!running.tryLock()) return null;
        try {
            end = "";
            Halt mine = halt = new Halt();
            Keeper.End came = new Keeper(kept(), root, SPARE, PAUSE)
                    .run(wanted(), most, site(network), mine, (done, total) -> far(done, total, noticed && !mine.halted()));
            end = came.name();
            return came;
        } finally {
            running.unlock();
        }
    }

    /** The site, by that network and no other, so that nothing goes over mobile data when Wi-Fi is lost. */
    private Site site(Network network) {
        return new Site(PATIENCE, url -> {
            if (!free(network)) throw new Site.NoWifi();
            return network.openConnection(url);
        });
    }

    void stop() {
        halt.now();
    }

    /** Somebody has had enough of it: what has come stays, and no more is fetched of the maps that are not whole. */
    void quit() {
        aside.execute(() -> {
            Map<String, long[]> sizes = kept().sizes();
            Set<String> all = wanted();
            all.removeIf(map -> sizes.containsKey(map) && sizes.get(map)[0] < sizes.get(map)[1]);
            wanted(all);
            stop();
        });
    }

    // --- a later version of the app --------------------------------------------

    void shown(boolean shown) {
        this.shown = shown;
    }

    boolean shown() {
        return shown;
    }

    /** Fetches that version and installs it. Only ever as somebody has asked for it, and while they look: Android may
     * put its own questions over whatever else is on the screen. `ask` is given one of them, and `came` whether it did
     * not fail. It is told nothing if it is installed, which ends this process. */
    void install(int version, Consumer<Intent> ask, Consumer<Boolean> came) {
        new Thread(() -> {
            boolean well = false;
            updating.lock();
            try {
                Update later = new Update(this);
                Network network = connectivity().getActiveNetwork();
                if (network == null) return;
                String file = Built.MEDIA + "app/cs2-guide-" + version + ".apk";
                if (!later.take(new Site(PATIENCE, network::openConnection).get(file, new Halt()))) return;
                stop();
                running.lock();
                try {
                    Intent question = later.install(this::shown);
                    if (question != null) ask.accept(question);
                    well = true;
                } finally {
                    running.unlock();
                }
            } catch (IOException | RuntimeException refused) { // Android throws either
                Log.w("cs2guide", refused);
            } finally {
                updating.unlock();
                came.accept(well);
            }
        }, "install").start();
    }

    /** This is the later one. A download that was under way goes on. */
    void updated() {
        new Update(this).drop();
        if (!wanted().isEmpty()) rest();
    }

    // --- notifications ---------------------------------------------------------

    private void far(long done, long total, boolean noticed) {
        synchronized (this) {
            this.done = done;
            this.total = total;
            long now = System.currentTimeMillis();
            if (Math.abs(now - said) < NOTED) return;
            said = now;
        }
        if (noticed) notifications().notify(SAVING, progress());
    }

    synchronized Notification progress() {
        boolean known = total > 0 && running.isLocked();
        String far = known ? Formatter.formatShortFileSize(this, done) + " of " + Formatter.formatShortFileSize(this, total) : "Starting…";
        return notification("Saving maps", far)
                .setOngoing(true)
                .setOnlyAlertOnce(true)
                .setForegroundServiceBehavior(Notification.FOREGROUND_SERVICE_IMMEDIATE)
                .setProgress(1000, known ? (int) (1000 * done / total) : 0, !known)
                .build();
    }

    /** How it ended, to somebody who may not have the app open. A full device is said once. */
    void say(Keeper.End end) {
        if (shown || end != Keeper.End.FULL && end != Keeper.End.KEPT) return;
        if (end == Keeper.End.FULL) {
            if (notes.getBoolean("told", false)) return;
            notes.edit().putBoolean("told", true).apply();
        }
        Notification.Builder saying = end == Keeper.End.FULL
                ? notification("There is no room for the maps", "Free some space, then open CS2 Guide to go on.")
                : notification("The maps are saved", "They work with no connection now.");
        notifications().notify(TOLD, saying.setAutoCancel(true).build());
    }

    private Notification.Builder notification(String title, String text) {
        Intent open = new Intent(this, Shell.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
        return new Notification.Builder(this, CHANNEL)
                .setSmallIcon(R.drawable.small)
                .setContentTitle(title)
                .setContentText(text)
                .setContentIntent(PendingIntent.getActivity(this, 0, open, PendingIntent.FLAG_IMMUTABLE));
    }

    NotificationManager notifications() {
        return getSystemService(NotificationManager.class);
    }

    private JobScheduler jobs() {
        return getSystemService(JobScheduler.class);
    }

    private ConnectivityManager connectivity() {
        return getSystemService(ConnectivityManager.class);
    }
}
