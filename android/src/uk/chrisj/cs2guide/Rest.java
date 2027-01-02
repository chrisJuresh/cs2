package uk.chrisj.cs2guide;

import android.app.job.JobParameters;
import android.app.job.JobService;

/** A download that the system starts once there is Wi-Fi, with the app closed: what a new build of the site changed,
 * or the rest of one that was cut short. */
public final class Rest extends JobService {
    @Override
    public boolean onStartJob(JobParameters job) {
        App app = (App) getApplication();
        new Thread(() -> {
            Keeper.End end = app.run(false);
            jobFinished(job, end == Keeper.End.OFFLINE || end == Keeper.End.WIFI);
        }, "rest").start();
        return true;
    }

    @Override
    public boolean onStopJob(JobParameters job) {
        ((App) getApplication()).stop();
        return true;
    }
}
