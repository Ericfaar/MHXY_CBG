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
    path: '/statistics',
    name: 'Statistics',
    component: () => import('@/views/Statistics.vue'),
  },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
})

export default router