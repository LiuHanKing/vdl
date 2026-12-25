package com.vdl.mobile

import android.app.Activity
import android.content.ActivityNotFoundException
import android.content.Intent
import android.net.Uri
import android.os.Environment
import android.os.Handler
import android.os.Looper
import android.provider.DocumentsContract
import android.util.Log
import androidx.core.content.FileProvider
import java.io.File
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit

/**
 * Android 侧的文件系统交互桥接，供 Python 通过 Chaquopy 调用。
 *
 * 背景：桌面版的「打开目录 / 选择目录」依赖 xdg-open、zenity 等外部程序，
 * Android 上不存在这些命令，且 Chaquopy 的 subprocess 无法启动外部程序，
 * 因此必须用 Android 原生 Intent 实现同样的能力。
 *
 * 线程模型：Python 的 HTTP 处理线程是同步阻塞的，而目录选择器必须异步返回，
 * 所以用 CountDownLatch 把后台线程与主线程的对话框结果对接起来，
 * 保证 Python 侧看到的是一个普通的同步调用。
 *
 * 安全要点：
 * 1. 打开目录只发出系统浏览 Intent，不申请额外权限。
 * 2. 选择目录走 SAF（ACTION_OPEN_DOCUMENT_TREE），遵守分区存储规范。
 * 3. 返回的路径会校验在公共存储根目录之下，拒绝异常结果。
 */
object FileBridge {

    private const val TAG = "VDL"
    private const val REQ_PICK_DIR = 1001

    private val main = Handler(Looper.getMainLooper())

    @Volatile
    private var activity: Activity? = null

    @Volatile
    private var latch: CountDownLatch? = null

    @Volatile
    private var pickedPath: String? = null

    @JvmStatic
    fun attach(a: Activity) {
        activity = a
    }

    @JvmStatic
    fun detach(a: Activity) {
        if (activity === a) activity = null
    }

    /**
     * 用系统默认程序打开具体文件（视频/音频）。
     *
     * Android 7 起禁止用 file:// 共享文件（FileUriExposedException），
     * 必须经 FileProvider 转成 content:// 并临时授权，所以这里走 FileProvider。
     * 返回是否成功发出 Intent。
     */
    @JvmStatic
    fun openFile(path: String): Boolean {
        val ctx = activity ?: return false
        val f = File(path)
        if (!f.isFile) {
            Log.w(TAG, "文件不存在: $path")
            return false
        }
        val mime = mimeOf(f)
        val uri = try {
            FileProvider.getUriForFile(ctx, "${ctx.packageName}.fileprovider", f)
        } catch (e: Exception) {
            Log.w(TAG, "FileProvider 取 URI 失败", e)
            return false
        }
        val view = Intent(Intent.ACTION_VIEW).apply {
            setDataAndType(uri, mime)
            addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
            addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        }
        return try {
            ctx.startActivity(view)
            true
        } catch (e: ActivityNotFoundException) {
            Log.w(TAG, "没有可播放该文件的应用")
            false
        } catch (e: Exception) {
            Log.w(TAG, "打开文件失败", e)
            false
        }
    }

    /** 按扩展名推断 MIME，让系统能选对播放器。 */
    private fun mimeOf(f: File): String {
        return when (f.extension.lowercase()) {
            "mp4", "m4v" -> "video/mp4"
            "mkv" -> "video/x-matroska"
            "webm" -> "video/webm"
            "avi" -> "video/x-msvideo"
            "flv" -> "video/x-flv"
            "ts" -> "video/mp2t"
            "mov" -> "video/quicktime"
            "mp3" -> "audio/mpeg"
            "m4a" -> "audio/mp4"
            "aac" -> "audio/aac"
            "flac" -> "audio/flac"
            "wav" -> "audio/x-wav"
            "opus" -> "audio/opus"
            "ogg" -> "audio/ogg"
            else -> "*/*"
        }
    }

    /** 打开系统文件管理器并定位到指定目录。成功返回 true，失败返回 false。可在任意线程调用。 */
    @JvmStatic
    fun openFolder(path: String): Boolean {
        val ctx = activity ?: return false
        val dir = File(path)
        if (!dir.exists()) {
            dir.mkdirs()
        }
        // 优先用 externalstorage 的 document URI 直接落到目标目录，
        // 这样用户点开就能看到下载的文件，而不是停在存储根目录。
        val docUri = docUriForPath(dir)
        if (docUri != null) {
            // 显式指定系统「文件」应用，避免弹出应用选择框。
            // 其他 App（如浏览器）也注册了该 Intent，不指定会触发 ResolverActivity。
            val candidates = listOf(
                "com.google.android.documentsui",
                "com.android.documentsui"
            )
            for (pkg in candidates) {
                val view = Intent(Intent.ACTION_VIEW).apply {
                    setDataAndType(docUri, DocumentsContract.Document.MIME_TYPE_DIR)
                    setPackage(pkg)
                    addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
                }
                try {
                    ctx.startActivity(view)
                    return true
                } catch (e: ActivityNotFoundException) {
                    // 该机型没有这个包，继续尝试下一个
                } catch (e: Exception) {
                    Log.w(TAG, "打开系统文件应用失败: $pkg", e)
                }
            }
            // 没有系统文件应用时退回不指定包的方式
            val view = Intent(Intent.ACTION_VIEW).apply {
                setDataAndType(docUri, DocumentsContract.Document.MIME_TYPE_DIR)
                addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
            }
            try {
                ctx.startActivity(view)
                return true
            } catch (e: Exception) {
                Log.w(TAG, "无法用目标目录打开文件管理器", e)
            }
        }
        // 退回系统「文件」应用的根浏览界面（Android 10+ 通用）
        val browse = Intent(Intent.ACTION_VIEW).apply {
            setDataAndType(
                Uri.parse("content://com.android.externalstorage.documents/root/primary"),
                DocumentsContract.Document.MIME_TYPE_DIR
            )
            addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        }
        try {
            ctx.startActivity(browse)
            return true
        } catch (e: Exception) {
            Log.w(TAG, "系统文件浏览界面不可用", e)
        }
        return try {
            ctx.startActivity(Intent(android.provider.Settings.ACTION_INTERNAL_STORAGE_SETTINGS))
            true
        } catch (e: Exception) {
            Log.w(TAG, "无法打开存储设置页", e)
            false
        }
    }

    /** 把公共存储下的真实路径转成 externalstorage 的 document URI，不在其下则返回 null。 */
    private fun docUriForPath(dir: File): Uri? {
        val root = Environment.getExternalStorageDirectory().absolutePath
        val abs = dir.absolutePath
        if (abs != root && !abs.startsWith("$root/")) return null
        val rel = if (abs == root) "" else abs.substring(root.length + 1)
        val docId = if (rel.isEmpty()) "primary:" else "primary:$rel"
        val encoded = Uri.encode(docId, "/:")
        return Uri.parse(
            "content://com.android.externalstorage.documents/document/$encoded"
        )
    }

    /**
     * 弹出系统目录选择器并同步等待结果。**必须在非主线程调用**。
     * 返回选中的真实路径，取消或超时返回 null。
     */
    @JvmStatic
    fun pickFolderBlocking(timeoutSeconds: Long = 120): String? {
        val ctx = activity ?: return null
        if (Looper.myLooper() == Looper.getMainLooper()) {
            Log.w(TAG, "pickFolderBlocking 不能在主线程调用")
            return null
        }
        val l = CountDownLatch(1)
        latch = l
        pickedPath = null
        main.post {
            try {
                val intent = Intent(Intent.ACTION_OPEN_DOCUMENT_TREE).apply {
                    addFlags(
                        Intent.FLAG_GRANT_READ_URI_PERMISSION or
                            Intent.FLAG_GRANT_WRITE_URI_PERMISSION or
                            Intent.FLAG_GRANT_PERSISTABLE_URI_PERMISSION
                    )
                }
                ctx.startActivityForResult(intent, REQ_PICK_DIR)
            } catch (e: Exception) {
                Log.w(TAG, "无法打开目录选择器", e)
                l.countDown()
            }
        }
        val done = l.await(timeoutSeconds, TimeUnit.SECONDS)
        latch = null
        if (!done) {
            Log.w(TAG, "目录选择超时")
            return null
        }
        return pickedPath
    }

    /** 由 MainActivity 在 onActivityResult 中转发。 */
    @JvmStatic
    fun handleActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        if (requestCode != REQ_PICK_DIR) return
        if (resultCode == Activity.RESULT_OK && data?.data != null) {
            pickedPath = resolveTreePath(data.data!!)
        } else {
            pickedPath = null
        }
        latch?.countDown()
    }

    /** 把 SAF 返回的 tree URI 转成真实文件路径。 */
    private fun resolveTreePath(uri: Uri): String? {
        val docId = try {
            DocumentsContract.getTreeDocumentId(uri)
        } catch (e: Exception) {
            Log.w(TAG, "无法解析目录 URI", e)
            return null
        }
        val parts = docId.split(":", limit = 2)
        if (parts.size != 2) return null
        val volume = parts[0]
        val rel = parts[1]
        val root = when (volume) {
            "primary" -> Environment.getExternalStorageDirectory().absolutePath
            "home" -> Environment.getExternalStoragePublicDirectory(
                Environment.DIRECTORY_DOWNLOADS
            ).absolutePath
            else -> "/storage/$volume"
        }
        val full = if (rel.isEmpty()) root else "$root/$rel"
        val allowedRoot = Environment.getExternalStorageDirectory().absolutePath
        val ok = full == allowedRoot || full.startsWith("$allowedRoot/")
        return if (ok) full else null
    }
}