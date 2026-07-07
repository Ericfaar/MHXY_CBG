<template>
  <div class="dashboard">
    <!-- 统计卡片 -->
    <el-row :gutter="20" class="stat-cards">
      <el-col :span="6">
        <el-card shadow="hover" class="stat-card">
          <div class="stat-content">
            <div class="stat-icon" style="background: #e6f7ff">
              <el-icon :size="28" color="#1890ff"><Goods /></el-icon>
            </div>
            <div class="stat-info">
              <div class="stat-label">在售物品总数</div>
              <div class="stat-value">{{ store.dashboard.total_items }}</div>
            </div>
          </div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="hover" class="stat-card">
          <div class="stat-content">
            <div class="stat-icon" style="background: #f6ffed">
              <el-icon :size="28" color="#52c41a"><Discount /></el-icon>
            </div>
            <div class="stat-info">
              <div class="stat-label">还价成功</div>
              <div class="stat-value">{{ store.dashboard.bargain?.success || 0 }}</div>
              <div class="stat-sub">成功率 {{ store.bargainSuccessRate }}%</div>
            </div>
          </div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="hover" class="stat-card">
          <div class="stat-content">
            <div class="stat-icon" style="background: #fff7e6">
              <el-icon :size="28" color="#fa8c16"><Tickets /></el-icon>
            </div>
            <div class="stat-info">
              <div class="stat-label">中签数量</div>
              <div class="stat-value">{{ store.dashboard.lottery?.won || 0 }}</div>
              <div class="stat-sub">中签率 {{ store.lotteryWinRate }}%</div>
            </div>
          </div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="hover" class="stat-card">
          <div class="stat-content">
            <div class="stat-icon" style="background: #f9f0ff">
              <el-icon :size="28" color="#722ed1"><Money /></el-icon>
            </div>
            <div class="stat-info">
              <div class="stat-label">累计节省金额</div>
              <div class="stat-value">¥{{ formatMoney(store.totalSaved) }}</div>
            </div>
          </div>
        </el-card>
      </el-col>
    </el-row>

    <!-- 分类统计 + 今日概览 -->
    <el-row :gutter="20" style="margin-top: 20px">
      <el-col :span="12">
        <el-card>
          <template #header>
            <span class="card-title">物品分类统计</span>
          </template>
          <v-chart :option="categoryChartOption" style="height: 300px" autoresize />
        </el-card>
      </el-col>
      <el-col :span="12">
        <el-card>
          <template #header>
            <span class="card-title">今日概览</span>
          </template>
          <div class="today-overview">
            <div class="overview-item">
              <span class="overview-label">今日新增物品</span>
              <span class="overview-value">{{ store.dashboard.today?.new_items || 0 }}</span>
            </div>
            <div class="overview-item">
              <span class="overview-label">今日还价次数</span>
              <span class="overview-value">{{ store.dashboard.today?.new_bargains || 0 }}</span>
            </div>
            <div class="overview-item">
              <span class="overview-label">还价成功率</span>
              <span class="overview-value">{{ store.bargainSuccessRate }}%</span>
            </div>
            <div class="overview-item">
              <span class="overview-label">抽签中签率</span>
              <span class="overview-value">{{ store.lotteryWinRate }}%</span>
            </div>
          </div>
        </el-card>
      </el-col>
    </el-row>

    <!-- 操作按钮 -->
    <el-row :gutter="20" style="margin-top: 20px">
      <el-col :span="24">
        <el-card>
          <template #header>
            <span class="card-title">快捷操作</span>
          </template>
          <div class="quick-actions">
            <el-button type="primary" @click="trigger('collection')" :loading="actionLoading.collection">
              <el-icon><Download /></el-icon> 数据采集
            </el-button>
            <el-button type="success" @click="trigger('valuation')" :loading="actionLoading.valuation">
              <el-icon><Cpu /></el-icon> AI估价
            </el-button>
            <el-button type="warning" @click="trigger('bargain')" :loading="actionLoading.bargain">
              <el-icon><Discount /></el-icon> 自动还价
            </el-button>
            <el-button type="danger" @click="trigger('lottery')" :loading="actionLoading.lottery">
              <el-icon><Tickets /></el-icon> 开始抽签
            </el-button>
          </div>
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { useAppStore } from '@/stores/app'
import { triggerApi } from '@/api'
import { ElMessage } from 'element-plus'
import VChart from 'vue-echarts'
import { use } from 'echarts/core'
import { PieChart } from 'echarts/charts'
import { TitleComponent, TooltipComponent, LegendComponent } from 'echarts/components'
import { CanvasRenderer } from 'echarts/renderers'

use([PieChart, TitleComponent, TooltipComponent, LegendComponent, CanvasRenderer])

const store = useAppStore()

const actionLoading = ref({
  collection: false,
  valuation: false,
  bargain: false,
  lottery: false,
})

const categoryChartOption = computed(() => {
  const stats = store.dashboard.category_stats || {}
  const data = Object.entries(stats).map(([name, value]) => ({ name, value }))

  return {
    tooltip: { trigger: 'item', formatter: '{b}: {c} ({d}%)' },
    legend: { bottom: 0 },
    series: [{
      type: 'pie',
      radius: ['40%', '70%'],
      center: ['50%', '45%'],
      avoidLabelOverlap: false,
      itemStyle: { borderRadius: 6, borderColor: '#fff', borderWidth: 2 },
      label: { show: true, formatter: '{b}\n{d}%' },
      data,
    }],
  }
})

const formatMoney = (val) => {
  if (!val) return '0'
  return Number(val).toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
}

const trigger = async (type) => {
  actionLoading.value[type] = true
  try {
    const apiMap = {
      collection: triggerApi.collection,
      valuation: triggerApi.valuation,
      bargain: triggerApi.bargain,
      lottery: triggerApi.lottery,
    }
    await apiMap[type]()
    ElMessage.success('操作已触发')
    setTimeout(() => store.fetchDashboard(), 3000)
  } catch (e) {
    ElMessage.error('操作失败: ' + (e.response?.data?.detail || e.message))
  } finally {
    actionLoading.value[type] = false
  }
}

onMounted(() => {
  store.fetchDashboard()
})
</script>

<style scoped>
.dashboard {
  max-width: 1400px;
}

.stat-card {
  cursor: pointer;
}

.stat-content {
  display: flex;
  align-items: center;
  gap: 16px;
}

.stat-icon {
  width: 56px;
  height: 56px;
  border-radius: 12px;
  display: flex;
  align-items: center;
  justify-content: center;
}

.stat-info {
  flex: 1;
}

.stat-label {
  font-size: 13px;
  color: #909399;
  margin-bottom: 4px;
}

.stat-value {
  font-size: 24px;
  font-weight: 700;
  color: #303133;
}

.stat-sub {
  font-size: 12px;
  color: #909399;
  margin-top: 2px;
}

.card-title {
  font-size: 15px;
  font-weight: 600;
  color: #303133;
}

.today-overview {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 20px;
  padding: 10px 0;
}

.overview-item {
  display: flex;
  flex-direction: column;
  gap: 6px;
  padding: 16px;
  background: #fafafa;
  border-radius: 8px;
}

.overview-label {
  font-size: 13px;
  color: #909399;
}

.overview-value {
  font-size: 22px;
  font-weight: 700;
  color: #303133;
}

.quick-actions {
  display: flex;
  gap: 12px;
  flex-wrap: wrap;
}
</style>