package com.example.poseonnxdemo

import android.app.Activity
import android.os.Bundle

class RunnerGameActivity : Activity() {
    private lateinit var gameView: RunnerGameView

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        gameView = RunnerGameView(this)
        setContentView(gameView)
    }

    override fun onPause() {
        super.onPause()
        gameView.pause()
    }
}
