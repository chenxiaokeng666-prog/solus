package dev.solus.core

import kotlinx.serialization.Serializable
import kotlinx.serialization.json.Json

@Serializable
data class FileRef(val name: String = "", val mime: String = "", val url: String = "")

@Serializable
data class Approval(val id: String, val summary: String = "", val risk: String = "")

/**
 * One event from GET /v1/events (docs/APP_INTERFACE.md).
 * type: reply, react, file, approval, progress, proactive, turn_start, turn_end, tool_call, stop, paused.
 * tool_call carries name (the tool) and ok (whether it worked); turn_start/turn_end bracket one owner turn.
 */
@Serializable
data class AgentEvent(
    val seq: Long,
    val type: String,
    val text: String? = null,
    val emoji: String? = null,
    val file: FileRef? = null,
    val approval: Approval? = null,
    val name: String? = null,
    val ok: Boolean? = null,
)

/** Feeds an SSE stream line by line; returns an event when a blank line ends one. Comments and other fields are ignored. */
class SseReader {
    private val data = StringBuilder()
    private val json = Json { ignoreUnknownKeys = true }

    fun feed(line: String): AgentEvent? {
        if (line.isEmpty()) {
            if (data.isEmpty()) return null
            val text = data.toString()
            data.clear()
            return try { json.decodeFromString(AgentEvent.serializer(), text) } catch (e: Exception) { null }
        }
        if (line.startsWith("data:")) {
            if (data.isNotEmpty()) data.append('\n')
            data.append(line.removePrefix("data:").removePrefix(" "))
        }
        return null
    }
}
