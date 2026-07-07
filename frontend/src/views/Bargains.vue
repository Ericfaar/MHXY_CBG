<template>
  <div class="bargains-page">
    <el-card>
      <template #header>
        <div class="page-header">
          <span class="page-title">还价管理</span>
          <el-button type="primary" size="small" @click="fetchBargains">
            <el-icon><Refresh /></el-icon> 刷新
          </el-button>
        </div>
      </template>

      <!-- 统计卡片 -->
      <el-row :gutter="16" style="margin-bottom: 20px">
        <el-col :span="6">
          <el-statistic title="还价总数" :value="stats.total || 0" />
        </el-col>
        <el-col :span="6">
          <el-statistic title="还价成功" :value="stats.total_success || 0">
            <template #suffix>
              <el-tag size="small" type="success">+{{ stats.total_saved || 0 }}</el-tag>
            </template>
          </el-statistic>
        </el-col>
        <el-col :span="6">
          <el-statistic title="平均节省" :value="stats.avg_saved || 0" :precision="2" />
        </el-col>
        <el-col :span="6">
          <el-statistic title="各状态" :value="Object.values(stats.status_counts || {}).reduce((a, b) => a + b, 0)" />
        </el-col>
      </el-row>

      <!-- 状态筛选 -->
      <el-radio-group v-model="statusFilter" @change="fetchBargains" style="margin-bottom: 16px">
        <el-radio-button value="">全部</el-radio-button>
        <el-radio-button value="待还价">待还价</el-radio-button>
        <el-radio-button value="还价中">还价中</el-radio-button>
        <el-radio-button value="已成交">已成交</el-radio-button>
        <el-radio-button value="已拒绝">已拒绝</el-radio-button>
        <el-radio-button value="已过期">已过期</el-radio-button>
      </el-radio-group>

      <!-- 还价列表 -->
      <el-table :data="bargains" v-loading="loading" stripe>
        <el-table-column prop="id" label="ID" width="70" />
        <el-table-column prop="cbg_item_id" label="物品ID" width="150" show-overflow-tooltip />
        <el-table-column prop="status" label="状态" width="90">
          <template #default="{ row }">
            <el-tag :type="statusTagType(row.status)" size="small">{{ row.status }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="original_price" label="原始标价" width="120">
          <template #default="{ row }">¥{{ formatMoney(row.original_price) }}</template>
        </el-table-column>
        <el-table-column prop="estimated_price" label="AI估价" width="120">
          <template #default="{ row }">¥{{ formatMoney(row.estimated_price) }}</template>
        </el-table-column>
        <el-table-column prop="current_round" label="还价轮次" width="90">
          <template #default="{ row }">{{ row.current_round }} / {{ row.max_rounds }}</template>
        </el-table-column>
        <el-table-column prop="final_price" label="成交价" width="120">
          <template #default="{ row }">
            <span v-if="row.final_price" class="success-text">¥{{ formatMoney(row.final_price) }}</span>
            <span v-else class="text-muted">-</span>
          </template>
        </el-table-column>
        <el-table-column prop="saved_amount" label="节省金额" width="110">
          <template #default="{ row }">
            <span v-if="row.saved_amount" class="success-text">¥{{ formatMoney(row.saved_amount) }}</span>
            <span v-else class="text-muted">-</span>
          </template>
        </el-table-column>
        <el-table-column prop="started_at" label="开始时间" width="170" />
        <el-table-column label="还价日志" min-width="200">
          <template #default="{ row }">
            <template v-if="row.bargain_log && row.bargain_log.length">
              <el-popover placement="left" :width="350" trigger="click">
                <template #reference>
                  <el-button link size="small">查看日志 ({{ row.bargain_log.length }}条)</el-button>
                </template>
                <el-timeline>
                  <el-timeline-item
                    v-for="(log, idx) in row.bargain_log"
                    :key="idx"
                    :timestamp="log.time"
                    placement="top"
                  >
                    {{ log.note }}
                  </el-timeline-item>
                </el-timeline>
              </el-popover>
            </template>
            <span v-else class="text-muted">-</span>
          </template>
        </el-table-column>
      </el-table>

      <div class="pagination-wrapper">
        <el-pagination
          v-model:current-page="pagination.page"
          v-model:page-size="pagination.page_size"
          :total="pagination.total"
          :page-sizes="[10, 20, 50]"
          layout="total, sizes, prev, pager, next"
          @size-change="fetchBargains"
          @current-change="fetchBargains"
        />
      </div>
    </el-card>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { bargainApi } from '@/api'
import { ElMessage } from 'element-plus'

const bargains = ref([])
const loading = ref(false)
const statusFilter = ref('')
const stats = ref({})

const pagination = reactive({
  page: 1,
  page_size: 20,
  total: 0,
})

const fetchBargains = async () => {
  loading.value = true
  try {
    const [listRes, statsRes] = await Promise.all([
      bargainApi.list({
        page: pagination.page,
        page_size: pagination.page_size,
        status: statusFilter.value || undefined,
      }),
      bargainApi.stats(),
    ])
    bargains.value = listRes.items
    pagination.total = listRes.total
    stats.value = statsRes
  } catch (e) {
    ElMessage.error('获取还价数据失败')
  } finally {
    loading.value = false
  }
}

const formatMoney = (val) => {
  if (!val && val !== 0) return '0'
  return Number(val).toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
}

const statusTagType = (status) => {
  const map = { '待还价': 'info', '还价中': 'warning', '已成交': 'success', '已拒绝': 'danger', '已过期': '', '已取消': 'info' }
  return map[status] || ''
}

onMounted(() => {
  fetchBargains()
})
</script>

<style scoped>
.page-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.page-title {
  font-size: 16px;
  font-weight: 600;
}

.success-text {
  color: #67c23a;
  font-weight: 600;
}

.text-muted {
  color: #c0c4cc;
}

.pagination-wrapper {
  display: flex;
  justify-content: flex-end;
  margin-top: 16px;
}
</style>