package com.example.poseonnxdemo

import android.content.Context
import android.graphics.*
import android.view.MotionEvent
import android.view.SurfaceHolder
import android.view.SurfaceView
import kotlin.random.Random

class RunnerGameView(context: Context) : SurfaceView(context), Runnable {

    private var gameThread: Thread? = null
    private var isPlaying = false
    private var isGameOver = false
    private var isInitialized = false

    // Paint objects
    private val paint = Paint(Paint.ANTI_ALIAS_FLAG)
    private val textPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        color = Color.WHITE
        textSize = 60f
        textAlign = Paint.Align.LEFT
        setShadowLayer(5f, 2f, 2f, Color.BLACK)
    }

    // Screen dimensions
    private var screenWidth = 0
    private var screenHeight = 0

    // 3D perspective settings
    private val horizonY: Float
        get() = screenHeight * 0.3f

    private val vanishingPointX: Float
        get() = screenWidth / 2f

    // Player position - FIXED in middle of screen
    private val playerZ = 500f  // Fixed distance from camera
    private var playerY = 0f  // Height (for jumping)
    private var playerVelocityY = 0f
    private var isJumping = false
    private val gravity = 1.8f
    private val jumpForce = -28f
    private val playerSize = 120f

    // Road/Track
    private val roadWidth = 500f
    private var roadScroll = 0f

    // Obstacles - spawn far away and move toward player
    private val obstacles = mutableListOf<Obstacle3D>()
    private var obstacleSpawnTimer = 0
    private val obstacleSpawnInterval = 70 // frames
    private val obstacleSpeed = 12f  // How fast obstacles move toward player

    // Score
    private var score = 0
    private var distance = 0f

    // Colors - 神庙逃亡风格
    private val skyColor = Color.rgb(135, 180, 200)
    private val mountainColor = Color.rgb(80, 120, 140)
    private val roadColor = Color.rgb(139, 90, 43)
    private val roadLineColor = Color.rgb(180, 140, 90)
    private val playerColor = Color.rgb(255, 140, 0)
    private val obstacleColor = Color.rgb(101, 67, 33)

    init {
        holder.addCallback(object : SurfaceHolder.Callback {
            override fun surfaceCreated(holder: SurfaceHolder) {}

            override fun surfaceChanged(holder: SurfaceHolder, format: Int, width: Int, height: Int) {
                screenWidth = width
                screenHeight = height
                isInitialized = true
                resume()
            }

            override fun surfaceDestroyed(holder: SurfaceHolder) {
                isInitialized = false
                pause()
            }
        })
    }

    fun resume() {
        if (!isInitialized) return
        if (isPlaying) return
        isPlaying = true
        gameThread = Thread(this)
        gameThread?.start()
    }

    fun pause() {
        isPlaying = false
        try {
            gameThread?.join(500)
        } catch (e: Exception) {
            e.printStackTrace()
        }
        gameThread = null
    }

    override fun run() {
        while (isPlaying) {
            update()
            draw()
            sleep()
        }
    }

    private fun update() {
        if (isGameOver) return
        if (screenWidth == 0 || screenHeight == 0) return

        // Distance increases as obstacles approach
        distance += obstacleSpeed / 10f
        score = (distance / 10f).toInt()

        roadScroll += obstacleSpeed
        if (roadScroll > 100) roadScroll -= 100

        // Jump physics
        if (isJumping) {
            playerVelocityY += gravity
            playerY += playerVelocityY

            if (playerY >= 0) {
                playerY = 0f
                playerVelocityY = 0f
                isJumping = false
            }
        }

        // Spawn obstacles far away
        obstacleSpawnTimer++
        if (obstacleSpawnTimer >= obstacleSpawnInterval) {
            obstacleSpawnTimer = 0
            val height = Random.nextInt(80, 200).toFloat()  // 更大的障碍物
            // Spawn obstacles in the distance
            obstacles.add(Obstacle3D(1500f, height))
        }

        // Update obstacles - they move toward player
        val iterator = obstacles.iterator()
        while (iterator.hasNext()) {
            val obstacle = iterator.next()

            // Obstacles move toward player (from far to near)
            obstacle.z -= obstacleSpeed

            // Remove obstacles that passed behind player
            if (obstacle.z < 100f) {
                iterator.remove()
                continue
            }

            // Collision detection - when obstacle is near player position
            val distanceToPlayer = obstacle.z - playerZ
            if (distanceToPlayer in -80f..80f) {  // 更宽松的碰撞范围
                // Check if player jumped high enough
                if (playerY > -obstacle.height - 30f) {  // 降低跳跃要求
                    isGameOver = true
                }
            }
        }
    }

    private fun draw() {
        if (screenWidth == 0 || screenHeight == 0) return
        if (!holder.surface.isValid) return

        val canvas = holder.lockCanvas() ?: return

        try {
            // Sky gradient
            val skyGradient = LinearGradient(
                0f, 0f, 0f, horizonY,
                Color.rgb(135, 206, 235),
                Color.rgb(180, 220, 240),
                Shader.TileMode.CLAMP
            )
            paint.shader = skyGradient
            canvas.drawRect(0f, 0f, screenWidth.toFloat(), horizonY, paint)
            paint.shader = null

            // Mountains in background
            drawMountains(canvas)

            // Road/Ground with perspective
            drawRoad(canvas)

            // Draw obstacles from far to near (painter's algorithm)
            val sortedObstacles = obstacles.sortedByDescending { it.z }

            // Draw obstacles behind player first
            for (obstacle in sortedObstacles) {
                if (obstacle.z > playerZ) {
                    drawObstacle(canvas, obstacle)
                }
            }

            // Draw player in middle
            drawPlayer(canvas)

            // Draw obstacles in front of player
            for (obstacle in sortedObstacles) {
                if (obstacle.z <= playerZ && obstacle.z > 100f) {
                    drawObstacle(canvas, obstacle)
                }
            }

            // UI
            drawUI(canvas)

            // Game over overlay
            if (isGameOver) {
                paint.color = Color.argb(180, 0, 0, 0)
                canvas.drawRect(0f, 0f, screenWidth.toFloat(), screenHeight.toFloat(), paint)

                textPaint.textSize = 100f
                textPaint.textAlign = Paint.Align.CENTER
                canvas.drawText("游戏结束!", screenWidth / 2f, screenHeight / 2f - 100, textPaint)

                textPaint.textSize = 60f
                canvas.drawText("分数: $score", screenWidth / 2f, screenHeight / 2f, textPaint)

                textPaint.textSize = 50f
                canvas.drawText("点击重新开始", screenWidth / 2f, screenHeight / 2f + 100, textPaint)

                textPaint.textAlign = Paint.Align.LEFT
                textPaint.textSize = 60f
            }
        } finally {
            holder.unlockCanvasAndPost(canvas)
        }
    }

    private fun drawMountains(canvas: Canvas) {
        // Simple mountain silhouettes in background
        paint.color = mountainColor
        val path = Path()

        // Left mountain
        path.moveTo(0f, horizonY)
        path.lineTo(screenWidth * 0.3f, horizonY * 0.5f)
        path.lineTo(screenWidth * 0.5f, horizonY)
        path.close()
        canvas.drawPath(path, paint)

        // Right mountain
        path.reset()
        path.moveTo(screenWidth * 0.5f, horizonY)
        path.lineTo(screenWidth * 0.7f, horizonY * 0.6f)
        path.lineTo(screenWidth.toFloat(), horizonY)
        path.close()
        canvas.drawPath(path, paint)
    }

    private fun drawRoad(canvas: Canvas) {
        // Road/ground plane with perspective
        val roadPath = Path().apply {
            // Road narrows to vanishing point
            val nearLeftX = vanishingPointX - roadWidth / 2
            val nearRightX = vanishingPointX + roadWidth / 2
            val farWidth = roadWidth * 0.3f
            val farLeftX = vanishingPointX - farWidth / 2
            val farRightX = vanishingPointX + farWidth / 2

            moveTo(nearLeftX, screenHeight.toFloat())
            lineTo(farLeftX, horizonY)
            lineTo(farRightX, horizonY)
            lineTo(nearRightX, screenHeight.toFloat())
            close()
        }

        // Road surface
        paint.color = roadColor
        canvas.drawPath(roadPath, paint)

        // Road edges (darker)
        paint.color = Color.rgb(80, 50, 20)
        paint.strokeWidth = 8f
        paint.style = Paint.Style.STROKE
        canvas.drawPath(roadPath, paint)
        paint.style = Paint.Style.FILL

        // Center line with perspective - relative to player position
        paint.color = roadLineColor
        paint.strokeWidth = 6f

        for (i in 0..20) {
            val z = i * 80f - (roadScroll % 80)
            if (z < 0) continue

            val scale = getScale(z)
            val y = getScreenY(z, 0f)
            val lineHeight = 40f * scale

            if (y < horizonY || y > screenHeight) continue

            canvas.drawLine(
                vanishingPointX,
                y,
                vanishingPointX,
                y + lineHeight,
                paint
            )
        }
    }

    private fun drawPlayer(canvas: Canvas) {
        // Player is now at playerZ distance, running forward
        val playerX = vanishingPointX
        val playerScreenY = getScreenY(playerZ, playerY)
        val scale = getScale(playerZ)

        // Shadow
        paint.color = Color.argb(80, 0, 0, 0)
        val shadowWidth = playerSize * scale * 0.8f
        canvas.drawOval(
            playerX - shadowWidth / 2,
            getScreenY(playerZ, 0f) - 10,
            playerX + shadowWidth / 2,
            getScreenY(playerZ, 0f) + 10,
            paint
        )

        // Player body
        paint.color = playerColor
        val bodyRect = RectF(
            playerX - playerSize * scale * 0.4f,
            playerScreenY - playerSize * scale,
            playerX + playerSize * scale * 0.4f,
            playerScreenY
        )
        canvas.drawRoundRect(bodyRect, 20f * scale, 20f * scale, paint)

        // Player head
        paint.color = Color.rgb(255, 220, 180)
        canvas.drawCircle(
            playerX,
            playerScreenY - playerSize * scale - 35 * scale,
            35 * scale,
            paint
        )

        // Eyes
        paint.color = Color.BLACK
        canvas.drawCircle(playerX - 15 * scale, playerScreenY - playerSize * scale - 40 * scale, 6 * scale, paint)
        canvas.drawCircle(playerX + 15 * scale, playerScreenY - playerSize * scale - 40 * scale, 6 * scale, paint)

        // Arms
        paint.color = playerColor
        paint.strokeWidth = 12f * scale
        paint.strokeCap = Paint.Cap.ROUND
        canvas.drawLine(
            playerX - playerSize * scale * 0.4f,
            playerScreenY - playerSize * scale * 0.7f,
            playerX - playerSize * scale * 0.7f,
            playerScreenY - playerSize * scale * 0.5f,
            paint
        )
        canvas.drawLine(
            playerX + playerSize * scale * 0.4f,
            playerScreenY - playerSize * scale * 0.7f,
            playerX + playerSize * scale * 0.7f,
            playerScreenY - playerSize * scale * 0.5f,
            paint
        )
        paint.strokeCap = Paint.Cap.BUTT
    }

    private fun drawObstacle(canvas: Canvas, obstacle: Obstacle3D) {
        if (obstacle.z < 0 || obstacle.z > 2000) return

        val x = vanishingPointX
        val scale = getScale(obstacle.z)
        val width = 150f * scale  // 更宽的障碍物
        val height = obstacle.height * scale

        val y = getScreenY(obstacle.z, 0f)

        // Obstacle shadow
        paint.color = Color.argb(100, 0, 0, 0)
        canvas.drawOval(x - width / 2, y - 15, x + width / 2, y, paint)

        // Obstacle body (stone/rock)
        paint.color = obstacleColor
        val rect = RectF(x - width / 2, y - height, x + width / 2, y)
        canvas.drawRoundRect(rect, 15f * scale, 15f * scale, paint)

        // Highlight
        paint.color = Color.argb(60, 255, 255, 255)
        canvas.drawRoundRect(
            x - width / 2,
            y - height,
            x - width / 2 + width * 0.3f,
            y - height + height * 0.4f,
            15f * scale,
            15f * scale,
            paint
        )

        // Dark edges
        paint.color = Color.argb(80, 0, 0, 0)
        canvas.drawRoundRect(
            x + width / 2 - width * 0.2f,
            y - height,
            x + width / 2,
            y,
            15f * scale,
            15f * scale,
            paint
        )
    }

    private fun drawUI(canvas: Canvas) {
        // Score
        textPaint.textSize = 60f
        textPaint.textAlign = Paint.Align.LEFT
        textPaint.color = Color.WHITE
        canvas.drawText("分数: $score", 40f, 100f, textPaint)

        // Instructions (first 3 seconds)
        if (distance < 30f) {
            textPaint.textSize = 50f
            textPaint.textAlign = Paint.Align.CENTER
            textPaint.color = Color.WHITE
            canvas.drawText("点击屏幕跳跃", screenWidth / 2f, screenHeight - 150f, textPaint)
        }
    }

    private fun getScale(z: Float): Float {
        val perspective = 600f
        return perspective / (perspective + z)
    }

    private fun getScreenY(z: Float, y: Float): Float {
        val scale = getScale(z)
        // Fixed: far objects (small scale) should be near horizon (top)
        // near objects (large scale) should be near bottom
        return horizonY + (screenHeight - horizonY) * scale - y * scale
    }

    private fun sleep() {
        try {
            Thread.sleep(16) // ~60 FPS
        } catch (e: InterruptedException) {
            e.printStackTrace()
        }
    }

    override fun onTouchEvent(event: MotionEvent): Boolean {
        when (event.action) {
            MotionEvent.ACTION_DOWN -> {
                if (isGameOver) {
                    resetGame()
                } else if (!isJumping) {
                    // Jump!
                    isJumping = true
                    playerVelocityY = jumpForce
                }
            }
        }
        return true
    }

    private fun resetGame() {
        isGameOver = false
        score = 0
        distance = 0f
        // playerZ is constant at 500f, no need to reset
        playerY = 0f
        playerVelocityY = 0f
        isJumping = false
        obstacles.clear()
        obstacleSpawnTimer = 0
        roadScroll = 0f
    }

    // Obstacle data class
    private data class Obstacle3D(
        var z: Float,
        val height: Float
    )
}
