<script setup lang="ts">
import { computed } from 'vue'

/** 统一语义色状态标签（P1 状态可视化） */
const props = defineProps<{ status: string }>()

const STATUS_MAP: Record<string, { type: 'default' | 'primary' | 'success' | 'warning' | 'danger'; color?: string }> = {
  // 审批与请购
  '审批中': { type: 'warning' },
  '通过': { type: 'success' },
  '已通过': { type: 'success' },
  '驳回': { type: 'danger' },
  '已驳回': { type: 'danger' },
  '撤回': { type: 'default' },
  '已撤回': { type: 'default' },
  '待审批': { type: 'warning' },
  '跳过': { type: 'default' },
  // 采购订单状态机
  '待下发': { type: 'default' },
  '已下发': { type: 'primary' },
  '已接单': { type: 'primary' },
  '生产中': { type: 'warning' },
  '已发货': { type: 'primary' },
  '部分到货': { type: 'warning' },
  '已到货': { type: 'success' },
  '已入库': { type: 'success' },
  '已取消': { type: 'danger' },
  // 对账结算状态机
  '生成': { type: 'default' },
  '已发送': { type: 'primary' },
  '已确认': { type: 'primary' },
  '差异处理中': { type: 'warning' },
  '已锁定': { type: 'primary' },
  '已付款': { type: 'success' },
  '待付款': { type: 'warning' },
  '已执行': { type: 'success' },
  // 库存与通用
  '正常': { type: 'success' },
  '低库存': { type: 'warning' },
  '缺货': { type: 'danger' },
  '待处理': { type: 'warning' },
  '已完成': { type: 'success' },
  '处理中': { type: 'primary' },
  // 任务看板与工序步骤
  '待开工': { type: 'default' },
  '进行中': { type: 'warning' },
  '完工': { type: 'success' },
  '已完工': { type: 'success' },
  '已交付': { type: 'primary' },
}

const meta = computed(() => STATUS_MAP[props.status] || { type: 'default' as const })
</script>

<template>
  <van-tag :type="meta.type" :color="meta.color">{{ status }}</van-tag>
</template>
