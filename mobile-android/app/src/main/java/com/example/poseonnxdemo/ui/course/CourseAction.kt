package com.example.poseonnxdemo.ui.course

import androidx.annotation.DrawableRes

/**
 * Declarative description of a course action card in the gesture menu.
 */
data class CourseAction(
    val id: Int,
    val title: String,
    val subtitle: String,
    val actionIndex: Int,
    @DrawableRes val iconRes: Int? = null
)
