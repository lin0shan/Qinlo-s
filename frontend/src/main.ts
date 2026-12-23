import { createApp } from 'vue'
import { createPinia } from 'pinia'
import { createRouter, createWebHashHistory } from 'vue-router'
import Vant from 'vant'
import 'vant/lib/index.css'
import './style.css'
import App from './App.vue'
import routes from './router'

const app = createApp(App)
const pinia = createPinia()
const router = createRouter({
  history: createWebHashHistory(),
  routes,
  scrollBehavior: (_to, _from, savedPosition) => savedPosition || { top: 0 },
})

// 公开路由：登录页与供应商令牌订单协同页（供应商无需登录）
const PUBLIC_ROUTES = new Set(['Login', 'SupplierOrder'])
router.beforeEach((to) => {
  const title = to.meta?.title as string | undefined
  document.title = title ? `${title} - Qinlo-s` : 'Qinlo-s'
  if (PUBLIC_ROUTES.has(to.name as string)) return true
  if (!localStorage.getItem('auth_token')) {
    return { name: 'Login', query: { redirect: to.fullPath } }
  }
  return true
})

app.use(pinia)
app.use(router)
app.use(Vant)
app.mount('#app')
