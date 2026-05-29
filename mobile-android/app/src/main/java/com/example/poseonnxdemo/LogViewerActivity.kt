package com.example.poseonnxdemo

import android.os.Bundle
import android.widget.Button
import android.widget.ScrollView
import android.widget.TextView
import androidx.activity.enableEdgeToEdge
import androidx.appcompat.app.AppCompatActivity
import androidx.core.view.ViewCompat
import androidx.core.view.WindowInsetsCompat
import com.example.poseonnxdemo.util.SessionLogger

class LogViewerActivity : AppCompatActivity() {

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        setContentView(R.layout.activity_log_viewer)
        ViewCompat.setOnApplyWindowInsetsListener(findViewById(R.id.log_root)) { v, insets ->
            val systemBars = insets.getInsets(WindowInsetsCompat.Type.systemBars())
            v.setPadding(systemBars.left, systemBars.top, systemBars.right, systemBars.bottom)
            insets
        }

        val txtLogs = findViewById<TextView>(R.id.txtLogs)
        val scrollView = findViewById<ScrollView>(R.id.logScroll)
        fun refresh() {
            txtLogs.text = SessionLogger.dump()
            scrollView.post { scrollView.fullScroll(ScrollView.FOCUS_DOWN) }
        }

        findViewById<Button>(R.id.btnRefresh).setOnClickListener { refresh() }
        findViewById<Button>(R.id.btnClear).setOnClickListener {
            SessionLogger.clear()
            refresh()
        }
        refresh()
    }
}
