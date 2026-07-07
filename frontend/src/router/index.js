import { createRouter, createWebHistory } from 'vue-router'

const routes = [
  {
    path: '/',
    name: 'Dashboard',
    component: () => import('@/views/Dashboard.vue'),
  },
  {
    path: '/items',
    name: 'Items',
    component: () => import('@/views/Items.vue'),
  },
  {
    path: '/bargains',
    name: 'Bargains',
    component: () => import('@/views/Bargains.vue'),
  },
  {
    path: '/lotteries',
    name: 'Lotteries',
    component: () => import('@/views/Lotteries.vue'),
  },
  {
    path: '/transactions',
    name: 'Transactions',
    component: () => import('@/views/Transactions.vue'),
  },
  {
    path: '/statistics',
    name: 'Statistics',
    component: () => import('@/views/Statistics.vue'),
  },
  {
    path: '/logs',
    name: 'Logs',
    component: () => import('@/views/Logs.vue'),
  },
  {
    path: '/config',
    name: 'Config',
    component: () => import('@/views/Config.vue'),
  },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
})

export default router