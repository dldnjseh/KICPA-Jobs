package kr.cpajobs.app

import android.content.Intent
import android.net.Uri
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.clickable
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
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
import androidx.compose.ui.text.style.TextOverflow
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
                FilterChip(selected = s.sortByDeadline, onClick = vm::toggleSort, label = { Text("마감 임박순") })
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
                    else -> LazyColumn(
                        contentPadding = PaddingValues(horizontal = 16.dp, vertical = 8.dp),
                        verticalArrangement = Arrangement.spacedBy(10.dp),
                        modifier = Modifier.fillMaxSize(),
                    ) {
                        items(visible, key = { it.id }) { JobCard(it, s.sources) }
                    }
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

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun JobCard(job: Job, sources: Map<String, String>) {
    val ctx = LocalContext.current
    fun open(url: String) = ctx.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(url)))
    ElevatedCard(Modifier.fillMaxWidth().clickable { job.links.firstOrNull()?.let { open(it.url) } }) {
        Column(Modifier.padding(14.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                if (job.isNew()) {
                    Surface(color = Color(0xFFD93C3C), shape = MaterialTheme.shapes.extraSmall) {
                        Text("NEW", color = Color.White, style = MaterialTheme.typography.labelSmall,
                            modifier = Modifier.padding(horizontal = 5.dp, vertical = 1.dp))
                    }
                    Spacer(Modifier.width(6.dp))
                }
                Text(job.title, style = MaterialTheme.typography.titleSmall, fontWeight = FontWeight.SemiBold,
                    maxLines = 2, overflow = TextOverflow.Ellipsis)
            }
            Text(job.company, style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.padding(top = 2.dp))
            val facts = listOfNotNull(
                job.location.ifBlank { null },
                job.career.ifBlank { null },
                job.employment.ifBlank { null },
                job.deadline?.let { d -> "마감 $d" + (job.dday()?.let { " ($it)" } ?: "") } ?: "마감 원문 확인",
            )
            Text(facts.joinToString(" · "), style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.padding(vertical = 6.dp))
            FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                job.links.forEach { l ->
                    AssistChip(onClick = { open(l.url) }, label = { Text(sources[l.source] ?: l.source) })
                }
            }
        }
    }
}

private fun formatTime(iso: String): String = runCatching {
    OffsetDateTime.parse(iso).atZoneSameInstant(ZoneId.of("Asia/Seoul"))
        .format(DateTimeFormatter.ofPattern("M/d HH:mm"))
}.getOrDefault(iso)
