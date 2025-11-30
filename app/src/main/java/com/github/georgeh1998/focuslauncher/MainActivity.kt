package com.github.georgeh1998.focuslauncher

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Scaffold
import androidx.compose.ui.Modifier
import androidx.lifecycle.viewmodel.compose.viewModel
import com.github.georgeh1998.focuslauncher.ui.maingrid.AppListScreen
import com.github.georgeh1998.focuslauncher.ui.maingrid.ViewModelFactory
import com.github.georgeh1998.focuslauncher.ui.theme.FocusLauncherTheme

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        setContent {
            FocusLauncherTheme {
                Scaffold(modifier = Modifier.fillMaxSize()) { innerPadding ->
                    AppListScreen(
                        modifier = Modifier.padding(innerPadding),
                        viewModel = viewModel(factory = ViewModelFactory(applicationContext))
                    )
                }
            }
        }
    }
}