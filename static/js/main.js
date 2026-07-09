import { createApp, onMounted, nextTick } from 'vue';

// 引入我們剛拆分好的 4 個模組
import { useCatalogTree } from './composables/useCatalogTree.js';
import { useTableDetail } from './composables/useTableDetail.js';
import { useSearch } from './composables/useSearch.js';
import { useDashboard } from './composables/useDashboard.js';

createApp({
  setup() {
    // 1. 初始化目錄與表格模組
    const catalog = useCatalogTree();
    const tableDetail = useTableDetail();
    
    // 2. 依賴注入：Search 模組需要目錄樹資料，也需要觸發選取表格
    const search = useSearch(
      catalog.treeData, 
      catalog.expandedNodes, 
      tableDetail.selectTable
    );
    
    // 3. 儀表盤模組：需要知道當前是否在詳情頁
    const dashboard = useDashboard(tableDetail.activeTableKey);

    // 4. 生命週期鉤子
    onMounted(() => {
      catalog.loadTree();
      nextTick(() => dashboard.renderCharts());
    });

    // 5. 將所有需要的變數與方法解構並暴露給 HTML 模板使用
    return {
      ...catalog,
      ...tableDetail,
      ...search,
      ...dashboard
    };
  }
}).mount('#app');