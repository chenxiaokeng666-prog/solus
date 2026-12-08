package dev.solus.core

import java.nio.charset.StandardCharsets
import java.security.MessageDigest
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.contentOrNull
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive

/**
 * Line protocol of the phone-control socket (agent to app). One JSON object per line.
 * Request: {"token":"..","id":1,"method":"tap","params":{...}}
 * Reply:   {"id":1,"ok":true,"result":{...}} or {"id":1,"ok":false,"error":".."}
 */
object Wire {
    /** The reply line, and whether the connection must be closed after it. */
    class Outcome(val reply: String, val close: Boolean)

    fun same(a: String, b: String): Boolean =
        MessageDigest.isEqual(a.toByteArray(StandardCharsets.UTF_8), b.toByteArray(StandardCharsets.UTF_8))

    fun handle(line: String, token: String, call: (String, JsonObject) -> JsonObject): Outcome {
        val req: JsonObject = try {
            Json.parseToJsonElement(line).jsonObject
        } catch (e: Exception) {
            return Outcome(fail(JsonNull, "bad request"), false)
        }
        val id: JsonElement = req["id"] ?: JsonNull
        val given = req["token"]?.jsonPrimitive?.contentOrNull ?: ""
        if (token.isEmpty() || !same(given, token)) return Outcome(fail(id, "bad token"), true)
        val method = req["method"]?.jsonPrimitive?.contentOrNull
            ?: return Outcome(fail(id, "missing method"), false)
        val params = (req["params"] as? JsonObject) ?: JsonObject(emptyMap())
        return try {
            val result = call(method, params)
            Outcome(buildJsonObject { put("id", id); put("ok", JsonPrimitive(true)); put("result", result) }.toString(), false)
        } catch (e: Exception) {
            Outcome(fail(id, e.message ?: e.javaClass.simpleName), false)
        }
    }

    private fun fail(id: JsonElement, msg: String): String =
        buildJsonObject { put("id", id); put("ok", JsonPrimitive(false)); put("error", JsonPrimitive(msg)) }.toString()
}
