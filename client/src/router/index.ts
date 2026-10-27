import { createRouter, createWebHistory } from 'vue-router'
import AppLayout from '../layouts/AppLayout.vue'
import DashboardView from '../views/DashboardView.vue'
import TransactionsView from '../views/TransactionsView.vue'
import BudgetsView from '../views/BudgetsView.vue'
import ReportsView from '../views/ReportsView.vue'
import SettingsView from '../views/SettingsView.vue'
import AuthView from '../views/AuthView.vue'
import ProfileView from '../views/ProfileView.vue'
import { useAuthStore } from '../stores/auth'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/prihlaseni', name: 'auth', component: AuthView, meta: { guestOnly: true } },
    {
      path: '/',
      component: AppLayout,
      meta: { requiresAuth: true },
      children: [
        { path: '', name: 'dashboard', component: DashboardView, meta: { title: 'Domů' } },
        { path: 'transakce', name: 'transactions', component: TransactionsView, meta: { title: 'Transakce' } },
        { path: 'rozpocty', name: 'budgets', component: BudgetsView, meta: { title: 'Rozpočty' } },
        { path: 'prehledy', name: 'reports', component: ReportsView, meta: { title: 'Přehledy' } },
        { path: 'nastaveni', name: 'settings', component: SettingsView, meta: { title: 'Nastavení' } },
        { path: 'profil', name: 'profile', component: ProfileView, meta: { title: 'Můj profil' } },
      ],
    },
  ],
})

router.beforeEach(async (to) => {
  const auth = useAuthStore()
  await auth.restore()
  if (to.meta.requiresAuth && !auth.authenticated) {
    return { name: 'auth', query: { next: to.fullPath } }
  }
  if (to.meta.guestOnly && auth.authenticated) return { name: 'dashboard' }
})

router.afterEach((to) => {
  document.title = to.meta.title ? `${String(to.meta.title)} · Campusello` : 'Campusello'
})

export default router
