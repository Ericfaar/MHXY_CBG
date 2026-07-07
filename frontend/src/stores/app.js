import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import { statsApi } from '@/api'

export const useAppStore = defineStore('app', () => {
  const dashboard = ref({
    total_items: 0,
    category_stats: {},
    bargain: { total: 0, success: 0, success_rate: 0, total_saved: 0 },
    lottery: { total: 0, won: 0, win_rate: 0 },
    today: { new_items: 0, new_bargains: 0 },
  })

  const loading = ref(false)

  const fetchDashboard = async () => {
    loading.value = true
    try {
      dashboard.value = await statsApi.dashboard()
    } catch (e) {
      console.error('获取仪表盘数据失败:', e)
    } finally {
      loading.value = false
    }
  }

  const totalSaved = computed(() => dashboard.value.bargain?.total_saved || 0)
  const bargainSuccessRate = computed(() => dashboard.value.bargain?.success_rate || 0)
  const lotteryWinRate = computed(() => dashboard.value.lottery?.win_rate || 0)

  return {
    dashboard,
    loading,
    fetchDashboard,
    totalSaved,
    bargainSuccessRate,
    lotteryWinRate,
  }
})