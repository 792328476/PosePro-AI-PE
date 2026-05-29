package com.example.poseonnxdemo.data

import com.example.poseonnxdemo.util.SessionLogger

class TrainingUploadClient {

    fun uploadTrainingSession(request: TrainingSessionUploadRequest): Boolean {
        // Reserved server upload hook. Replace this method body with Retrofit/OkHttp
        // when the training data service endpoint is ready.
        SessionLogger.append(
            TAG,
            "upload placeholder student=${request.studentName} class=${request.studentClass} " +
                "course=${request.courseId} results=${request.actionResults.size}"
        )
        return true
    }

    companion object {
        private const val TAG = "TrainingUploadClient"
    }
}
