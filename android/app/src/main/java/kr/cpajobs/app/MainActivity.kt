package kr.cpajobs.app

import android.content.Intent
import android.net.Uri
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.ExperimentalFoundationApi
import androidx.compose.foundation.ScrollState
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.horizontalScroll
import androidx.compose.material3.*
import androidx.compose.material3.pulltorefresh.PullToRefreshBox
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import java.time.OffsetDateTime
import java.time.ZoneId
import java.time.format.DateTimeFormatter

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        setContent {
            val dark = isSystemInDarkTheme()
            MaterialTheme(
                colorScheme = if (dark) darkColorScheme(primary = Color(0xFF6B9BFF))
                else lightColorScheme(primary = Color(0xFF1F5FD6))
            ) {
                JobsScreen()
            }
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun JobsScreen(vm: JobsViewModel = viewModel()) {
    val s by vm.state.collectAsStateWithLifecycle()
    Scaffold(
        topBar = {
            TopAppBar(title = { Text("회계사 채용공고") })
        }
    ) { pad ->
        Column(Modifier.padding(pad).fillMaxSize()) {
            OutlinedTextField(
                value = s.query,
                onValueChange = vm::setQuery,
                placeholder = { Text("회사명, 제목, 지역 검색") },
                singleLine = true,
                modifier = Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 4.dp),
            )
            Row(
                Modifier.horizontalScroll(rememberScrollState()).padding(horizontal = 12.dp),
                horizontalArrangement = Arrangement.spacedBy(6.dp),
            ) {
                FilterChip(selected = s.newOnly, onClick = vm::toggleNewOnly, label = { Text("새 공고") })
                val used = s.all.flatMap { j -> j.links.map { it.source } }.toSet()
                s.sources.filterKeys { it in used }.forEach { (key, label) ->
                    FilterChip(selected = key in s.selectedSources, onClick = { vm.toggleSource(key) }, label = { Text(label) })
                }
            }
            val visible = s.visible
            Text(
                "${visible.size}건 · 전체 ${s.all.size}건" + (s.updatedAt?.let { " · 업데이트 ${formatTime(it)}" } ?: ""),
                style = MaterialTheme.typography.labelSmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                modifier = Modifier.padding(horizontal = 16.dp, vertical = 4.dp),
            )
            PullToRefreshBox(isRefreshing = s.loading, onRefresh = vm::refresh, modifier = Modifier.fillMaxSize()) {
                when {
                    s.error != null && s.all.isEmpty() -> Message(s.error!!)
                    !s.loading && visible.isEmpty() -> Message("조건에 맞는 공고가 없습니다.")
                    else -> JobsTable(visible, s.sources, s.sortKey, s.ascending, vm::sortBy)
                }
            }
        }
    }
}

@Composable
private fun Message(text: String) {
    // PullToRefreshBox 안에서 당겨서 새로고침이 되도록 스크롤 가능한 영역으로 감쌈
    LazyColumn(Modifier.fillMaxSize(), horizontalAlignment = Alignment.CenterHorizontally) {
        item { Text(text, modifier = Modifier.padding(top = 48.dp), color = MaterialTheme.colorScheme.onSurfaceVariant) }
    }
}

/** 표의 열: 제목, 폭, 정렬 기준. 업종·회사 열은 왼쪽에 고정되고 나머지는 함께 가로로 스크롤됨 */
private data class Col(val title: String, val width: Dp, val sort: SortKey?)

private val INDUSTRY_COL = Col("업종", 64.dp, SortKey.INDUSTRY)
private val COMPANY_COL = Col("회사", 92.dp, SortKey.COMPANY)
private val COLS = listOf(
    Col("공고 제목", 220.dp, SortKey.TITLE),
    Col("D-day", 60.dp, SortKey.DEADLINE),
    Col("마감일", 88.dp, SortKey.DEADLINE),
    Col("지역", 110.dp, SortKey.LOCATION),
    Col("경력", 84.dp, SortKey.CAREER),
    Col("고용형태", 84.dp, SortKey.EMPLOYMENT),
    Col("등록일", 88.dp, SortKey.POSTED),
    Col("출처", 120.dp, null),
)

@OptIn(ExperimentalFoundationApi::class)
@Composable
private fun JobsTable(
    jobs: List<Job>,
    sources: Map<String, String>,
    sortKey: SortKey,
    ascending: Boolean,
    onSort: (SortKey) -> Unit,
) {
    val hScroll = rememberScrollState()
    val line = MaterialTheme.colorScheme.outlineVariant
    LazyColumn(Modifier.fillMaxSize().padding(horizontal = 8.dp)) {
        stickyHeader {
            Column(Modifier.background(MaterialTheme.colorScheme.surfaceContainerHigh)) {
                Row(Modifier.height(IntrinsicSize.Min)) {
                    HeaderCell(INDUSTRY_COL, sortKey, ascending, onSort, firstOfKey = true)
                    VerticalDivider(color = line)
                    HeaderCell(COMPANY_COL, sortKey, ascending, onSort, firstOfKey = true)
                    VerticalDivider(color = line)
                    Row(Modifier.horizontalScroll(hScroll)) {
                        COLS.forEachIndexed { i, c ->
                            // D-day 와 마감일은 같은 기준이라 화살표는 마감일 열에만 표시
                            HeaderCell(c, sortKey, ascending, onSort, firstOfKey = c.title != "D-day")
                            if (i < COLS.lastIndex) VerticalDivider(color = line)
                        }
                    }
                }
                HorizontalDivider(color = line)
            }
        }
        itemsIndexed(jobs, key = { _, j -> j.id }) { i, job ->
            JobRow(job, sources, hScroll, zebra = i % 2 == 1)
            HorizontalDivider(color = line, thickness = 0.5.dp)
        }
    }
}

@Composable
private fun HeaderCell(c: Col, sortKey: SortKey, ascending: Boolean, onSort: (SortKey) -> Unit, firstOfKey: Boolean) {
    val active = c.sort == sortKey && firstOfKey
    Text(
        c.title + if (active) (if (ascending) " ▲" else " ▼") else "",
        style = MaterialTheme.typography.labelMedium,
        fontWeight = FontWeight.SemiBold,
        color = if (active) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.onSurfaceVariant,
        maxLines = 1,
        modifier = Modifier
            .width(c.width)
            .clickable(enabled = c.sort != null) { c.sort?.let(onSort) }
            .padding(horizontal = 8.dp, vertical = 10.dp),
    )
}

@Composable
private fun JobRow(job: Job, sources: Map<String, String>, hScroll: ScrollState, zebra: Boolean) {
    val ctx = LocalContext.current
    fun open(url: String) = ctx.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(url)))
    val line = MaterialTheme.colorScheme.outlineVariant
    val bg = if (zebra) MaterialTheme.colorScheme.surfaceContainerLow else MaterialTheme.colorScheme.surface
    val muted = MaterialTheme.colorScheme.onSurfaceVariant
    val dday = job.dday()
    val soon = dday != null && (dday == "오늘 마감" || (dday.removePrefix("D-").toIntOrNull() ?: 99) <= 3)
    Row(
        Modifier
            .height(IntrinsicSize.Min)
            .background(bg)
            .clickable { job.links.firstOrNull()?.let { open(it.url) } },
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Cell(INDUSTRY_COL.width, job.industry.ifBlank { "-" }, color = muted, lines = 2)
        VerticalDivider(color = line)
        Cell(COMPANY_COL.width, job.company, weight = FontWeight.SemiBold, lines = 2)
        VerticalDivider(color = line)
        Row(Modifier.horizontalScroll(hScroll).fillMaxHeight(), verticalAlignment = Alignment.CenterVertically) {
            Row(Modifier.width(COLS[0].width).padding(horizontal = 8.dp, vertical = 8.dp), verticalAlignment = Alignment.CenterVertically) {
                if (job.isNew()) {
                    Surface(color = Color(0xFFD93C3C), shape = MaterialTheme.shapes.extraSmall) {
                        Text("NEW", color = Color.White, style = MaterialTheme.typography.labelSmall,
                            modifier = Modifier.padding(horizontal = 4.dp))
                    }
                    Spacer(Modifier.width(4.dp))
                }
                Text(job.title, style = MaterialTheme.typography.bodySmall, maxLines = 2, overflow = TextOverflow.Ellipsis)
            }
            CellDivider()
            Cell(COLS[1].width, dday ?: "-", color = if (soon) Color(0xFFD93C3C) else muted,
                weight = if (soon) FontWeight.Bold else FontWeight.Normal, center = true)
            CellDivider()
            Cell(COLS[2].width, job.deadline ?: "원문 확인", color = muted)
            CellDivider()
            Cell(COLS[3].width, job.location.ifBlank { "-" })
            CellDivider()
            Cell(COLS[4].width, job.career.ifBlank { "-" })
            CellDivider()
            Cell(COLS[5].width, job.employment.ifBlank { "-" })
            CellDivider()
            Cell(COLS[6].width, job.posted_at ?: "-", color = muted)
            CellDivider()
            Column(Modifier.width(COLS[7].width).padding(horizontal = 6.dp, vertical = 4.dp)) {
                job.links.forEach { l ->
                    Text(
                        (sources[l.source] ?: l.source).replace(Regex("\\s*구인.*$"), ""),
                        style = MaterialTheme.typography.labelSmall,
                        color = MaterialTheme.colorScheme.primary,
                        modifier = Modifier.clickable { open(l.url) }.padding(2.dp),
                    )
                }
            }
        }
    }
}

@Composable
private fun CellDivider() = VerticalDivider(color = MaterialTheme.colorScheme.outlineVariant)

@Composable
private fun Cell(
    width: Dp,
    text: String,
    color: Color = Color.Unspecified,
    weight: FontWeight = FontWeight.Normal,
    lines: Int = 1,
    center: Boolean = false,
) {
    Text(
        text,
        style = MaterialTheme.typography.bodySmall,
        color = color,
        fontWeight = weight,
        maxLines = lines,
        overflow = TextOverflow.Ellipsis,
        textAlign = if (center) TextAlign.Center else TextAlign.Start,
        modifier = Modifier.width(width).padding(horizontal = 8.dp, vertical = 8.dp),
    )
}

private fun formatTime(iso: String): String = runCatching {
    OffsetDateTime.parse(iso).atZoneSameInstant(ZoneId.of("Asia/Seoul"))
        .format(DateTimeFormatter.ofPattern("M/d HH:mm"))
}.getOrDefault(iso)
