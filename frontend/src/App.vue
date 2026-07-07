<template>
  <div id="app">
    <el-container class="app-container">
      <!-- 侧边栏 -->
      <el-aside :width="isCollapse ? '64px' : '220px'" class="app-sidebar">
        <div class="sidebar-header">
          <span v-if="!isCollapse" class="logo-text">MHXY-CBG</span>
          <span v-else class="logo-text-mini">MC</span>
        </div>
        <el-menu
          :default-active="activeMenu"
          :collapse="isCollapse"
          :collapse-transition="false"
          router
          background-color="#1f2d3d"
          text-color="#bfcbd9"
          active-text-color="#409EFF"
        >
          <el-menu-item index="/">
            <el-icon><Odometer /></el-icon>
            <span>仪表盘</span>
          </el-menu-item>
          <el-menu-item index="/items">
            <el-icon><Goods /></el-icon>
            <span>物品管理</span>
          </el-menu-item>
          <el-menu-item index="/bargains">
            <el-icon><Discount /></el-icon>
            <span>还价管理</span>
          </el-menu-item>
          <el-menu-item index="/lotteries">
            <el-icon><Tickets /></el-icon>
            <span>抽签管理</span>
          </el-menu-item>
          <el-menu-item index="/transactions">
            <el-icon><SoldOut /></el-icon>
            <span>交易记录</span>
          </el-menu-item>
          <el-menu-item index="/statistics">
            <el-icon><DataAnalysis /></el-icon>
            <span>统计分析</span>
          </el-menu-item>
          <el-menu-item index="/logs">
            <el-icon><Notebook /></el-icon>
            <span>系统日志</span>
          </el-menu-item>
          <el-menu-item index="/config">
            <el-icon><Setting /></el-icon>
            <span>系统配置</span>
          </el-menu-item>
        </el-menu>
      </el-aside>

      <!-- 主内容区 -->
      <el-container>
        <el-header class="app-header">
          <div class="header-left">
            <el-button
              text
              @click="isCollapse = !isCollapse"
            >
              <el-icon :size="20"><Fold v-if="!isCollapse" /><Expand v-else /></el-icon>
            </el-button>
            <span class="header-title">梦幻西游藏宝阁 - 自动还价与抽签系统</span>
          </div>
          <div class="header-right">
            <el-tag :type="wsConnected ? 'success' : 'danger'" size="small">
              {{ wsConnected ? '实时连接' : '连接断开' }}
            </el-tag>
            <el-button type="primary" size="small" @click="triggerFullCycle" :loading="triggerLoading">
              <el-icon><Refresh /></el-icon> 执行完整流程
            </el-button>
          </div>
        </el-header>

        <el-main class="app-main">
          <router-view />
        </el-main>
      </el-container>
    </el-container>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage } from 'element-plus'
import axios from 'axios'

const route = useRoute()
const isCollapse = ref(false)
const wsConnected = ref(false)
const triggerLoading = ref(false)

const activeMenu = computed(() => route.path)

let ws = null

const connectWebSocket = () => {
  const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
  ws = new WebSocket(`${protocol}//${window.location.host}/ws/dashboard`)

  ws.onopen = () => {
    wsConnected.value = true
  }

  ws.onclose = () => {
    wsConnected.value = false
    setTimeout(connectWebSocket, 5000)
  }

  ws.onerror = () => {
    wsConnected.value = false
  }

  ws.onmessage = (event) => {
    const data = JSON.parse(event.data)
    if (data.type === 'pong' || data.type === 'heartbeat') return
    // 处理实时数据更新
    handleRealtimeData(data)
  }
}

const handleRealtimeData = (data) => {
  // 可通过事件总线或Pinia store分发
}

const triggerFullCycle = async () => {
  triggerLoading.value = true
  try {
    await axios.post('/api/trigger/full-cycle')
    ElMessage.success('完整流程已触发，请稍后查看结果')
  } catch (e) {
    ElMessage.error('触发失败: ' + (e.response?.data?.detail || e.message))
  } finally {
    triggerLoading.value = false
  }
}

onMounted(() => {
  connectWebSocket()
})

onUnmounted(() => {
  if (ws) ws.close()
})
</script>

<style>
* {
  margin: 0;
  padding: 0;
  box-sizing: border-box;
}

body {
  font-family: 'Helvetica Neue', Helvetica, 'PingFang SC', 'Hiragino Sans GB', 'Microsoft YaHei', Arial, sans-serif;
  background: #f0f2f5;
}

.app-container {
  height: 100vh;
}

.app-sidebar {
  background: #1f2d3d;
  overflow: hidden;
}

.sidebar-header {
  height: 60px;
  display: flex;
  align-items: center;
  justify-content: center;
  background: #1a2636;
}

.logo-text {
  color: #fff;
  font-size: 18px;
  font-weight: bold;
  letter-spacing: 2px;
}

.logo-text-mini {
  color: #fff;
  font-size: 16px;
  font-weight: bold;
}

.app-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  background: #fff;
  box-shadow: 0 1px 4px rgba(0, 0, 0, 0.08);
  padding: 0 20px;
  height: 60px;
}

.header-left {
  display: flex;
  align-items: center;
  gap: 12px;
}

.header-title {
  font-size: 16px;
  font-weight: 600;
  color: #303133;
}

.header-right {
  display: flex;
  align-items: center;
  gap: 12px;
}

.app-main {
  background: #f0f2f5;
  padding: 20px;
  overflow-y: auto;
}

.el-menu {
  border-right: none;
}
</style>