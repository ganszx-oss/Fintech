import { ref, watch, nextTick, onMounted, onUnmounted } from 'vue';

export function useDashboard(activeTableKey) {
  // 初始歸零，等待 API 覆蓋
  const stats = ref({
    totalTables: 0, 
    totalFields: 0,
    topContributors: []
  });

  const renderCharts = async () => {
    if (activeTableKey.value) return; 

    try {
      // 🌟 從後端請求真實的統計數據
      const res = await fetch('/api/dashboard/stats');
      const realData = await res.json();

      // 1. 更新文字數據
      stats.value.totalTables = realData.totalTables || 0;
      stats.value.totalFields = realData.totalFields || 0;
      
      // 2. 更新排行榜人員名單
      if (realData.stewards) {
        stats.value.topContributors = realData.stewards.map(s => ({
          name: s.name,
          role: 'Data Contributor',
          commits: s.commits
        }));
      }

      // 3. 渲染圖表 (給 Vue 一點時間撐開高度)
      setTimeout(() => {
        // --- Zone 圓餅圖 ---
        const zoneEl = document.getElementById('zoneChart');
        if (zoneEl && realData.zones) {
          let zc = window.echarts.getInstanceByDom(zoneEl);
          if (!zc) zc = window.echarts.init(zoneEl);
          zc.setOption({
            tooltip: { trigger: 'item' }, 
            color: ['#64748B', '#F59E0B', '#B45309', '#0284C7'], 
            series: [{ 
              type: 'pie', radius: ['50%', '80%'], avoidLabelOverlap: false, 
              itemStyle: { borderColor: '#fff', borderWidth: 2 }, 
              label: { show: true, position: 'outside', formatter: '{b}\n{c}' }, 
              data: realData.zones // 👈 直接塞入真實數據
            }]
          });
        }

        // --- 頻率長條圖 ---
        const freqEl = document.getElementById('freqChart');
        if (freqEl && realData.frequencies) {
          let fc = window.echarts.getInstanceByDom(freqEl);
          if (!fc) fc = window.echarts.init(freqEl);
          
          const names = realData.frequencies.map(d => d.name);
          const values = realData.frequencies.map(d => ({ value: d.value, itemStyle: { color: '#003366' } }));

          fc.setOption({
            tooltip: { trigger: 'axis' }, grid: { left: '5%', right: '5%', bottom: '5%', top: '10%', containLabel: true },
            xAxis: { type: 'category', data: names, axisLine: { lineStyle: { color: '#94A3B8' } }, axisTick: { show: false } },
            yAxis: { type: 'value', splitLine: { lineStyle: { type: 'dashed', color: '#E2E8F0' } } },
            series: [{ type: 'bar', barWidth: '40%', data: values }] // 👈 真實數據
          });
        }

        // --- 來源系統橫條圖 ---
        const sourceEl = document.getElementById('sourceChart');
        if (sourceEl && realData.sources) {
          let sc = window.echarts.getInstanceByDom(sourceEl);
          if (!sc) sc = window.echarts.init(sourceEl);

          const topSources = realData.sources.reverse();
          const names = realData.sources.map(d => d.name);
          const values = realData.sources.map(d => d.value);

          // 自動給前四名漸層色
          const colors = ['#CBD5E1', '#7DD3FC', '#0284C7', '#003366'];
          const coloredValues = values.map((val, idx) => ({ 
             value: val, 
             itemStyle: { color: colors[idx] || '#003366' } 
          }));

          sc.setOption({
            tooltip: { trigger: 'axis' }, 
            grid: { left: '0%', right: '15%', bottom: '5%', top: '10%', containLabel: true },
            xAxis: { type: 'value', splitLine: { lineStyle: { type: 'dashed', color: '#E2E8F0' } } },
            yAxis: { type: 'category', data: names, axisLine: { show: false }, axisTick: { show: false }, axisLabel: { width: 90, overflow: 'truncate', fontWeight: 'bold' } },
            series: [{ 
              type: 'bar', barWidth: '50%', data: coloredValues, 
              label: { show: true, position: 'right', color: '#334155', fontWeight: 'bold' } 
            }]
          });
        }
      }, 300);
    } catch (error) {
      console.error("Dashboard Render Error:", error);
    }
  };

  const handleResize = () => {
    ['zoneChart', 'freqChart', 'sourceChart'].forEach(id => {
      const el = document.getElementById(id);
      if (el) { const chart = window.echarts.getInstanceByDom(el); if (chart) chart.resize(); }
    });
  };

  watch(activeTableKey, (newVal) => {
    if (!newVal) nextTick(() => renderCharts());
  });

  onMounted(() => { window.addEventListener('resize', handleResize); });
  onUnmounted(() => { window.removeEventListener('resize', handleResize); });

  return { stats, renderCharts };
}