import { createRouter, createWebHistory } from 'vue-router'

import CapacityBoard from '@/views/CapacityBoard.vue'
import Overview from '@/views/Overview.vue'
import WorkbenchView from '@/views/WorkbenchView.vue'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', name: 'overview', component: Overview },
    { path: '/capacity-board', name: 'capacity-board', component: CapacityBoard },
    { path: '/:moduleKey', name: 'module', component: WorkbenchView, props: true },
  ],
})

export default router
