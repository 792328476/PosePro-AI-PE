package com.example.poseonnxdemo

import android.content.Intent
import android.os.Bundle
import android.widget.Button
import android.widget.CheckBox
import android.widget.EditText
import android.widget.Toast
import androidx.appcompat.app.AppCompatActivity
import com.example.poseonnxdemo.ui.course.CourseCalibrationActivity
import com.example.poseonnxdemo.ui.course.CourseTrainingActivityComplete

class MainActivity : AppCompatActivity() {

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_main)

        val etStudentName = findViewById<EditText>(R.id.etStudentName)
        val etStudentClass = findViewById<EditText>(R.id.etStudentClass)
        val cbCastingMode = findViewById<CheckBox>(R.id.cbCastingMode)

        findViewById<Button>(R.id.btnStartCourse).setOnClickListener {
            val studentName = etStudentName.text.toString().trim()
            val studentClass = etStudentClass.text.toString().trim()
            if (studentName.isBlank() || studentClass.isBlank()) {
                Toast.makeText(this, "请先填写学生姓名和班级", Toast.LENGTH_SHORT).show()
                return@setOnClickListener
            }

            startActivity(
                Intent(this, CourseCalibrationActivity::class.java)
                    .putExtra(CourseTrainingActivityComplete.EXTRA_COURSE_ID, DEFAULT_COURSE_ID)
                    .putExtra(CourseTrainingActivityComplete.EXTRA_ACTION_INDEX, DEFAULT_ACTION_INDEX)
                    .putExtra(CourseTrainingActivityComplete.EXTRA_STUDENT_NAME, studentName)
                    .putExtra(CourseTrainingActivityComplete.EXTRA_STUDENT_CLASS, studentClass)
                    .putExtra(CourseTrainingActivityComplete.EXTRA_CASTING_MODE, cbCastingMode.isChecked)
            )
        }

        findViewById<Button>(R.id.btnOpenCastSettings).setOnClickListener {
            startActivity(Intent("android.settings.CAST_SETTINGS"))
        }

        findViewById<Button>(R.id.btnOpenLogs).setOnClickListener {
            startActivity(Intent(this, LogViewerActivity::class.java))
        }
    }

    companion object {
        private const val DEFAULT_COURSE_ID = "courses/course_20260514043524_1_plan"
        private const val DEFAULT_ACTION_INDEX = 0
    }
}
