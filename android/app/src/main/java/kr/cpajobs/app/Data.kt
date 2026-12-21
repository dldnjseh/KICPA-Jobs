package kr.cpajobs.app

import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.Json
import java.net.HttpURLConnection
import java.net.URL

/** 웹사이트와 같은 api/jobs.json 형식 */
@Serializable
data class JobsResponse(
    val updated_at: String? = null,
    val count: Int = 0,
    val sources: Map<String, String> = emptyMap(),
    val jobs: List<Job> = emptyList(),
)

@Serializable
data class Job(
    val id: String,
    val title: String,
    val company: String,
    val industry: String = "",
    val location: String = "",
    val career: String = "",
    val employment: String = "",
    val deadline: String? = null,
    val posted_at: String? = null,
    val first_seen: String = "",
    val links: List<JobLink> = emptyList(),
)

@Serializable
data class JobLink(val source: String, val url: String)

object JobsApi {
    private val json = Json { ignoreUnknownKeys = true }

    suspend fun fetch(baseUrl: String = BuildConfig.API_BASE_URL): JobsResponse = withContext(Dispatchers.IO) {
        val url = URL(baseUrl.trimEnd('/') + "/api/jobs.json?t=" + System.currentTimeMillis())
        val conn = (url.openConnection() as HttpURLConnection).apply {
            connectTimeout = 15_000
            readTimeout = 20_000
            setRequestProperty("Accept", "application/json")
        }
        try {
            if (conn.responseCode != 200) error("서버 응답 ${conn.responseCode}")
            val body = conn.inputStream.bufferedReader(Charsets.UTF_8).use { it.readText() }
            json.decodeFromString(JobsResponse.serializer(), body)
        } finally {
            conn.disconnect()
        }
    }
}
