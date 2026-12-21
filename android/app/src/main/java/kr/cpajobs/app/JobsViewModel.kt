package kr.cpajobs.app

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import java.time.Duration
import java.time.Instant
import java.time.LocalDate
import java.time.ZoneId
import java.time.temporal.ChronoUnit

data class UiState(
    val loading: Boolean = true,
    val error: String? = null,
    val all: List<Job> = emptyList(),
    val sources: Map<String, String> = emptyMap(),
    val updatedAt: String? = null,
    val query: String = "",
    val selectedSources: Set<String> = emptySet(),
    val newOnly: Boolean = false,
    // 기본: 마감 임박순 (마감일 없는 공고는 맨 뒤)
    val sortKey: SortKey = SortKey.DEADLINE,
    val ascending: Boolean = true,
) {
    val visible: List<Job>
        get() {
            val q = query.trim().lowercase()
            val filtered = all.filter { j ->
                (selectedSources.isEmpty() || j.links.any { it.source in selectedSources }) &&
                    (!newOnly || j.isNew()) &&
                    (q.isEmpty() || "${j.title} ${j.company} ${j.industry} ${j.location} ${j.career}".lowercase().contains(q))
            }
            val cmp: Comparator<Job> = when (sortKey) {
                SortKey.INDUSTRY -> compareBy { it.industry }
                SortKey.COMPANY -> compareBy { it.company }
                SortKey.TITLE -> compareBy { it.title }
                SortKey.LOCATION -> compareBy { it.location }
                SortKey.CAREER -> compareBy { it.career }
                SortKey.EMPLOYMENT -> compareBy { it.employment }
                SortKey.POSTED -> compareBy { it.posted_at ?: it.first_seen.take(10) }
                // 마감일 없는 공고는 방향과 관계없이 맨 뒤
                SortKey.DEADLINE -> compareBy { it.deadline ?: if (ascending) "9999" else "0000" }
            }
            return filtered.sortedWith(if (ascending) cmp else cmp.reversed())
        }
}

enum class SortKey { INDUSTRY, COMPANY, TITLE, LOCATION, CAREER, EMPLOYMENT, POSTED, DEADLINE }

private val KST: ZoneId = ZoneId.of("Asia/Seoul")

/** 새 공고: 등록일이 오늘·어제(KST)이거나, 등록일을 모르면 처음 수집한 지 48시간 이내 */
fun Job.isNew(): Boolean = runCatching {
    posted_at?.let { ChronoUnit.DAYS.between(LocalDate.parse(it), LocalDate.now(KST)) <= 1 }
        ?: (Duration.between(Instant.parse(first_seen.replace("+00:00", "Z")), Instant.now()).toHours() < 48)
}.getOrDefault(false)

/** "D-3", "오늘 마감" 또는 null */
fun Job.dday(): String? = deadline?.let {
    runCatching {
        val days = ChronoUnit.DAYS.between(LocalDate.now(KST), LocalDate.parse(it))
        when {
            days == 0L -> "오늘 마감"
            days > 0 -> "D-$days"
            else -> null
        }
    }.getOrNull()
}

class JobsViewModel : ViewModel() {
    private val _state = MutableStateFlow(UiState())
    val state: StateFlow<UiState> = _state.asStateFlow()

    init { refresh() }

    fun refresh() {
        _state.update { it.copy(loading = true, error = null) }
        viewModelScope.launch {
            runCatching { JobsApi.fetch() }
                .onSuccess { r ->
                    _state.update {
                        it.copy(loading = false, all = r.jobs, sources = r.sources, updatedAt = r.updated_at)
                    }
                }
                .onFailure { e ->
                    _state.update { it.copy(loading = false, error = "공고를 불러오지 못했습니다 (${e.message})") }
                }
        }
    }

    fun setQuery(q: String) = _state.update { it.copy(query = q) }
    fun toggleSource(s: String) = _state.update {
        it.copy(selectedSources = if (s in it.selectedSources) it.selectedSources - s else it.selectedSources + s)
    }
    fun toggleNewOnly() = _state.update { it.copy(newOnly = !it.newOnly) }
    /** 열 제목을 누르면 그 열로 정렬, 같은 열을 한 번 더 누르면 반대 방향 */
    fun sortBy(key: SortKey) = _state.update {
        if (it.sortKey == key) it.copy(ascending = !it.ascending)
        else it.copy(sortKey = key, ascending = key != SortKey.POSTED)
    }
}
