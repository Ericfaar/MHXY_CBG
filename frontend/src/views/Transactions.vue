<template>
  <div class="transactions-page">
    <el-card>
      <template #header>
        <div class="page-header">
          <span class="page-title">交易记录</span>
          <el-button type="primary" size="small" @click="fetchData">
            <el-icon><Refresh /></el-icon> 刷新
          </el-button>
        </div>
      </template>

      <!-- 交易汇总 -->
      <el-row :gutter="16" style="margin-bottom: 20px">
        <el-col :span="6">
          <el-statistic title="总成交数" :value="summary.total_deals || 0" />
        </el-col>
        <el-col :span="6">
          <el-statistic title="总成交金额" :value="summary.total_value || 0" :precision="2" prefix="¥" />
        </el-col>
        <el-col :span="6">
          <el-statistic title="还价成交" :value="summary.bargain_deals?.count || 0">
            <template #suffix>
              <span style="font-size:12px;color:#67c23a">节省¥{{ formatMoney(summary.bargain_deals?.total_saved) }}</span>
            </template>
          </el-statistic>
        </el-col>
        <el-col :span="6">
          <el-statistic title="抽签中签" :value="summary.lottery_deals?.count || 0" />
        </el-col>
      </el-row>

      <!-- 每日成交统计 -->
      <el-card style="margin-bottom: 20px" shadow="never">
        <template #header><span style="font-weight:600">每日成交趋势</span></template>
        <v-chart :option="dailyChartOption" style="height: 300px" autoresize />
      </el-card>

      <!-- 最近成交列表 -->
      <el-table :data="deals" v-loading="loading" stripe>
        <el-table-column label="类型" width="80">
          <template #default="{ row }">
            <el-tag :type="row.type === 'bargain' ? 'success' : 'warning'" size="small">
              {{ row.type === 'bargain' ? '还价' : '抽签' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="item_name" label="物品名称" min-width="160" show-overflow-tooltip />
        <el-table-column prop="category" label="分类" width="80" />
        <el-table-column prop="server_name" label="服务器" width="100" />
        <el-table-column prop="original_price" label="标价" width="120">
          <template #default="{ row }">¥{{ formatMoney(row.original_price) }}</template>
        </el-table-column>
        <el-table-column prop="final_price" label="成交价" width="120">
          <template #default="{ row }">
            <span class="success-text">¥{{ formatMoney(row.final_price) }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="saved_amount" label="节省金额" width="120">
          <template #default="{ row }">
            <el-tag type="success" size="small">¥{{ formatMoney(row.saved_amount) }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="time" label="成交时间" width="170" />
      </el-table>
    </el-card>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import axios from 'axios'
import VChart from 'vue-echarts'
import { use } from 'echarts/core'
import { BarChart, LineChart } from 'echarts/charts'
import { TitleComponent, TooltipComponent, LegendComponent, GridComponent } from 'echarts/components'
import { CanvasRenderer } from 'echarts/renderers'

use([BarChart, LineChart, TitleComponent, TooltipComponent, LegendComponent, GridComponent, CanvasRenderer])

const summary = ref({})
const deals = ref([])
const dailyStats = ref([])
const loading = ref(false)

const fetchData = async () => {
  loading.value = true
  try {
    const [sRes, dRes, dsRes] = await Promise.all([
      axios.get('/api/transactions/summary'),
      axios.get('/api/transactions/recent'),
      axios.get('/api/transactions/daily-stats', { params: { days: 7 } }),
    ])
    summary.value = sRes.data
    deals.value = dRes.data.deals
    dailyStats.value = dsRes.data.daily_stats
  } catch (e) {
    console.error(e)
  } finally {
    loading.value = false
  }
}

const dailyChartOption = computed(() => ({
  tooltip: { trigger: 'axis' },
  legend: { bottom: 0 },
  grid: { left: '3%', right: '4%', bottom: '15%', containLabel: true },
  xAxis: { type: 'category', data: dailyStats.value.map(d => d.date) },
  yAxis: { type: 'value', name: '金额(¥)' },
  series: [
    {
      name: '还价成交金额',
      type: 'bar',
      stack: 'total',
      data: dailyStats.value.map(d => d.bargain_value),
      itemStyle: { color: '#67c23a' },
    },
    {
      name: '抽签成交金额',
      type: 'bar',
      stack: 'total',
      data: dailyStats.value.map(d => d.lottery_value),
      itemStyle: { color: '#e6a23c' },
    },
    {
      name: '成交数量',
      type: 'line',
      yAxisIndex: 1,
      data: dailyStats.value.map(d => d.total_count),
      itemStyle: { color: '#409EFF' },
      smooth: true,
    },
  ],
}))

const formatMoney = (val) => {
  if (!val && val !== 0) return '0'
  return Number(val).toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
}

onMounted(() => fetchData())
</script>

<style scoped>
.page-header { display: flex; justify-content: space-between; align-items: center; }
.page-title { font-size: 16px; font-weight: 600; }
.success-text { color: #67c23a; font-weight: 600; }
</style>