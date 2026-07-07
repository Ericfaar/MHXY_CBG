<template>
  <div class="items-page">
    <el-card>
      <template #header>
        <div class="page-header">
          <span class="page-title">物品管理</span>
          <el-button type="primary" size="small" @click="fetchItems">
            <el-icon><Refresh /></el-icon> 刷新
          </el-button>
        </div>
      </template>

      <!-- 筛选条件 -->
      <el-form :inline="true" :model="filters" class="filter-form">
        <el-form-item label="分类">
          <el-select v-model="filters.category" placeholder="全部" clearable @change="fetchItems">
            <el-option v-for="cat in categories" :key="cat" :label="cat" :value="cat" />
          </el-select>
        </el-form-item>
        <el-form-item label="服务器">
          <el-select v-model="filters.server_name" placeholder="全部" clearable filterable @change="fetchItems">
            <el-option v-for="s in servers" :key="s" :label="s" :value="s" />
          </el-select>
        </el-form-item>
        <el-form-item label="价格范围">
          <el-input-number v-model="filters.min_price" :min="0" placeholder="最低" style="width: 120px" />
          <span style="margin: 0 8px">-</span>
          <el-input-number v-model="filters.max_price" :min="0" placeholder="最高" style="width: 120px" />
        </el-form-item>
        <el-form-item label="最低差价">
          <el-input-number v-model="filters.min_diff" :min="0" :max="1" :step="0.01" placeholder="差价比例" style="width: 120px" />
        </el-form-item>
        <el-form-item label="搜索">
          <el-input v-model="filters.search" placeholder="物品名称/卖家" clearable style="width: 200px" />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="fetchItems">搜索</el-button>
          <el-button @click="resetFilters">重置</el-button>
        </el-form-item>
      </el-form>

      <!-- 物品表格 -->
      <el-table :data="items" v-loading="loading" stripe style="width: 100%">
        <el-table-column prop="cbg_item_id" label="物品ID" width="150" show-overflow-tooltip />
        <el-table-column prop="name" label="物品名称" min-width="160" show-overflow-tooltip />
        <el-table-column prop="category" label="分类" width="80">
          <template #default="{ row }">
            <el-tag :type="categoryTagType(row.category)" size="small">{{ row.category }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="server_name" label="服务器" width="100" />
        <el-table-column prop="price" label="标价" width="120" sortable>
          <template #default="{ row }">
            <span class="price-text">¥{{ formatMoney(row.price) }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="estimated_price" label="AI估价" width="120" sortable>
          <template #default="{ row }">
            <span v-if="row.estimated_price" class="price-text">¥{{ formatMoney(row.estimated_price) }}</span>
            <span v-else class="text-muted">待估价</span>
          </template>
        </el-table-column>
        <el-table-column prop="price_diff_ratio" label="差价比例" width="100" sortable>
          <template #default="{ row }">
            <el-tag v-if="row.price_diff_ratio != null" :type="diffTagType(row.price_diff_ratio)" size="small">
              {{ (row.price_diff_ratio * 100).toFixed(1) }}%
            </el-tag>
            <span v-else class="text-muted">-</span>
          </template>
        </el-table-column>
        <el-table-column prop="seller_name" label="卖家" width="100" />
        <el-table-column prop="view_count" label="浏览" width="80" />
        <el-table-column prop="collect_count" label="收藏" width="80" />
        <el-table-column prop="rarity_score" label="稀有度" width="80">
          <template #default="{ row }">
            <el-rate v-model="row.rarity_score" :max="10" disabled show-score text-color="#ff9900" score-template="{value}" style="height: 20px" />
          </template>
        </el-table-column>
        <el-table-column label="操作" width="100" fixed="right">
          <template #default="{ row }">
            <el-button type="primary" link size="small" @click="showDetail(row)">详情</el-button>
          </template>
        </el-table-column>
      </el-table>

      <!-- 分页 -->
      <div class="pagination-wrapper">
        <el-pagination
          v-model:current-page="pagination.page"
          v-model:page-size="pagination.page_size"
          :total="pagination.total"
          :page-sizes="[10, 20, 50, 100]"
          layout="total, sizes, prev, pager, next, jumper"
          @size-change="fetchItems"
          @current-change="fetchItems"
        />
      </div>
    </el-card>

    <!-- 物品详情弹窗 -->
    <el-dialog v-model="detailVisible" title="物品详情" width="700px">
      <template v-if="detailItem">
        <el-descriptions :column="2" border>
          <el-descriptions-item label="物品ID">{{ detailItem.cbg_item_id }}</el-descriptions-item>
          <el-descriptions-item label="物品名称">{{ detailItem.name }}</el-descriptions-item>
          <el-descriptions-item label="分类">{{ detailItem.category }}</el-descriptions-item>
          <el-descriptions-item label="服务器">{{ detailItem.server_name }}</el-descriptions-item>
          <el-descriptions-item label="标价">¥{{ formatMoney(detailItem.price) }}</el-descriptions-item>
          <el-descriptions-item label="AI估价">
            <span v-if="detailItem.estimated_price">¥{{ formatMoney(detailItem.estimated_price) }}</span>
            <span v-else class="text-muted">待估价</span>
          </el-descriptions-item>
          <el-descriptions-item label="差价比例">
            <el-tag v-if="detailItem.price_diff_ratio != null" :type="diffTagType(detailItem.price_diff_ratio)" size="small">
              {{ (detailItem.price_diff_ratio * 100).toFixed(1) }}%
            </el-tag>
          </el-descriptions-item>
          <el-descriptions-item label="估价置信度">
            {{ detailItem.valuation_confidence ? (detailItem.valuation_confidence * 100).toFixed(0) + '%' : '-' }}
          </el-descriptions-item>
          <el-descriptions-item label="卖家">{{ detailItem.seller_name }}</el-descriptions-item>
          <el-descriptions-item label="稀有度评分">{{ detailItem.rarity_score?.toFixed(1) || '-' }}</el-descriptions-item>
          <el-descriptions-item label="浏览/收藏">{{ detailItem.view_count }} / {{ detailItem.collect_count }}</el-descriptions-item>
          <el-descriptions-item label="上架时间">{{ detailItem.listing_time || '-' }}</el-descriptions-item>
          <el-descriptions-item label="描述" :span="2">{{ detailItem.description || '-' }}</el-descriptions-item>
          <el-descriptions-item v-if="detailItem.detail_attrs" label="详细属性" :span="2">
            <pre class="attr-json">{{ JSON.stringify(detailItem.detail_attrs, null, 2) }}</pre>
          </el-descriptions-item>
        </el-descriptions>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { itemApi } from '@/api'
import { ElMessage } from 'element-plus'

const items = ref([])
const loading = ref(false)
const detailVisible = ref(false)
const detailItem = ref(null)

const categories = ['角色', '召唤兽', '装备', '灵饰', '梦幻币']
const servers = [
  '紫禁城', '2008', '生日快乐', '钓鱼岛', '兰亭序', '再续前缘', '将军', '青花瓷', '珍宝阁', '西栅老街',
  '曲阜孔庙', '明秀园', '沂水雪山', '千里之外', '罗浮山', '流花湖', '齐云楼', '苏堤春晓', '绍兴兰亭', '小梅沙',
]

const filters = reactive({
  category: '',
  server_name: '',
  min_price: null,
  max_price: null,
  min_diff: null,
  search: '',
})

const pagination = reactive({
  page: 1,
  page_size: 20,
  total: 0,
  total_pages: 0,
})

const fetchItems = async () => {
  loading.value = true
  try {
    const params = {
      page: pagination.page,
      page_size: pagination.page_size,
    }
    if (filters.category) params.category = filters.category
    if (filters.server_name) params.server_name = filters.server_name
    if (filters.min_price != null) params.min_price = filters.min_price
    if (filters.max_price != null) params.max_price = filters.max_price
    if (filters.min_diff != null) params.min_diff = filters.min_diff
    if (filters.search) params.search = filters.search

    const res = await itemApi.list(params)
    items.value = res.items
    pagination.total = res.total
    pagination.total_pages = res.total_pages
  } catch (e) {
    ElMessage.error('获取物品列表失败')
  } finally {
    loading.value = false
  }
}

const resetFilters = () => {
  filters.category = ''
  filters.server_name = ''
  filters.min_price = null
  filters.max_price = null
  filters.min_diff = null
  filters.search = ''
  pagination.page = 1
  fetchItems()
}

const showDetail = (row) => {
  detailItem.value = row
  detailVisible.value = true
}

const formatMoney = (val) => {
  if (!val && val !== 0) return '0'
  return Number(val).toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
}

const categoryTagType = (cat) => {
  const map = { '角色': 'primary', '召唤兽': 'success', '装备': 'warning', '灵饰': 'danger', '梦幻币': 'info' }
  return map[cat] || ''
}

const diffTagType = (ratio) => {
  if (ratio >= 0.15) return 'danger'
  if (ratio >= 0.08) return 'warning'
  return 'success'
}

onMounted(() => {
  fetchItems()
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

.filter-form {
  margin-bottom: 16px;
}

.price-text {
  font-weight: 600;
  color: #e6a23c;
}

.text-muted {
  color: #c0c4cc;
}

.pagination-wrapper {
  display: flex;
  justify-content: flex-end;
  margin-top: 16px;
}

.attr-json {
  background: #f5f7fa;
  padding: 8px;
  border-radius: 4px;
  font-size: 12px;
  max-height: 200px;
  overflow: auto;
}
</style>