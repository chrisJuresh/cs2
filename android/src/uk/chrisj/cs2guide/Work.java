package uk.chrisj.cs2guide;

import android.app.Service;
import android.content.Intent;
import android.content.pm.ServiceInfo;
import android.os.IBinder;

/** A download that somebody asked for, which goes on with the app closed and says so in a notification. */
public final class Work extends Service {
    @Override
    public int onStartCommand(Intent intent, int flags, int id) {
        App app = (App) getApplication();
        startForeground(App.SAVING, app.progress(), ServiceInfo.FOREGROUND_SERVICE_TYPE_DATA_SYNC);
        new Thread(() -> {
            // Another that is under way may have begun without the map that was just asked for.
            Keeper.End end = app.run(true);
            for (int i = 0; end == null && i < 20; i++) {
                app.stop();
                try {
                    Thread.sleep(250);
                } catch (InterruptedException stop) {
                    break;
                }
                end = app.run(true);
            }
            if (end == Keeper.End.WIFI || end == Keeper.End.OFFLINE) app.rest();
            if (end != null && stopSelfResult(id)) app.say(end); // false when it was asked for again meanwhile
        }, "work").start();
        return START_NOT_STICKY;
    }

    /** Android 15 allows six hours a day. */
    @Override
    public void onTimeout(int id, int type) {
        App app = (App) getApplication();
        app.stop();
        app.rest();
        stopSelf();
    }

    @Override
    public IBinder onBind(Intent intent) {
        return null;
    }
}
