package com.github.georgeh1998.focuslauncher.ui.maingrid

import android.content.Context
import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider
import com.github.georgeh1998.focuslauncher.repository.AppListRepository

/**
 * A factory for creating [MainViewModel] instances.
 * This is used to pass the application context to the ViewModel, which is needed by the repository.
 */
class ViewModelFactory(private val context: Context) : ViewModelProvider.Factory {
    override fun <T : ViewModel> create(modelClass: Class<T>): T {
        if (modelClass.isAssignableFrom(MainViewModel::class.java)) {
            @Suppress("UNCHECKED_CAST")
            return MainViewModel(AppListRepository(context.applicationContext)) as T
        }
        throw IllegalArgumentException("Unknown ViewModel class")
    }
}
