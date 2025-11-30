package com.github.georgeh1998.focuslauncher.ui.maingrid

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.github.georgeh1998.focuslauncher.model.AppInfo
import com.github.georgeh1998.focuslauncher.repository.AppListRepository
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.launch

class MainViewModel constructor(
    private val appListRepository: AppListRepository
) : ViewModel() {

    // Holds the list of installed applications.
    private val _apps = MutableStateFlow<List<AppInfo>>(emptyList())
    val apps: StateFlow<List<AppInfo>> = _apps

    init {
        // Fetches the list of installed apps when the ViewModel is created.
        loadApps()
    }

    /**
     * Loads the list of installed applications from the repository and updates the state.
     */
    private fun loadApps() {
        viewModelScope.launch {
            _apps.value = appListRepository.getInstalledApps()
        }
    }
}
