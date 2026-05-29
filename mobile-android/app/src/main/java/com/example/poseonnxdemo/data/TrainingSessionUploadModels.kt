package com.example.poseonnxdemo.data

data class TrainingSessionUploadRequest(
    val studentName: String,
    val studentClass: String,
    val courseId: String,
    val startedAtMillis: Long,
    val finishedAtMillis: Long,
    val actionResults: List<TrainingActionResult>
)

data class TrainingActionResult(
    val actionName: String,
    val setIndex: Int,
    val totalSets: Int,
    val count: Int,
    val correctionPassed: Boolean?,
    val feedbackText: String,
    val processedFrames: Int,
    val detectedFrames: Int
)
