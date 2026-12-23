<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'
import { buildNavGroups, buildNavItems } from '../../../router/nav'
import { useLayout } from '../../../composables/useLayout'

/**
 * 移动端「更多」功能聚合页
 * 底部 TabBar 仅保留 4 个高频入口 + 更多，全部栏目按分组在此展示并支持搜索。
 */
const router = useRouter()
const { isPC } = useLayout()
const keyword = ref('')

const allGroups = computed(() => buildNavGroups(buildNavItems(router.getRoutes())))
const groups = computed(() => {
  const kw = keyword.value.trim().toLowerCase()
  if (!kw) return allGroups.value
  return allGroups.value
    .map(g => ({ ...g, items: g.items.filter(i => i.label.toLowerCase().includes(kw) || g.name.toLowerCase().includes(kw)) }))
    .filter(g => g.items.length > 0)
})
const totalCount = computed(() => allGroups.value.reduce((sum, g) => sum + g.items.length, 0))

function go(name: string) {
  router.push({ name })
}
</script>

<template>
  <div class="page more-page" :class="{ pc: isPC }">
    <van-nav-bar title="更多功能" fixed placeholder />
    <div class="search-wrap">
      <van-search v-model="keyword" shape="round" placeholder="搜索功能名称或分组" background="#fff" />
    </div>
    <div class="summary">共 {{ totalCount }} 个功能栏目</div>

    <div v-for="group in groups" :key="group.name" class="group-card">
      <div class="group-title">
        <van-icon :name="group.icon" size="16" />
        <span>{{ group.name }}</span>
        <span class="group-count">{{ group.items.length }}</span>
      </div>
      <div class="item-grid" :class="{ pc: isPC }">
        <div
          v-for="item in group.items"
          :key="item.name"
          class="item-cell"
          @click="go(item.name)"
        >
          <van-icon :name="item.icon" size="20" color="var(--color-primary)" />
          <span>{{ item.label }}</span>
        </div>
      </div>
    </div>

    <van-empty v-if="groups.length === 0" description="未找到匹配的功能" />
  </div>
</template>

<style scoped>
.more-page { padding-bottom: 24px; }
.search-wrap { margin-bottom: 4px; }
.summary { padding: 4px 16px 8px; font-size: var(--font-sm); color: var(--color-text-3); }
.group-card {
  margin: 0 16px 12px;
  background: var(--color-bg-card);
  border-radius: var(--radius-md);
  overflow: hidden;
  box-shadow: var(--shadow-card);
}
.group-title {
  display: flex;
  align-items: center;
  gap: var(--space-2);
  padding: 10px 12px;
  font-size: var(--font-md);
  font-weight: 600;
  border-bottom: 1px solid var(--color-border);
}
.group-count {
  margin-left: auto;
  font-size: var(--font-xs);
  color: var(--color-text-3);
  font-weight: 400;
}
.item-grid {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
}
.item-grid.pc {
  grid-template-columns: repeat(auto-fill, minmax(140px, 1fr));
}
.item-cell {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 6px;
  padding: 14px 4px;
  font-size: var(--font-sm);
  color: var(--color-text-1);
  cursor: pointer;
  border-right: 1px solid var(--color-border);
  border-bottom: 1px solid var(--color-border);
}
.item-cell:active { background: var(--color-bg-hover); }
.item-cell:hover { background: var(--color-bg-hover); }
@media (min-width: 1280px) {
  .search-wrap, .summary, .group-card { margin-left: 0; margin-right: 0; }
}
</style>
