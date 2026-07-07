<template>
  <div class="lotteries-page">
    <el-card>
      <template #header>
        <div class="page-header">
          <span class="page-title">抽签管理</span>
          <el-button type="primary" size="small" @click="fetchLotteries">
            <el-icon><Refresh /></el-icon> 刷新
          </el-button>
        </div>
      </template>

      <!-- 统计卡片 -->
      <el-row :gutter="16" style="margin-bottom: 20px">
        <el-col :span="6">
          <el-statistic title="参与总数" :value="stats.total || 0" />
        </el-col>
        <el-col :span="6">
          <el-statistic title="中签数量" :value="stats.total_won || 0" />
        </el-col>
        <el-col :span="6">
          <el-statistic title="中签总价值" :value="stats.total_won_value || 0" :precision="2" prefix="¥" />
        </el-col>
        <el-col :span="6">
          <el-statistic title="平均优先级" :value="stats.avg_priority || 0" :precision="1" />
        </el-col>
      </el-row>

      <!-- 状态筛选 -->
      <el-radio-group v-model="statusFilter" @change="fetchLotteries" style="margin-bottom: 16px">
        <el-radio-button value="">全部</el-radio-button>
        <el-radio-button value="待抽签">待抽签</el-radio-button>
        <el-radio-button value="已参与">已参与</el-radio-button>
        <el-radio-button value="已中签">已中签</el-radio-button>
        <el-radio-button value="未中签">未中签</el-radio-button>
        <el-radio-button value="已购买">已购买</el-radio-button>
      </el-radio-group>

      <!-- 抽签列表 -->
      <el-table :data="lotteries" v-loading="loading" stripe>
        <el-table-column prop="id" label="ID" width="70" />
        <el-table-column prop="cbg_item_id" label="物品ID" width="150" show-overflow-tooltip />
        <el-table-column prop="status" label="状态" width="90">
          <template #default="{ row }">
            <el-tag :type="statusTagType(row.status)" size="small">{{ row.status }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="priority_score" label="优先级" width="90" sortable>
          <template #default="{ row }">
            <el-progress :percentage="Math.min(row.priority_score || 0, 100)" :stroke-width="6" :show-text="false" />
            <span style="margin-left: 8px; font-size: 12px">{{ (row.priority_score || 0).toFixed(1) }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="enter_price" label="参与价格" width="120">
          <template #default="{ row }">¥{{ formatMoney(row.enter_price) }}</template>
        </el-table-column>
        <el-table-column prop="estimated_price" label="AI估价" width="120">
          <template #default="{ row }">¥{{ formatMoney(row.estimated_price) }}</template>
        </el-table-column>
        <el-table-column prop="diff_ratio" label="差价比例" width="100">
          <template #default="{ row }">
            <el-tag v-if="row.diff_ratio != null" :type="diffTagType(row.diff_ratio)" size="small">
              {{ (row.diff_ratio * 100).toFixed(1) }}%
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="purchase_price" label="购买价格" width="120">
          <template #default="{ row }">
            <span v-if="row.purchase_price" class="success-text">¥{{ formatMoney(row.purchase_price) }}</span>
            <span v-else class="text-muted">-</span>
          </template>
        </el-table-column>
        <el-table-column prop="result_time" label="结果时间" width="170" />
        <el-table-column prop="created_at" label="参与时间" width="170" />
      </el-table>

      <div class="pagination-wrapper">
        <el-pagination
          v-model:current-page="pagination.page"
          v-model:page-size="pagination.page_size"
          :total="pagination.total"
          :page-sizes="[10, 20, 50]"
          layout="total, sizes, prev, pager, next"
          @size-change="fetchLotteries"
          @current-change="fetchLotteries"
        />
      </div>
    </el-card>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { lotteryApi } from '@/api'
import { ElMessage } from 'element-plus'

const lotteries = ref([])
const loading = ref(false)
const statusFilter = ref('')
const stats = ref({})

const pagination = reactive({
  page: 1,
  page_size: 20,
  total: 0,
})

const fetchLotteries = async () => {
  loading.value = true
  try {
    const [listRes, statsRes] = await Promise.all([
      lotteryApi.list({
        page: pagination.page,
        page_size: pagination.page_size,
        status: statusFilter.value || undefined,
      }),
      lotteryApi.stats(),
    ])
    lotteries.value = listRes.items
    pagination.total = listRes.total
    stats.value = statsRes
  } catch (e) {
    ElMessage.error('获取抽签数据失败')
  } finally {
    loading.value = false
  }
}

const formatMoney = (val) => {
  if (!val && val !== 0) return '0'
  return Number(val).toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
}

const statusTagType = (status) => {
  const map = { '待抽签': 'info', '已参与': 'warning', '已中签': 'success', '未中签': '', '已购买': 'primary' }
  return map[status] || ''
}

const diffTagType = (ratio) => {
  if (ratio >= 0.15) return 'danger'
  if (ratio >= 0.08) return 'warning'
  return 'success'
}

onMounted(() => {
  fetchLotteries()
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