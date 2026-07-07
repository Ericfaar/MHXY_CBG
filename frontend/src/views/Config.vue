<template>
  <div class="config-page">
    <el-card>
      <template #header>
        <div class="page-header">
          <span class="page-title">系统配置</span>
          <el-button type="primary" size="small" @click="saveConfig" :loading="saving">
            <el-icon><Check /></el-icon> 保存配置
          </el-button>
        </div>
      </template>

      <el-tabs v-model="activeTab">
        <!-- 采集配置 -->
        <el-tab-pane label="采集配置" name="collect">
          <el-form :model="config" label-width="180px" label-position="left">
            <el-form-item label="采集间隔(分钟)">
              <el-input-number v-model="config.collect_interval_minutes" :min="1" :max="60" />
              <span class="form-tip">数据采集任务的执行间隔</span>
            </el-form-item>
            <el-form-item label="并发服务器数">
              <el-input-number v-model="config.concurrent_servers" :min="1" :max="50" />
              <span class="form-tip">同时采集的服务器数量上限</span>
            </el-form-item>
            <el-form-item label="请求超时(秒)">
              <el-input-number v-model="config.request_timeout" :min="5" :max="120" />
            </el-form-item>
            <el-form-item label="最大重试次数">
              <el-input-number v-model="config.max_retries" :min="0" :max="10" />
            </el-form-item>
          </el-form>
        </el-tab-pane>

        <!-- AI估价配置 -->
        <el-tab-pane label="AI估价" name="valuation">
          <el-form :model="config" label-width="180px" label-position="left">
            <el-form-item label="差价阈值">
              <el-input-number v-model="config.ai_price_diff_threshold" :min="0.01" :max="0.5" :step="0.01" />
              <span class="form-tip">触发关注的差价比例下限</span>
            </el-form-item>
            <el-form-item label="历史参考天数">
              <el-input-number v-model="config.ai_history_days" :min="1" :max="90" />
              <span class="form-tip">估价时参考的历史成交数据天数</span>
            </el-form-item>
            <el-form-item label="模型更新间隔(小时)">
              <el-input-number v-model="config.ai_model_update_interval_hours" :min="1" :max="168" />
            </el-form-item>
          </el-form>
        </el-tab-pane>

        <!-- 还价策略 -->
        <el-tab-pane label="还价策略" name="bargain">
          <el-form :model="config" label-width="180px" label-position="left">
            <el-form-item label="最大还价轮次">
              <el-input-number v-model="config.bargain_max_rounds" :min="1" :max="10" />
            </el-form-item>
            <el-form-item label="最低还价金额(元)">
              <el-input-number v-model="config.bargain_min_amount" :min="10" :max="10000" />
            </el-form-item>
            <el-form-item label="还价比例">
              <div style="display:flex;gap:8px;align-items:center">
                <el-input-number
                  v-for="(_, idx) in config.bargain_rate_steps"
                  :key="idx"
                  v-model="config.bargain_rate_steps[idx]"
                  :min="0.5"
                  :max="1.0"
                  :step="0.01"
                  style="width:110px"
                />
                <span class="form-tip">第{{ idx + 1 }}轮还价比例</span>
              </div>
            </el-form-item>
            <el-form-item label="触发还价最小差价">
              <el-input-number v-model="config.bargain_min_diff_ratio" :min="0.01" :max="0.3" :step="0.01" />
              <span class="form-tip">差价低于此比例不触发还价</span>
            </el-form-item>
          </el-form>
        </el-tab-pane>

        <!-- 抽签策略 -->
        <el-tab-pane label="抽签策略" name="lottery">
          <el-form :model="config" label-width="180px" label-position="left">
            <el-form-item label="最大参与物品数">
              <el-input-number v-model="config.lottery_max_participants" :min="10" :max="500" />
            </el-form-item>
            <el-form-item label="最低价格(元)">
              <el-input-number v-model="config.lottery_min_price" :min="1" :max="100000" />
            </el-form-item>
            <el-form-item label="最高价格(元)">
              <el-input-number v-model="config.lottery_max_price" :min="100" :max="1000000" />
            </el-form-item>
            <el-divider content-position="left">优先级权重</el-divider>
            <el-form-item label="差价权重">
              <el-slider v-model="config.lottery_diff_priority_weight" :min="0" :max="1" :step="0.05" show-input style="width:300px" />
            </el-form-item>
            <el-form-item label="稀有度权重">
              <el-slider v-model="config.lottery_rarity_priority_weight" :min="0" :max="1" :step="0.05" show-input style="width:300px" />
            </el-form-item>
            <el-form-item label="供需权重">
              <el-slider v-model="config.lottery_supply_priority_weight" :min="0" :max="1" :step="0.05" show-input style="width:300px" />
            </el-form-item>
          </el-form>
        </el-tab-pane>

        <!-- 定时任务 -->
        <el-tab-pane label="定时任务" name="scheduler">
          <el-form :model="config" label-width="180px" label-position="left">
            <el-form-item label="数据采集">
              <el-input v-model="config.scheduler_collect_cron" style="width:200px" />
              <span class="form-tip">Cron: {{ cronToText(config.scheduler_collect_cron) }}</span>
            </el-form-item>
            <el-form-item label="AI估价">
              <el-input v-model="config.scheduler_valuation_cron" style="width:200px" />
              <span class="form-tip">Cron: {{ cronToText(config.scheduler_valuation_cron) }}</span>
            </el-form-item>
            <el-form-item label="自动还价">
              <el-input v-model="config.scheduler_bargain_cron" style="width:200px" />
              <span class="form-tip">Cron: {{ cronToText(config.scheduler_bargain_cron) }}</span>
            </el-form-item>
            <el-form-item label="自动抽签">
              <el-input v-model="config.scheduler_lottery_cron" style="width:200px" />
              <span class="form-tip">Cron: {{ cronToText(config.scheduler_lottery_cron) }}</span>
            </el-form-item>
          </el-form>
        </el-tab-pane>
      </el-tabs>
    </el-card>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import axios from 'axios'
import { ElMessage } from 'element-plus'

const activeTab = ref('collect')
const saving = ref(false)

const config = reactive({
  collect_interval_minutes: 5,
  concurrent_servers: 10,
  request_timeout: 30,
  max_retries: 3,
  ai_price_diff_threshold: 0.05,
  ai_history_days: 30,
  ai_model_update_interval_hours: 24,
  bargain_max_rounds: 3,
  bargain_min_amount: 100,
  bargain_rate_steps: [0.85, 0.9, 0.95],
  bargain_min_diff_ratio: 0.03,
  lottery_max_participants: 100,
  lottery_min_price: 50,
  lottery_max_price: 50000,
  lottery_diff_priority_weight: 0.5,
  lottery_rarity_priority_weight: 0.3,
  lottery_supply_priority_weight: 0.2,
  scheduler_collect_cron: '*/5 * * * *',
  scheduler_valuation_cron: '*/10 * * * *',
  scheduler_bargain_cron: '*/3 * * * *',
  scheduler_lottery_cron: '0 * * * *',
})

const fetchConfig = async () => {
  try {
    const res = await axios.get('/api/config/')
    Object.assign(config, res.data)
  } catch (e) {
    ElMessage.error('获取配置失败')
  }
}

const saveConfig = async () => {
  saving.value = true
  try {
    await axios.put('/api/config/', config)
    ElMessage.success('配置已保存（热更新生效）')
  } catch (e) {
    ElMessage.error('保存配置失败: ' + (e.response?.data?.detail || e.message))
  } finally {
    saving.value = false
  }
}

const cronToText = (cron) => {
  if (!cron) return ''
  const parts = cron.split(' ')
  if (parts.length < 5) return cron
  const [min, hour, dom, month, dow] = parts
  const parts2 = []
  if (min.startsWith('*/')) parts2.push(`每${min.slice(2)}分钟`)
  else if (min !== '*') parts2.push(`${min}分`)
  if (hour.startsWith('*/')) parts2.push(`每${hour.slice(2)}小时`)
  else if (hour !== '*') parts2.push(`${hour}时`)
  if (dom !== '*') parts2.push(`${dom}日`)
  if (dow !== '*') parts2.push(`周${dow}`)
  return parts2.join(' ') || '每分钟'
}

onMounted(() => fetchConfig())
</script>

<style scoped>
.page-header { display: flex; justify-content: space-between; align-items: center; }
.page-title { font-size: 16px; font-weight: 600; }
.form-tip { margin-left: 12px; font-size: 12px; color: #909399; }
</style>