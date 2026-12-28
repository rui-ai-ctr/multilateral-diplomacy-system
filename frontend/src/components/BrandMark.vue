<template>
  <!-- 地球与一条航迹，绿点为会议主办地。圆环取文字颜色，深浅底都适用 -->
  <svg class="brand-mark" viewBox="0 0 32 32" fill="none" aria-hidden="true">
    <circle cx="16" cy="16" r="12.5" stroke="currentColor" stroke-width="2.2" />
    <path d="M5 21C11 13 20 9 28.5 10.5" stroke="var(--mark, var(--accent-land))" stroke-width="2.6" />
    <circle cx="28" cy="10.5" r="3.6" fill="var(--mark, var(--accent-land))" />
  </svg>
</template>

<style scoped>
.brand-mark { display: block; flex: none; width: 1em; height: 1em; }
</style>
