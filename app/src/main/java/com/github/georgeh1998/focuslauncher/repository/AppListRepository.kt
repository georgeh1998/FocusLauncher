package com.github.georgeh1998.focuslauncher.repository

import android.content.Context
import android.content.Intent
import com.github.georgeh1998.focuslauncher.model.AppInfo

class AppListRepository constructor(private val context: Context) {

    // A temporary list of allowed package names.
    // In the future, this will be replaced by a user-configurable list.
    private val allowedApps = listOf(
        "com.google.android.apps.messaging",
        "com.google.android.dialer",
        "com.google.android.contacts",
        "com.google.android.apps.photos",
        "com.google.android.gm",
        "com.google.android.calendar",
        "com.android.chrome"
    )

    /**
     * Retrieves a list of allowed applications that can be launched.
     *
     * @return A list of [AppInfo] objects representing the allowed applications,
     *         sorted alphabetically by app name.
     */
    fun getInstalledApps(): List<AppInfo> {
        val packageManager = context.packageManager
        val intent = Intent(Intent.ACTION_MAIN, null).apply {
            addCategory(Intent.CATEGORY_LAUNCHER)
        }
        val resolveInfoList = packageManager.queryIntentActivities(intent, 0)
        val apps = resolveInfoList
            .filter { allowedApps.contains(it.activityInfo.packageName) }
            .map { resolveInfo ->
                AppInfo(
                    appName = resolveInfo.loadLabel(packageManager).toString(),
                    packageName = resolveInfo.activityInfo.packageName,
                    icon = resolveInfo.loadIcon(packageManager)
                )
            }
        return apps.sortedBy { it.appName }
    }
}
