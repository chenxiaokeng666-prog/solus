package dev.solus.app.i18n

import androidx.annotation.StringRes
import dev.solus.app.SolusApp

/** String lookup used by the copied Mika components. */
fun tr(@StringRes id: Int, vararg args: Any?): String = SolusApp.instance.getString(id, *args)
