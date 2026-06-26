import { createRouter, createWebHistory } from 'vue-router'
import HomeView   from './views/HomeView.vue'
import GameView   from './views/GameView.vue'
import CreateView from './views/CreateView.vue'

export default createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/',        name: 'home',   component: HomeView },
    { path: '/create',  name: 'create', component: CreateView },
    { path: '/game',    name: 'game',   component: GameView },
  ]
})
