<template>
  <div class="statistics-page">
    <!-- 差价分析 -->
    <el-row :gutter="20">
      <el-col :span="12">
        <el-card>
          <template #header><span class="card-title">各分类差价分析</span></template>
          <v-chart :option="diffChartOption" style="height: 320px" autoresize />
        </el-card>
      </el-col>
      <el-col :span="12">
        <el-card>
          <template #header><span class="card-title">价格分布</span></template>
          <v-chart :option="priceDistOption" style="height: 320px" autoresize />
        </el-card>
      </el-col>
    </el-row>

    <!-- 趋势图 -->
    <el-row :gutter="20" style="margin-top: 20px">
      <el-col :span="12">
        <el-card>
          <template #header>
            <div class="card-header">
              <span class="card-title">还价趋势</span>
              <el-radio-group v-model="trendDays" size="small" @change="fetchTrends">
                <el-radio-button :value="7">7天</el-radio-button>
                <el-radio-button :value="14">14天</el-radio-button>
                <el-radio-button :value="30">30天</el-radio-button>
              </el-radio-group>
            </div>
          </template>
          <v-chart :option="bargainTrendOption" style="height: 300px" autoresize />
        </el-card>
      </el-col>
      <el-col :span="12">
        <el-card>
          <template #header>
            <div class="card-header">
              <span class="card-title">抽签趋势</span>
              <el-radio-group v-model="trendDays" size="small" @change="fetchTrends">
                <el-radio-button :value="7">7天</el-radio-button>
                <el-radio-button :value="14">14天</el-radio-button>
                <el-radio-button :value="30">30天</el-radio-button>
              </el-radio-group>
            </div>
          </template>
          <v-chart :option="lotteryTrendOption" style="height: 300px" autoresize />
        </el-card>
      </el-col>
    </el-row>

    <!-- 服务器排名 -->
    <el-row :gutter="20" style="margin-top: 20px">
      <el-col :span="24">
        <el-card>
          <template #header><span class="card-title">服务器物品排名 (Top 20)</span></template>
          <v-chart :option="serverRankOption" style="height: 350px" autoresize />
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { statsApi } from '@/api'
import VChart from 'vue-echarts'
import { use } from 'echarts/core'
import { BarChart, LineChart, PieChart } from 'echarts/charts'
import {
  TitleComponent, TooltipComponent, LegendComponent,
  GridComponent, DatasetComponent,
} from 'echarts/components'
import { CanvasRenderer } from 'echarts/renderers'

use([BarChart, LineChart, PieChart, TitleComponent, TooltipComponent, LegendComponent, GridComponent, DatasetComponent, CanvasRenderer])

const diffData = ref([])
const priceDistData = ref([])
const bargainTrendData = ref([])
const lotteryTrendData = ref([])
const serverRankData = ref([])
const trendDays = ref(7)

const diffChartOption = computed(() => ({
  tooltip: {
    trigger: 'axis',
    axisPointer: { type: 'shadow' },
  },
  legend: { bottom: 0 },
  grid: { left: '3%', right: '4%', bottom: '15%', containLabel: true },
  xAxis: { type: 'category', data: diffData.value.map(d => d.category) },
  yAxis: [
    { type: 'value', name: '平均差价(%)' },
    { type: 'value', name: '高差价比例(%)' },
  ],
  series: [
    {
      name: '平均差价(%)',
      type: 'bar',
      data: diffData.value.map(d => d.avg_diff),
      itemStyle: { color: '#409EFF' },
    },
    {
      name: '高差价比例(%)',
      type: 'bar',
      yAxisIndex: 1,
      data: diffData.value.map(d => d.high_diff_ratio),
      itemStyle: { color: '#e6a23c' },
    },
  ],
}))

const priceDistOption = computed(() => ({
  tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
  grid: { left: '3%', right: '4%', bottom: '3%', containLabel: true },
  xAxis: {
    type: 'category',
    data: priceDistData.value.map(d => d.range),
    axisLabel: { rotate: 45 },
  },
  yAxis: { type: 'value', name: '数量' },
  series: [{
    type: 'bar',
    data: priceDistData.value.map(d => d.count),
    itemStyle: {
      color: {
        type: 'linear', x: 0, y: 0, x2: 0, y2: 1,
        colorStops: [
          { offset: 0, color: '#409EFF' },
          { offset: 1, color: '#a0cfff' },
        ],
      },
      borderRadius: [4, 4, 0, 0],
    },
  }],
}))

const bargainTrendOption = computed(() => ({
  tooltip: { trigger: 'axis' },
  legend: { bottom: 0 },
  grid: { left: '3%', right: '4%', bottom: '15%', containLabel: true },
  xAxis: { type: 'category', data: bargainTrendData.value.map(d => d.date) },
  yAxis: { type: 'value', name: '次数' },
  series: [
    {
      name: '还价总数',
      type: 'line',
      data: bargainTrendData.value.map(d => d.total),
      smooth: true,
      itemStyle: { color: '#409EFF' },
    },
    {
      name: '还价成功',
      type: 'line',
      data: bargainTrendData.value.map(d => d.success),
      smooth: true,
      itemStyle: { color: '#67c23a' },
    },
  ],
}))

const lotteryTrendOption = computed(() => ({
  tooltip: { trigger: 'axis' },
  legend: { bottom: 0 },
  grid: { left: '3%', right: '4%', bottom: '15%', containLabel: true },
  xAxis: { type: 'category', data: lotteryTrendData.value.map(d => d.date) },
  yAxis: { type: 'value', name: '次数' },
  series: [
    {
      name: '抽签总数',
      type: 'line',
      data: lotteryTrendData.value.map(d => d.total),
      smooth: true,
      itemStyle: { color: '#e6a23c' },
    },
    {
      name: '中签数量',
      type: 'line',
      data: lotteryTrendData.value.map(d => d.won),
      smooth: true,
      areaStyle: { color: 'rgba(230, 162, 60, 0.1)' },
      itemStyle: { color: '#f56c6c' },
    },
  ],
}))

const serverRankOption = computed(() => ({
  tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
  grid: { left: '3%', right: '4%', bottom: '3%', containLabel: true },
  xAxis: {
    type: 'category',
    data: serverRankData.value.map(d => d.server),
    axisLabel: { rotate: 45 },
  },
  yAxis: { type: 'value', name: '物品数量' },
  series: [{
    type: 'bar',
    data: serverRankData.value.map(d => d.count),
    itemStyle: {
      color: {
        type: 'linear', x: 0, y: 0, x2: 0, y2: 1,
        colorStops: [
          { offset: 0, color: '#67c23a' },
          { offset: 1, color: '#b3e19d' },
        ],
      },
      borderRadius: [4, 4, 0, 0],
    },
    label: { show: true, position: 'top', fontSize: 11 },
  }],
}))

const fetchTrends = async () => {
  try {
    const [diffRes, priceRes, bargainRes, lotteryRes, serverRes] = await Promise.all([
      statsApi.diffAnalysis(),
      statsApi.priceDistribution(),
      statsApi.bargainTrend(trendDays.value),
      statsApi.lotteryTrend(trendDays.value),
      statsApi.serverRanking(),
    ])
    diffData.value = diffRes
    priceDistData.value = priceRes.distribution
    bargainTrendData.value = bargainRes
    lotteryTrendData.value = lotteryRes
    serverRankData.value = serverRes
  } catch (e) {
    console.error('获取统计数据失败:', e)
  }
}

onMounted(() => {
  fetchTrends()
})
</script>

<style scoped>
.card-title {
  font-size: 15px;
  font-weight: 600;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
</style>