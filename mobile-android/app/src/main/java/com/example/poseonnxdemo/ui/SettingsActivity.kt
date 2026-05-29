package com.example.poseonnxdemo.ui

import android.os.Bundle
import android.widget.Button
import android.widget.ImageButton
import android.widget.TextView
import androidx.appcompat.app.AlertDialog
import androidx.appcompat.app.AppCompatActivity
import androidx.appcompat.widget.SwitchCompat
import com.example.poseonnxdemo.R
import com.example.poseonnxdemo.data.UserPreferences

/**
 * 应用设置页面
 */
class SettingsActivity : AppCompatActivity() {

    private lateinit var switchVibration: SwitchCompat
    private lateinit var switchSound: SwitchCompat
    private lateinit var tvTrainingCount: TextView

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_settings)

        initViews()
        loadSettings()
        setupListeners()
    }

    private fun initViews() {
        switchVibration = findViewById(R.id.switchVibration)
        switchSound = findViewById(R.id.switchSound)
        tvTrainingCount = findViewById(R.id.tvTrainingCount)

        findViewById<ImageButton>(R.id.btnBack).setOnClickListener {
            finish()
        }
    }

    private fun loadSettings() {
        // 加载当前设置
        switchVibration.isChecked = UserPreferences.isVibrationEnabled(this)
        switchSound.isChecked = UserPreferences.isSoundEnabled(this)

        // 显示训练次数
        val count = UserPreferences.getTotalTrainingCount(this)
        tvTrainingCount.text = count.toString()
    }

    private fun setupListeners() {
        // 震动开关
        switchVibration.setOnCheckedChangeListener { _, isChecked ->
            UserPreferences.setVibrationEnabled(this, isChecked)
        }

        // 音效开关
        switchSound.setOnCheckedChangeListener { _, isChecked ->
            UserPreferences.setSoundEnabled(this, isChecked)
        }

        // 清除数据按钮
        findViewById<Button>(R.id.btnClearData).setOnClickListener {
            showClearDataDialog()
        }
    }

    private fun showClearDataDialog() {
        AlertDialog.Builder(this)
            .setTitle("清除数据")
            .setMessage("确定要清除所有训练数据吗？此操作不可恢复。")
            .setPositiveButton("确定") { _, _ ->
                // 清除训练次数（重置为0）
                getSharedPreferences("pose_onnx_demo_prefs", MODE_PRIVATE)
                    .edit()
                    .putInt("total_training_count", 0)
                    .apply()

                // 刷新显示
                tvTrainingCount.text = "0"

                android.widget.Toast.makeText(
                    this,
                    "训练数据已清除",
                    android.widget.Toast.LENGTH_SHORT
                ).show()
            }
            .setNegativeButton("取消", null)
            .show()
    }
}
