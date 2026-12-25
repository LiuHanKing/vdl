package com.vdl.mobile

import android.content.Context
import android.os.Handler
import android.os.Looper
import com.chaquo.python.PyObject
import com.chaquo.python.Python
import java.io.File
import java.util.concurrent.Executors
import java.util.concurrent.atomic.AtomicBoolean

/**
 * Python 引擎的全局单例管理者。
 *
 * 设计要点：
 * 1. 服务只在进程内启动一次，与 Activity 生命周期解耦，页面重建不会打断下载。
 * 2. 所有 Python 调用都在后台线程执行，绝不阻塞主线程。
 * 3. Python 运行在本进程内，进程结束线程随之结束，不会留下孤儿进程。
 */
object PyServer {

    private const val DEFAULT_DOWNLOAD_DIR = "/storage/emulated/0/Download/vdl"

    private val main = Handler(Looper.getMainLooper())
    private val executor = Executors.newSingleThreadExecutor { r ->
        Thread(r, "vdl-py-server").apply { isDaemon = true }
    }
    private val starting = AtomicBoolean(false)

    @Volatile
    private var pageUrl: String = ""

    @Volatile
    private var lastError: String? = null

    /** 已启动则直接回调地址，否则在后台启动。回调都在主线程。 */
    fun ensureStarted(context: Context, onReady: (String) -> Unit, onError: (Throwable) -> Unit) {
        if (pageUrl.isNotEmpty()) {
            main.post { onReady(pageUrl) }
            return
        }
        if (!starting.compareAndSet(false, true)) {
            return
        }
        val appContext = context.applicationContext
        executor.execute {
            try {
                val url = startBlocking(appContext)
                pageUrl = url
                lastError = null
                main.post { onReady(url) }
            } catch (t: Throwable) {
                lastError = t.message ?: t.toString()
                main.post { onError(t) }
            } finally {
                starting.set(false)
            }
        }
    }

    private fun startBlocking(context: Context): String {
        if (!Python.isStarted()) {
            throw IllegalStateException("Python 运行时尚未初始化")
        }
        val py: PyObject = Python.getInstance().getModule("main")
        val dataDir = context.filesDir.absolutePath
        val downloadDir = File(DEFAULT_DOWNLOAD_DIR).apply { mkdirs() }.absolutePath
        return py.callAttr("start", dataDir, downloadDir, findFfmpeg(context)).toString()
    }

    /**
     * ffmpeg 以 libffmpeg.so 的名字随 APK 打包进 native 库目录。
     * Android 10 起只有该目录下的文件允许被执行，所以必须从这里取路径。
     */
    private fun findFfmpeg(context: Context): String {
        val f = File(context.applicationInfo.nativeLibraryDir, "libffmpeg.so")
        return if (f.isFile) f.absolutePath else ""
    }

    fun currentUrl(): String = pageUrl

    fun error(): String? = lastError

    /** 进程退出前收尾。只应在应用真正结束前调用。 */
    fun shutdown() {
        if (pageUrl.isEmpty()) return
        executor.execute {
            try {
                Python.getInstance().getModule("main").callAttr("stop")
            } catch (_: Throwable) {
            }
            pageUrl = ""
        }
    }
}