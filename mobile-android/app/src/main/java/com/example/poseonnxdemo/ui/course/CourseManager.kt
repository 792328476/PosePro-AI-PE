package com.example.poseonnxdemo.ui.course

import android.content.Context
import android.util.Log
import org.json.JSONArray
import org.json.JSONObject

private const val TAG = "CourseManager"
private const val MANIFEST_FILE = "course_manifest.json"
private const val CONFIG_FILE = "course_config.json"

class CourseManager(
    private val context: Context,
    private val coursePackagePath: String
) {

    private val manifest: CourseManifest
    private val config: CourseConfig
    private val trainingUnits: List<CourseTrainingUnit>

    init {
        Log.d(TAG, "Initializing CourseManager for path: $coursePackagePath")

        // 检查课程包路径是否存在
        val availableCourses = try {
            context.assets.list("courses")?.toList() ?: emptyList()
        } catch (e: Exception) {
            Log.e(TAG, "Failed to list courses", e)
            emptyList()
        }

        Log.d(TAG, "Available courses in assets/courses: $availableCourses")

        if (!availableCourses.contains(coursePackagePath)) {
            Log.w(TAG, "Course not found: $coursePackagePath")
            Log.w(TAG, "Available courses: $availableCourses")

            // 尝试使用简单的路径作为后备
            if (coursePackagePath.startsWith("courses/")) {
                val simplePath = coursePackagePath.substring(8) // 移除 "courses/" 前缀
                Log.d(TAG, "Trying simple path: $simplePath")
            }
        }

        manifest = loadManifest()
        config = loadConfig()
        trainingUnits = buildTrainingUnits()

        Log.d(TAG, "CourseManager initialized successfully")
    }

    fun getTotalActions(): Int = trainingUnits.size

    fun getCurrentAction(index: Int): CourseActionData {
        val safeIndex = index.coerceIn(0, trainingUnits.lastIndex)
        val unit = trainingUnits[safeIndex]
        val action = unit.action
        val requirement = unit.requirement

        val fullCoachVideoPath = action.coachVideoFile?.let { "$coursePackagePath/$it" }

        Log.d(TAG, "getCurrentAction($index): name=${action.name}")
        Log.d(TAG, "  manifest.coachVideoFile=${action.coachVideoFile}")
        Log.d(TAG, "  coursePackagePath=$coursePackagePath")
        Log.d(TAG, "  fullCoachVideoPath=$fullCoachVideoPath")
        Log.d(TAG, "  hasCoachVideo=${action.coachVideoFile != null}")

        return CourseActionData(
            index = action.index,
            name = action.name,
            coachVideoFile = fullCoachVideoPath,
            hasCoachVideo = action.coachVideoFile != null,
            jsonFile = "$coursePackagePath/${action.jsonFile}",
            requirement = requirement,
            setIndex = unit.setIndex,
            totalSets = unit.totalSets,
            actionOrder = unit.actionOrder
        )
    }

    fun getRequirement(index: Int): CourseRequirement {
        val safeIndex = index.coerceIn(0, trainingUnits.lastIndex)
        return trainingUnits[safeIndex].requirement
    }

    fun shouldPlayCoachVideo(index: Int): Boolean {
        val safeIndex = index.coerceIn(0, trainingUnits.lastIndex)
        return trainingUnits[safeIndex].setIndex == 1
    }

    private fun loadManifest(): CourseManifest {
        val manifestPath = "$coursePackagePath/$MANIFEST_FILE"
        Log.d(TAG, "Loading manifest from: $manifestPath")

        try {
            val json = readAsset(manifestPath)
            Log.d(TAG, "Manifest JSON loaded, length: ${json.length}")

            val root = JSONObject(json)
            val actionsJson = root.getJSONArray("actions")
            Log.d(TAG, "Found ${actionsJson.length()} actions in manifest")

            val actions = mutableListOf<CourseActionManifest>()
            for (i in 0 until actionsJson.length()) {
                val obj = actionsJson.getJSONObject(i)
                val order = obj.optInt("order", i + 1)
                val index = if (obj.has("index")) {
                    obj.optInt("index")
                } else {
                    order - 1
                }
                actions += CourseActionManifest(
                    index = index,
                    order = order,
                    id = obj.optString("id"),
                    name = obj.optString("action_name", obj.optString("name")),
                    coachVideoFile = obj.optNullableString("coach_video_file"),
                    hasCoachVideo = obj.optBoolean("has_coach_video", false),
                    jsonFile = obj.optString("json_file", ""),
                    targetCount = obj.optNullableInt("target_count"),
                    durationSeconds = obj.optNullableInt("duration_seconds"),
                    restSeconds = obj.optInt("rest_seconds", 0),
                    sets = obj.optInt("sets", 1)
                )
                Log.d(TAG, "Action ${i}: ${actions.last().name}")
            }

            val sortedActions = actions.sortedWith(compareBy<CourseActionManifest> { it.order }.thenBy { it.index })
            val manifest = CourseManifest(
                courseId = root.optString("course_id"),
                courseName = root.optString("course_name"),
                exportFormat = root.optString("export_format"),
                formatVersion = root.optString("format_version"),
                totalActions = sortedActions.size,
                actions = sortedActions
            )

            Log.d(TAG, "Manifest loaded successfully: ${manifest.courseName} (${manifest.totalActions} actions)")
            return manifest
        } catch (e: Exception) {
            Log.e(TAG, "Failed to load manifest from $manifestPath", e)
            throw RuntimeException("Failed to load course manifest: ${e.message}", e)
        }
    }

    private fun loadConfig(): CourseConfig {
        val json = try {
            readAsset("$coursePackagePath/$CONFIG_FILE")
        } catch (e: Exception) {
            Log.w(TAG, "No course_config.json, deriving requirements from manifest")
            return deriveConfigFromManifest()
        }
        val root = JSONObject(json)
        val requirementsJson = root.optJSONArray("requirements") ?: JSONArray()
        val requirements = mutableListOf<CourseRequirement>()
        for (i in 0 until requirementsJson.length()) {
            val obj = requirementsJson.getJSONObject(i)
            val mode = when (obj.optString("completion_mode", "COUNT").uppercase()) {
                "TIME" -> CompletionMode.TIME
                "HYBRID" -> CompletionMode.HYBRID
                else -> CompletionMode.COUNT
            }
            requirements += CourseRequirement(
                actionIndex = obj.optInt("action_index", i),
                actionName = obj.optString("action_name"),
                targetCount = if (obj.isNull("target_count")) null else obj.optInt("target_count"),
                durationSeconds = if (obj.isNull("duration_seconds")) null else obj.optInt("duration_seconds"),
                completionMode = mode,
                restSeconds = obj.optInt("rest_seconds", 0)
            )
        }
        return CourseConfig(
            courseId = root.optString("course_id"),
            courseName = root.optString("course_name"),
            totalActions = requirements.size,
            requirements = requirements
        )
    }

    private fun deriveConfigFromManifest(): CourseConfig {
        val requirements = manifest.actions.map { action ->
            CourseRequirement(
                actionIndex = action.index,
                actionName = action.name,
                targetCount = action.targetCount,
                durationSeconds = action.durationSeconds,
                completionMode = if (action.durationSeconds != null) CompletionMode.HYBRID else CompletionMode.COUNT,
                restSeconds = action.restSeconds
            )
        }
        return CourseConfig(
            courseId = manifest.courseId,
            courseName = manifest.courseName,
            totalActions = requirements.size,
            requirements = requirements
        )
    }

    private fun buildTrainingUnits(): List<CourseTrainingUnit> {
        return manifest.actions.flatMapIndexed { actionOrder, action ->
            val sets = action.sets.coerceAtLeast(1)
            val requirement = config.requirements.getOrNull(actionOrder)
                ?: CourseRequirement(
                    actionIndex = action.index,
                    actionName = action.name,
                    targetCount = action.targetCount,
                    durationSeconds = action.durationSeconds,
                    completionMode = if (action.durationSeconds != null) CompletionMode.HYBRID else CompletionMode.COUNT,
                    restSeconds = action.restSeconds
                )
            (1..sets).map { setIndex ->
                CourseTrainingUnit(
                    action = action,
                    requirement = requirement,
                    setIndex = setIndex,
                    totalSets = sets,
                    actionOrder = actionOrder + 1
                )
            }
        }
    }

    private fun readAsset(path: String): String {
        Log.d(TAG, "=== ATTEMPTING TO READ ASSET: $path ===")

        try {
            // 首先列出所有根目录文件
            val allRootFiles = context.assets.list("")?.toList() ?: emptyList()
            Log.d(TAG, "All root assets: $allRootFiles")

            // 检查 courses 目录
            val coursesFiles = context.assets.list("courses")?.toList() ?: emptyList()
            Log.d(TAG, "Courses directory contents: $coursesFiles")

            // 检查课程目录
            if (coursesFiles.contains(coursePackagePath)) {
                Log.d(TAG, "Course directory found: $coursePackagePath")

                // 列出课程目录内容
                val courseDirContents = context.assets.list(coursePackagePath)?.toList() ?: emptyList()
                Log.d(TAG, "Course directory contents: $courseDirContents")

                // 检查目标文件
                if (courseDirContents.contains("course_manifest.json")) {
                    Log.d(TAG, "course_manifest.json found in course directory")
                } else {
                    Log.e(TAG, "course_manifest.json NOT found in course directory")
                    Log.e(TAG, "Available files: $courseDirContents")
                }
            } else {
                Log.e(TAG, "Course directory NOT found: $coursePackagePath")
                Log.e(TAG, "Available courses: $coursesFiles")
            }

        } catch (e: Exception) {
            Log.e(TAG, "Failed to list assets", e)
        }

        Log.d(TAG, "=== ACTUALLY READING FILE NOW ===")
        return try {
            context.assets.open(path).use { input ->
                input.bufferedReader().use { it.readText() }
            }
        } catch (e: Exception) {
            Log.e(TAG, "Failed to open asset: $path", e)
            throw e
        }
    }
}

data class CourseManifest(
    val courseId: String,
    val courseName: String,
    val exportFormat: String,
    val formatVersion: String,
    val totalActions: Int,
    val actions: List<CourseActionManifest>
)

data class CourseActionManifest(
    val index: Int,
    val order: Int,
    val id: String,
    val name: String,
    val coachVideoFile: String?,
    val hasCoachVideo: Boolean,
    val jsonFile: String,
    val targetCount: Int?,
    val durationSeconds: Int?,
    val restSeconds: Int,
    val sets: Int
)

data class CourseConfig(
    val courseId: String,
    val courseName: String,
    val totalActions: Int,
    val requirements: List<CourseRequirement>
)

data class CourseRequirement(
    val actionIndex: Int,
    val actionName: String,
    val targetCount: Int?,
    val durationSeconds: Int?,
    val completionMode: CompletionMode,
    val restSeconds: Int
)

data class CourseActionData(
    val index: Int,
    val name: String,
    val coachVideoFile: String?,
    val hasCoachVideo: Boolean,
    val jsonFile: String,
    val requirement: CourseRequirement,
    val setIndex: Int,
    val totalSets: Int,
    val actionOrder: Int
)

private data class CourseTrainingUnit(
    val action: CourseActionManifest,
    val requirement: CourseRequirement,
    val setIndex: Int,
    val totalSets: Int,
    val actionOrder: Int
)

enum class CompletionMode {
    COUNT,
    TIME,
    HYBRID
}

data class CourseProgress(
    val completedActions: MutableSet<Int> = mutableSetOf(),
    val actionScores: MutableMap<Int, Int> = mutableMapOf()
)

private fun JSONObject.optNullableString(name: String): String? {
    if (!has(name) || isNull(name)) return null
    return optString(name).takeIf { it.isNotBlank() && it != "null" }
}

private fun JSONObject.optNullableInt(name: String): Int? {
    if (!has(name) || isNull(name)) return null
    return optInt(name)
}
