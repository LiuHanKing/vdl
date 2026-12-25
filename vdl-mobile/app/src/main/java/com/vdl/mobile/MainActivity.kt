package com.vdl.mobile

import android.annotation.SuppressLint
import android.content.Intent
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.os.Environment
import android.provider.Settings
import android.util.Log
import android.webkit.WebResourceRequest
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.TextView
import android.widget.Toast
import androidx.activity.OnBackPressedCallback
import androidx.appcompat.app.AppCompatActivity
import androidx.appcompat.app.AlertDialog
import android.widget.FrameLayout

/**
 * 主界面：展示本地服务提供的页面。
 *
 * 生命周期与内存要点：
 * 1. Python 服务由 PyServer 单例管理，与 Activity 解耦，旋转/重建不打断下载。
 * 2. WebView 在 onDestroy 时先从父容器移除再 destroy，并清空引用，避免内存泄漏。
 * 3. 网络与 Python 调用全部在后台线程，主线程只做 UI。
 * 4. 返回键有明确行为：能后退就后退，不能则提示退出。
 */
class MainActivity : AppCompatActivity() {

    private var web: WebView? = null
    private var root: FrameLayout? = null
    private var statusView: TextView? = null
    private var loaded = false

    @SuppressLint("SetJavaScriptEnabled")
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        val container = FrameLayout(this)
        root = container
        val status = TextView(this).apply {
            text = "正在启动下载引擎…"
            setTextColor(0xFF8B93A7.toInt())
            textSize = 14f
            gravity = android.view.Gravity.CENTER
        }
        statusView = status
        container.addView(status)
        setContentView(container)

        web = WebView(this).apply {
            settings.apply {
                javaScriptEnabled = true
                domStorageEnabled = true
                useWideViewPort = true
                loadWithOverviewMode = true
                allowFileAccess = false
                allowContentAccess = false
            }
            webViewClient = object : WebViewClient() {
                override fun shouldOverrideUrlLoading(
                    view: WebView?,
                    request: WebResourceRequest?
                ): Boolean {
                    val url = request?.url?.toString() ?: return false
                    // 只允许本地页面在 WebView 内打开，其余跳系统浏览器
                    return if (url.startsWith("http://127.0.0.1:")) {
                        false
                    } else {
                        try {
                            startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(url)))
                        } catch (e: Exception) {
                            Log.w("VDL", "无法打开外部链接", e)
                        }
                        true
                    }
                }
            }
        }

        setupBackHandling()
        ensureStoragePermission()
        FileBridge.attach(this)
        startEngine()
    }

    @Deprecated("兼容旧版 onActivityResult 回调")
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        FileBridge.handleActivityResult(requestCode, resultCode, data)
    }

    private fun setupBackHandling() {
        onBackPressedDispatcher.addCallback(this, object : OnBackPressedCallback(true) {
            override fun handleOnBackPressed() {
                val w = web
                if (w != null && w.canGoBack()) {
                    w.goBack()
                } else {
                    AlertDialog.Builder(this@MainActivity)
                        .setTitle("退出")
                        .setMessage("正在下载的任务会中断，确定退出吗？")
                        .setNegativeButton("继续使用", null)
                        .setPositiveButton("退出") { _, _ -> finish() }
                        .show()
                }
            }
        })
    }

    /** Android 11+ 需要「所有文件访问权限」才能写入公共 Download 目录。 */
    private fun ensureStoragePermission() {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.R) return
        if (Environment.isExternalStorageManager()) return
        try {
            val intent = Intent(Settings.ACTION_MANAGE_APP_ALL_FILES_ACCESS_PERMISSION).apply {
                data = Uri.parse("package:$packageName")
            }
            startActivity(intent)
        } catch (e: Exception) {
            Log.w("VDL", "无法打开文件权限设置页", e)
            Toast.makeText(this, "请在系统设置里允许本应用访问文件", Toast.LENGTH_LONG).show()
        }
    }

    private fun startEngine() {
        val app = application as VdlApp
        if (!app.pythonReady) {
            statusView?.text = "Python 运行时初始化失败，无法启动下载引擎"
            Log.e("VDL", "Python 运行时不可用")
            return
        }
        PyServer.ensureStarted(
            this,
            onReady = { url -> showPage(url) },
            onError = { t ->
                statusView?.text = "启动失败：${t.message}"
                Log.e("VDL", "Python 引擎启动失败", t)
            }
        )
    }

    private fun showPage(url: String) {
        if (loaded) return
        val w = web ?: return
        loaded = true
        root?.removeView(statusView)
        statusView = null
        root?.addView(w)
        w.loadUrl(url)
    }

    override fun onDestroy() {
        FileBridge.detach(this)
        val w = web
        if (w != null) {
            root?.removeView(w)
            w.stopLoading()
            w.webViewClient = WebViewClient()
            w.destroy()
        }
        web = null
        root = null
        statusView = null
        super.onDestroy()
    }
}