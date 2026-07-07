<template>
  <div class="logs-page">
    <el-card>
      <template #header>
        <div class="page-header">
          <span class="page-title">系统日志</span>
          <div class="header-actions">
            <el-button type="primary" size="small" @click="fetchLogs">
              <el-icon><Refresh /></el-icon> 刷新
            </el-button>
          </div>
        </div>
      </template>

      <!-- 日志统计 -->
      <el-row :gutter="16" style="margin-bottom: 16px">
        <el-col :span="6">
          <el-statistic title="总日志数" :value="logStats.total_logs || 0" />
        </el-col>
        <el-col :span="6">
          <el-statistic title="错误数" :value="logStats.level_stats?.ERROR || 0">
            <template #suffix>
              <span style="font-size:12px;color:#f56c6c">{{ logStats.error_rate }}%</span>
            </template>
          </el-statistic>
        </el-col>
        <el-col :span="6">
          <el-statistic title="警告数" :value="logStats.level_stats?.WARNING || 0">
            <template #suffix>
              <span style="font-size:12px;color:#e6a23c">{{ logStats.warning_rate }}%</span>
            </template>
          </el-statistic>
        </el-col>
        <el-col :span="6">
          <el-statistic title="信息数" :value="logStats.level_stats?.INFO || 0" />
        </el-col>
      </el-row>

      <!-- 筛选 -->
      <el-form :inline="true" style="margin-bottom: 16px">
        <el-form-item label="级别">
          <el-select v-model="filterLevel" placeholder="全部" clearable @change="fetchLogs" style="width: 120px">
            <el-option label="INFO" value="INFO" />
            <el-option label="WARNING" value="WARNING" />
            <el-option label="ERROR" value="ERROR" />
          </el-select>
        </el-form-item>
        <el-form-item label="模块">
          <el-select v-model="filterModule" placeholder="全部" clearable @change="fetchLogs" style="width: 160px">
            <el-option v-for="m in modules" :key="m" :label="m" :value="m" />
          </el-select>
        </el-form-item>
        <el-form-item label="时间范围">
          <el-select v-model="filterHours" @change="fetchLogs" style="width: 120px">
            <el-option :value="1" label="最近1小时" />
            <el-option :value="6" label="最近6小时" />
            <el-option :value="24" label="最近24小时" />
            <el-option :value="72" label="最近3天" />
            <el-option :value="168" label="最近7天" />
          </el-select>
        </el-form-item>
        <el-form-item>
          <el-button @click="resetFilters">重置</el-button>
        </el-form-item>
      </el-form>

      <!-- 日志表格 -->
      <el-table :data="logs" v-loading="loading" stripe max-height="500">
        <el-table-column prop="id" label="ID" width="70" />
        <el-table-column prop="level" label="级别" width="90">
          <template #default="{ row }">
            <el-tag :type="levelTagType(row.level)" size="small">{{ row.level }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="module" label="模块" width="140" />
        <el-table-column prop="message" label="消息" min-width="300" show-overflow-tooltip />
        <el-table-column prop="created_at" label="时间" width="170" />
        <el-table-column label="详情" width="80">
          <template #default="{ row }">
            <el-button v-if="row.detail" link size="small" @click="showDetail(row)">查看</el-button>
          </template>
        </el-table-column>
      </el-table>

      <div class="pagination-wrapper">
        <el-pagination
          v-model:current-page="pagination.page"
          v-model:page-size="pagination.page_size"
          :total="pagination.total"
          :page-sizes="[20, 50, 100]"
          layout="total, sizes, prev, pager, next"
          @size-change="fetchLogs"
          @current-change="fetchLogs"
        />
      </div>
    </el-card>

    <!-- 详情弹窗 -->
    <el-dialog v-model="detailVisible" title="日志详情" width="500px">
      <pre class="detail-json">{{ JSON.stringify(detailData, null, 2) }}</pre>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import axios from 'axios'

const logs = ref([])
const loading = ref(false)
const logStats = ref({})
const filterLevel = ref('')
const filterModule = ref('')
const filterHours = ref(24)
const detailVisible = ref(false)
const detailData = ref(null)
const modules = ['DataCollector', 'AIValuation', 'BargainStrategy', 'LotteryStrategy']

const pagination = reactive({ page: 1, page_size: 20, total: 0 })

const fetchLogs = async () => {
  loading.value = true
  try {
    const [logRes, statsRes] = await Promise.all([
      axios.get('/api/logs/', {
        params: {
          page: pagination.page,
          page_size: pagination.page_size,
          level: filterLevel.value || undefined,
          module: filterModule.value || undefined,
          hours: filterHours.value,
        },
      }),
      axios.get('/api/logs/stats', { params: { hours: filterHours.value } }),
    ])
    logs.value = logRes.data.items
    pagination.total = logRes.data.total
    logStats.value = statsRes.data
  } catch (e) {
    console.error(e)
  } finally {
    loading.value = false
  }
}

const resetFilters = () => {
  filterLevel.value = ''
  filterModule.value = ''
  filterHours.value = 24
  pagination.page = 1
  fetchLogs()
}

const showDetail = (row) => {
  detailData.value = { message: row.message, detail: row.detail, level: row.level, module: row.module, time: row.created_at }
  detailVisible.value = true
}

const levelTagType = (level) => ({ 'INFO': '', 'WARNING': 'warning', 'ERROR': 'danger' }[level] || '')

onMounted(() => fetchLogs())
</script>

<style scoped>
.page-header { display: flex; justify-content: space-between; align-items: center; }
.page-title { font-size: 16px; font-weight: 600; }
.pagination-wrapper { display: flex; justify-content: flex-end; margin-top: 16px; }
.detail-json { background: #f5f7fa; padding: 12px; border-radius: 4px; font-size: 13px; max-height: 400px; overflow: auto; white-space: pre-wrap; }
</style>